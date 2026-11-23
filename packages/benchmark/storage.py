"""SQLite Storage Engine and Filesystem Manager for Visual Task Factory.

Maintains strict physical and access boundaries between public task records
and restricted answer keys.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from .schemas import (
    AnswerKeyRecord,
    EvaluationSummary,
    ModelPrediction,
    RunManifest,
    TaskRecord,
    ValidationReportRecord,
    evaluation_mode,
    public_task_set_sha256,
    public_validation_code,
)

DEFAULT_DB_PATH = Path("data/benchmark.db")


class BenchmarkStorage:
    """Manages SQLite tables and run artifact filesystem storage."""

    def __init__(self, db_path: Optional[Union[Path, str]] = None, data_dir: Optional[Union[Path, str]] = None):
        if db_path is not None and str(db_path) == ":memory:":
            self.db_path = ":memory:"
        else:
            self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.data_dir = Path(data_dir) if data_dir else Path("data")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        """Initialize database schema if tables do not exist."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                pipeline_version TEXT NOT NULL,
                family TEXT NOT NULL,
                config_json TEXT NOT NULL,
                total_generated INTEGER DEFAULT 0,
                total_accepted INTEGER DEFAULT 0,
                total_rejected INTEGER DEFAULT 0,
                artifacts_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """)

            run_columns = {row["name"] for row in cursor.execute("PRAGMA table_info(runs)")}
            if "dataset_metadata_json" not in run_columns:
                cursor.execute("ALTER TABLE runs ADD COLUMN dataset_metadata_json TEXT NOT NULL DEFAULT '{}'")

            cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                image_id TEXT,
                family TEXT NOT NULL,
                task_type TEXT NOT NULL,
                difficulty INTEGER NOT NULL,
                seed INTEGER NOT NULL,
                image_path TEXT NOT NULL,
                image_sha256 TEXT NOT NULL,
                question TEXT NOT NULL,
                answer_type TEXT NOT NULL,
                options_json TEXT,
                evidence_refs_json TEXT NOT NULL,
                validation_status TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES runs(run_id)
            );
            """)

            # Column migrations for existing tables
            try:
                cursor.execute("ALTER TABLE tasks ADD COLUMN image_id TEXT;")
            except sqlite3.OperationalError:
                pass
            try:
                cursor.execute("ALTER TABLE tasks ADD COLUMN options_json TEXT;")
            except sqlite3.OperationalError:
                pass

            cursor.execute("""
            CREATE TABLE IF NOT EXISTS answer_keys (
                task_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                reference_answer TEXT NOT NULL,
                answer_type TEXT NOT NULL,
                scoring_rule_json TEXT NOT NULL,
                oracle_inputs_json TEXT NOT NULL,
                reference_method TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES tasks(task_id),
                FOREIGN KEY (run_id) REFERENCES runs(run_id)
            );
            """)

            cursor.execute("""
            CREATE TABLE IF NOT EXISTS validations (
                task_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                accepted INTEGER NOT NULL,
                checks_json TEXT NOT NULL,
                rejection_codes_json TEXT NOT NULL,
                validator_version TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES tasks(task_id),
                FOREIGN KEY (run_id) REFERENCES runs(run_id)
            );
            """)

            cursor.execute("""
            CREATE TABLE IF NOT EXISTS evaluations (
                evaluation_id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                model_id TEXT NOT NULL,
                status TEXT NOT NULL,
                total_tasks INTEGER DEFAULT 0,
                evaluated_tasks INTEGER DEFAULT 0,
                successful_requests INTEGER DEFAULT 0,
                failed_requests INTEGER DEFAULT 0,
                correct_count INTEGER DEFAULT 0,
                accuracy REAL DEFAULT 0.0,
                difficulty_breakdown_json TEXT NOT NULL,
                task_type_breakdown_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES runs(run_id)
            );
            """)

            cursor.execute("""
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                evaluation_id TEXT NOT NULL,
                task_id TEXT NOT NULL,
                model_id TEXT NOT NULL,
                response_text TEXT NOT NULL,
                parsed_answer TEXT,
                status TEXT NOT NULL,
                latency_ms REAL NOT NULL,
                tokens INTEGER,
                scoring_rule_version TEXT NOT NULL,
                correct INTEGER,
                error_message TEXT,
                FOREIGN KEY (evaluation_id) REFERENCES evaluations(evaluation_id),
                FOREIGN KEY (task_id) REFERENCES tasks(task_id)
            );
            """)
            # Add columns without rewriting tables or guessing that old results were live.
            for table in ("evaluations", "predictions"):
                columns = {row["name"] for row in cursor.execute(f"PRAGMA table_info({table})")}
                additions = {
                    "is_mock": "INTEGER",
                    "provider_id": "TEXT NOT NULL DEFAULT 'unknown'",
                    "provenance_json": "TEXT NOT NULL DEFAULT '{}'",
                }
                if table == "predictions":
                    additions["error_category"] = "TEXT"
                for name, definition in additions.items():
                    if name not in columns:
                        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
                # This exact ID was the built-in simulator before provenance existed.
                cursor.execute(f"""UPDATE {table} SET is_mock = 1, provider_id = 'mock',
                    provenance_json = ? WHERE model_id = 'mock_vision_v1'
                    AND is_mock IS NULL AND provider_id = 'unknown' AND provenance_json = '{{}}'""",
                    (json.dumps({"source": "legacy_mock_id_backfill"}),))
            conn.commit()

    def get_run_dir(self, run_id: str) -> Path:
        """Get the directory path for a specific benchmark run."""
        run_dir = self.data_dir / "runs" / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir

    def save_run(
        self,
        manifest: RunManifest,
        tasks: List[TaskRecord],
        answers: List[AnswerKeyRecord],
        validations: List[ValidationReportRecord],
        status: str = "completed",
    ) -> None:
        """Save run metadata, tasks, answer keys, and validation reports."""
        manifest.dataset_sha256 = public_task_set_sha256(tasks)
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT OR REPLACE INTO runs (
                run_id, status, pipeline_version, family, config_json,
                total_generated, total_accepted, total_rejected, artifacts_json, created_at, dataset_metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                manifest.run_id,
                status,
                manifest.pipeline_version,
                manifest.config.get("family", "unknown"),
                json.dumps(manifest.config),
                manifest.total_generated,
                manifest.total_accepted,
                manifest.total_rejected,
                json.dumps(manifest.artifacts),
                manifest.created_at,
                json.dumps({"dataset_version": manifest.dataset_version, "dataset_sha256": manifest.dataset_sha256,
                            "dataset_hash_scope": manifest.dataset_hash_scope,
                            "generator_sources": manifest.generator_sources}),
            ))

            for t in tasks:
                img_id = getattr(t, "image_id", None)
                opts = getattr(t, "options", None)
                cursor.execute("""
                INSERT OR REPLACE INTO tasks (
                    task_id, run_id, image_id, family, task_type, difficulty, seed,
                    image_path, image_sha256, question, answer_type, options_json,
                    evidence_refs_json, validation_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    t.task_id, t.run_id, img_id, t.family, t.task_type, t.difficulty, t.seed,
                    t.image_path, t.image_sha256, t.question, t.answer_type,
                    json.dumps(opts) if opts is not None else None,
                    json.dumps(t.evidence_refs), t.validation_status,
                ))

            for a in answers:
                cursor.execute("""
                INSERT OR REPLACE INTO answer_keys (
                    task_id, run_id, reference_answer, answer_type,
                    scoring_rule_json, oracle_inputs_json, reference_method
                ) VALUES (?, ?, ?, ?, ?, ?, ?);
                """, (
                    a.task_id, manifest.run_id, a.reference_answer, a.answer_type,
                    json.dumps(a.scoring_rule), json.dumps(a.oracle_inputs), a.reference_method,
                ))

            for v in validations:
                cursor.execute("""
                INSERT OR REPLACE INTO validations (
                    task_id, run_id, accepted, checks_json,
                    rejection_codes_json, validator_version
                ) VALUES (?, ?, ?, ?, ?, ?);
                """, (
                    v.task_id, manifest.run_id, 1 if v.accepted else 0,
                    json.dumps([c.model_dump() for c in v.checks]),
                    json.dumps(v.rejection_codes), v.validator_version,
                ))

            conn.commit()

    def get_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve run metadata."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM runs WHERE run_id = ?;", (run_id,))
            row = cursor.fetchone()
            if not row:
                return None
            distributions = self._difficulty_distributions(cursor, run_id)
            return {
                "run_id": row["run_id"],
                "status": row["status"],
                "pipeline_version": row["pipeline_version"],
                "family": row["family"],
                "config": json.loads(row["config_json"]),
                "total_generated": row["total_generated"],
                "total_accepted": row["total_accepted"],
                "total_rejected": row["total_rejected"],
                "artifacts": json.loads(row["artifacts_json"]),
                "created_at": row["created_at"],
                **json.loads(row["dataset_metadata_json"]),
                "difficulty_distribution": distributions.get(run_id, {
                    str(level): {"generated": 0, "accepted": 0, "rejected": 0} for level in range(1, 6)
                }),
            }

    def list_runs(self) -> List[Dict[str, Any]]:
        """List all benchmark runs in descending order of creation."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM runs ORDER BY created_at DESC;")
            rows = cursor.fetchall()
            distributions = self._difficulty_distributions(cursor)
            return [
                {
                    "run_id": r["run_id"],
                    "status": r["status"],
                    "pipeline_version": r["pipeline_version"],
                    "family": r["family"],
                    "config": json.loads(r["config_json"]),
                    "total_generated": r["total_generated"],
                    "total_accepted": r["total_accepted"],
                    "total_rejected": r["total_rejected"],
                    "artifacts": json.loads(r["artifacts_json"]),
                    "created_at": r["created_at"],
                    **json.loads(r["dataset_metadata_json"]),
                    "difficulty_distribution": distributions.get(r["run_id"], {
                        str(level): {"generated": 0, "accepted": 0, "rejected": 0} for level in range(1, 6)
                    }),
                }
                for r in rows
            ]

    @staticmethod
    def _difficulty_distributions(cursor: sqlite3.Cursor, run_id: Optional[str] = None) -> Dict[str, Any]:
        """Count persisted tasks once, including rejected tasks separately from accepted tasks."""
        query = """SELECT run_id, difficulty, COUNT(*) AS generated,
                   SUM(CASE WHEN validation_status = 'accepted' THEN 1 ELSE 0 END) AS accepted,
                   SUM(CASE WHEN validation_status = 'rejected' THEN 1 ELSE 0 END) AS rejected
                   FROM tasks"""
        parameters = ()
        if run_id is not None:
            query += " WHERE run_id = ?"
            parameters = (run_id,)
        cursor.execute(query + " GROUP BY run_id, difficulty", parameters)
        distributions: Dict[str, Any] = {}
        for row in cursor.fetchall():
            distribution = distributions.setdefault(row["run_id"], {
                str(level): {"generated": 0, "accepted": 0, "rejected": 0} for level in range(1, 6)
            })
            distribution[str(row["difficulty"])] = {
                "generated": row["generated"], "accepted": row["accepted"], "rejected": row["rejected"]
            }
        return distributions

    def get_tasks(
        self,
        run_id: str,
        limit: int = 50,
        offset: int = 0,
        accepted_only: bool = False,
    ) -> List[Dict[str, Any]]:
        """Retrieve public task records.

        CRITICAL SECURITY INVARIANT:
        This method does NOT return reference answers or oracle inputs.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            query = """SELECT tasks.*, validations.accepted, validations.checks_json, validations.rejection_codes_json
                       FROM tasks LEFT JOIN validations ON tasks.task_id = validations.task_id WHERE tasks.run_id = ?"""
            params: List[Any] = [run_id]
            if accepted_only:
                query += " AND validation_status = 'accepted'"
            query += " ORDER BY task_id LIMIT ? OFFSET ?;"
            params.extend([limit, offset])

            cursor.execute(query, tuple(params))
            rows = cursor.fetchall()
            return [
                {
                    "schema_version": "2.0",
                    "task_id": r["task_id"],
                    "run_id": r["run_id"],
                    "image_id": r["image_id"] if "image_id" in r.keys() else None,
                    "family": r["family"],
                    "task_type": r["task_type"],
                    "difficulty": r["difficulty"],
                    "seed": r["seed"],
                    "image_path": r["image_path"],
                    "image_sha256": r["image_sha256"],
                    "question": r["question"],
                    "answer_type": r["answer_type"],
                    "options": json.loads(r["options_json"]) if "options_json" in r.keys() and r["options_json"] else None,
                    "evidence_refs": json.loads(r["evidence_refs_json"]),
                    "validation_status": r["validation_status"],
                    "validation_summary": {
                        "accepted": bool(r["accepted"]),
                        "checks_passed": sum(bool(check.get("passed")) for check in json.loads(r["checks_json"])),
                        "checks_total": len(json.loads(r["checks_json"])),
                        "rejection_codes": sorted({public_validation_code(code)
                                                   for code in json.loads(r["rejection_codes_json"])}),
                    } if r["accepted"] is not None else None,
                }
                for r in rows
            ]

    def get_task_by_id(self, run_id: str, task_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a single task record."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM tasks WHERE run_id = ? AND task_id = ?;", (run_id, task_id))
            r = cursor.fetchone()
            if not r:
                return None
            return {
                "schema_version": "2.0",
                "task_id": r["task_id"],
                "run_id": r["run_id"],
                "image_id": r["image_id"] if "image_id" in r.keys() else None,
                "family": r["family"],
                "task_type": r["task_type"],
                "difficulty": r["difficulty"],
                "seed": r["seed"],
                "image_path": r["image_path"],
                "image_sha256": r["image_sha256"],
                "question": r["question"],
                "answer_type": r["answer_type"],
                "options": json.loads(r["options_json"]) if "options_json" in r.keys() and r["options_json"] else None,
                "evidence_refs": json.loads(r["evidence_refs_json"]),
                "validation_status": r["validation_status"],
            }

    def get_task_for_review(self, run_id: str, task_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a task for authorized human reviewer inspection.

        Includes public task data, validation report, and reference answer.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT t.*, v.accepted, v.checks_json, v.rejection_codes_json, v.validator_version,
                   a.reference_answer, a.scoring_rule_json, a.oracle_inputs_json, a.reference_method
            FROM tasks t
            LEFT JOIN validations v ON t.task_id = v.task_id
            LEFT JOIN answer_keys a ON t.task_id = a.task_id
            WHERE t.run_id = ? AND t.task_id = ?;
            """, (run_id, task_id))
            row = cursor.fetchone()
            if not row:
                return None

            img_id = row["image_id"] if "image_id" in row.keys() else None
            options = json.loads(row["options_json"]) if "options_json" in row.keys() and row["options_json"] else None

            # Check for scene annotations and mask files
            run_dir = self.get_run_dir(run_id)
            scene_ann = None
            if img_id:
                ann_path = run_dir / "private" / "annotations" / f"{img_id}.json"
                if ann_path.exists():
                    try:
                        scene_ann = json.loads(ann_path.read_text(encoding="utf-8"))
                    except Exception:
                        pass

            mask_exists = False
            if img_id:
                mask_path = run_dir / "private" / "masks" / f"{img_id}.png"
                mask_exists = mask_path.exists()
            if not mask_exists:
                mask_path = run_dir / "private" / "masks" / f"{task_id}.png"
                mask_exists = mask_path.exists()

            return {
                "task": {
                    "schema_version": "2.0",
                    "task_id": row["task_id"],
                    "run_id": row["run_id"],
                    "image_id": img_id,
                    "family": row["family"],
                    "task_type": row["task_type"],
                    "difficulty": row["difficulty"],
                    "seed": row["seed"],
                    "image_path": row["image_path"],
                    "image_sha256": row["image_sha256"],
                    "question": row["question"],
                    "answer_type": row["answer_type"],
                    "options": options,
                    "evidence_refs": json.loads(row["evidence_refs_json"]),
                    "validation_status": row["validation_status"],
                },
                "validation": {
                    "task_id": row["task_id"],
                    "accepted": bool(row["accepted"]),
                    "checks": json.loads(row["checks_json"]) if row["checks_json"] else [],
                    "rejection_codes": json.loads(row["rejection_codes_json"]) if row["rejection_codes_json"] else [],
                    "validator_version": row["validator_version"],
                },
                "reviewer_answer_key": {
                    "task_id": row["task_id"],
                    "reference_answer": row["reference_answer"],
                    "answer_type": row["answer_type"],
                    "scoring_rule": json.loads(row["scoring_rule_json"]) if row["scoring_rule_json"] else {},
                    "oracle_inputs": json.loads(row["oracle_inputs_json"]) if row["oracle_inputs_json"] else {},
                    "reference_method": row["reference_method"],
                } if row["reference_answer"] else None,
                "scene_annotation": scene_ann,
                "has_mask": mask_exists,
            }

    def get_mask_path(self, run_id: str, task_id: str) -> Optional[Path]:
        """Safely retrieve path to private binary mask for an authorized reviewer."""
        run_dir = self.get_run_dir(run_id)
        task = self.get_task_by_id(run_id, task_id)
        img_id = task.get("image_id") if task else None
        candidates = []
        if img_id:
            candidates.append(run_dir / "private" / "masks" / f"{img_id}.png")
        candidates.append(run_dir / "private" / "masks" / f"{task_id}.png")
        for p in candidates:
            if p.exists() and p.is_file():
                return p
        return None

    def get_instance_mask_path(self, run_id: str, task_id: str) -> Optional[Path]:
        """Safely retrieve path to private instance mask for an authorized reviewer."""
        run_dir = self.get_run_dir(run_id)
        task = self.get_task_by_id(run_id, task_id)
        img_id = task.get("image_id") if task else None
        candidates = []
        if img_id:
            candidates.append(run_dir / "private" / "instances" / f"{img_id}.png")
        candidates.append(run_dir / "private" / "instances" / f"{task_id}.png")
        for p in candidates:
            if p.exists() and p.is_file():
                return p
        return None

    def get_answer_key_map(self, run_id: str) -> Dict[str, AnswerKeyRecord]:
        """Internal server-side helper to load answer keys for evaluation scoring only."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM answer_keys WHERE run_id = ?;", (run_id,))
            rows = cursor.fetchall()
            return {
                r["task_id"]: AnswerKeyRecord(
                    task_id=r["task_id"],
                    reference_answer=r["reference_answer"],
                    answer_type=r["answer_type"],
                    scoring_rule=json.loads(r["scoring_rule_json"]),
                    oracle_inputs=json.loads(r["oracle_inputs_json"]),
                    reference_method=r["reference_method"],
                )
                for r in rows
            }

    def save_evaluation(
        self,
        summary: EvaluationSummary,
        predictions: List[ModelPrediction],
        status: str = "completed",
    ) -> None:
        """Save model evaluation summary and individual predictions."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT OR REPLACE INTO evaluations (
                evaluation_id, run_id, model_id, status,
                total_tasks, evaluated_tasks, successful_requests, failed_requests,
                correct_count, accuracy, difficulty_breakdown_json, task_type_breakdown_json,
                created_at, is_mock, provider_id, provenance_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                summary.evaluation_id, summary.run_id, summary.model_id, status,
                summary.total_tasks, summary.evaluated_tasks, summary.successful_requests,
                summary.failed_requests, summary.correct_count, summary.accuracy,
                json.dumps(summary.difficulty_breakdown), json.dumps(summary.task_type_breakdown),
                summary.created_at,
                summary.is_mock, summary.provider_id, json.dumps(summary.provenance),
            ))

            for p in predictions:
                cursor.execute("""
                INSERT INTO predictions (
                    evaluation_id, task_id, model_id, response_text, parsed_answer,
                    status, latency_ms, tokens, scoring_rule_version, correct, error_message,
                    error_category, is_mock, provider_id, provenance_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
                    p.evaluation_id, p.task_id, p.model_id, p.response_text,
                    p.parsed_answer, p.status, p.latency_ms, p.tokens,
                    p.scoring_rule_version, 1 if p.correct is True else (0 if p.correct is False else None),
                    p.error_message,
                    p.error_category, p.is_mock, p.provider_id, json.dumps(p.provenance),
                ))

            conn.commit()

    def get_evaluation(self, evaluation_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve evaluation summary and predictions."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM evaluations WHERE evaluation_id = ?;", (evaluation_id,))
            row = cursor.fetchone()
            if not row:
                return None

            cursor.execute("SELECT * FROM predictions WHERE evaluation_id = ? ORDER BY id;", (evaluation_id,))
            pred_rows = cursor.fetchall()
            predictions = [
                {
                    "task_id": pr["task_id"],
                    "model_id": pr["model_id"],
                    "response_text": pr["response_text"],
                    "parsed_answer": pr["parsed_answer"],
                    "status": pr["status"],
                    "latency_ms": pr["latency_ms"],
                    "tokens": pr["tokens"],
                    "correct": bool(pr["correct"]) if pr["correct"] is not None else None,
                    "error_message": pr["error_message"],
                    "error_category": pr["error_category"],
                    "is_mock": bool(pr["is_mock"]) if pr["is_mock"] is not None else None,
                    "provider_id": pr["provider_id"],
                    "provenance": json.loads(pr["provenance_json"]),
                    "scoring_rule_version": pr["scoring_rule_version"],
                }
                for pr in pred_rows
            ]

            return {**self._evaluation_metadata(row), "predictions": predictions}

    @staticmethod
    def _evaluation_metadata(row: sqlite3.Row) -> Dict[str, Any]:
        is_mock = bool(row["is_mock"]) if row["is_mock"] is not None else None
        return {
            "evaluation_id": row["evaluation_id"],
            "run_id": row["run_id"],
            "model_id": row["model_id"],
            "status": row["status"],
            "total_tasks": row["total_tasks"],
            "evaluated_tasks": row["evaluated_tasks"],
            "successful_requests": row["successful_requests"],
            "failed_requests": row["failed_requests"],
            "correct_count": row["correct_count"],
            "incorrect_count": max(0, row["successful_requests"] - row["correct_count"]),
            "accuracy": row["accuracy"],
            "difficulty_breakdown": json.loads(row["difficulty_breakdown_json"]),
            "task_type_breakdown": json.loads(row["task_type_breakdown_json"]),
            "created_at": row["created_at"],
            "is_mock": is_mock,
            "provider_id": row["provider_id"],
            "provenance": json.loads(row["provenance_json"]),
            "evaluation_mode": evaluation_mode(is_mock, row["provider_id"], row["successful_requests"]),
        }

    def list_evaluations_for_run(self, run_id: str) -> List[Dict[str, Any]]:
        """List all evaluations conducted for a specific benchmark run."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM evaluations WHERE run_id = ? ORDER BY created_at DESC;", (run_id,))
            rows = cursor.fetchall()
            return [self._evaluation_metadata(row) for row in rows]

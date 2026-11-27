"""SQLite Storage Engine and Filesystem Manager for Visual Task Factory.

Maintains strict physical and access boundaries between public task records
and restricted answer keys.
"""

from __future__ import annotations

import json
import datetime
import re
import secrets
import shutil
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .schemas import (
    AnswerKeyRecord,
    EvaluationSummary,
    EvaluationCheckpointPlan,
    ModelPrediction,
    RunManifest,
    TaskRecord,
    ValidationReportRecord,
    evaluation_mode,
    public_task_set_sha256,
    public_validation_code,
)

DEFAULT_DB_PATH = Path("data/benchmark.db")
EVALUATION_LEASE_TTL = 150.0


class EvaluationConflict(ValueError):
    """A request or task conflicts with durable execution state."""


class EvaluationLeaseLost(EvaluationConflict):
    """The worker no longer owns an unexpired execution lease."""


class EvaluationBusy(EvaluationConflict):
    """Another worker owns the unexpired execution lease."""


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
            cursor.execute("BEGIN IMMEDIATE")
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
                else:
                    additions.update({"client_request_id": "TEXT", "request_fingerprint": "TEXT",
                        "checkpoint_version": "INTEGER NOT NULL DEFAULT 0", "lease_token": "TEXT",
                        "lease_epoch": "INTEGER NOT NULL DEFAULT 0", "lease_expires_at": "REAL"})
                for name, definition in additions.items():
                    if name not in columns:
                        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
                # This exact ID was the built-in simulator before provenance existed.
                cursor.execute(f"""UPDATE {table} SET is_mock = 1, provider_id = 'mock',
                    provenance_json = ? WHERE model_id = 'mock_vision_v1'
                    AND is_mock IS NULL AND provider_id = 'unknown' AND provenance_json = '{{}}'""",
                    (json.dumps({"source": "legacy_mock_id_backfill"}),))
            cursor.execute("""CREATE UNIQUE INDEX IF NOT EXISTS evaluations_client_request_id
                ON evaluations(client_request_id) WHERE client_request_id IS NOT NULL""")
            cursor.execute("""CREATE TABLE IF NOT EXISTS evaluation_task_checkpoints (
                evaluation_id TEXT NOT NULL, task_id TEXT NOT NULL, ordinal INTEGER NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('pending','in_flight','completed','uncertain')),
                public_task_json TEXT NOT NULL, image_sha256 TEXT NOT NULL, prompt_sha256 TEXT NOT NULL,
                scoring_sha256 TEXT NOT NULL, prediction_id INTEGER, retry_evaluation_id TEXT,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL, claimed_at TEXT, completed_at TEXT,
                PRIMARY KEY(evaluation_id,task_id), UNIQUE(evaluation_id,ordinal),
                FOREIGN KEY(evaluation_id) REFERENCES evaluations(evaluation_id),
                FOREIGN KEY(prediction_id) REFERENCES predictions(id))""")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_runs_created ON runs(created_at DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_run_status_id ON tasks(run_id, validation_status, task_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_validations_run_id ON validations(run_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_evaluations_run_created ON evaluations(run_id, created_at DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_predictions_eval_id ON predictions(evaluation_id, id)")
            conn.commit()

    @staticmethod
    def validate_safe_id(identifier: str, label: str = "id") -> str:
        """Reject empty, path-separator, or traversal identifiers."""
        if (not isinstance(identifier, str)
                or ".." in identifier
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", identifier)):
            raise ValueError(f"Invalid {label} parameter.")
        return identifier

    def get_run_dir(self, run_id: str, *, create: bool = False) -> Path:
        """Resolve the confined directory path for a benchmark run without side-effect creation by default."""
        safe_id = self.validate_safe_id(run_id, "run_id")
        runs_root = (self.data_dir / "runs").resolve()
        run_dir = (runs_root / safe_id).resolve()
        try:
            run_dir.relative_to(runs_root)
        except ValueError as exc:
            raise ValueError("Invalid run_id path outside runs root.") from exc
        if create:
            run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir

    def ensure_run_dir(self, run_id: str) -> Path:
        """Explicitly create and return the confined run directory for write operations."""
        return self.get_run_dir(run_id, create=True)

    def resolve_existing_run_dir(self, run_id: str) -> Path:
        """Look up an existing run directory on disk without creating it."""
        run_dir = self.get_run_dir(run_id, create=False)
        if not run_dir.is_dir():
            raise FileNotFoundError(f"Run directory for '{run_id}' does not exist.")
        return run_dir

    def check_storage_capacity(self, *, max_runs: int = 500, max_bytes: int = 2 * 1024 * 1024 * 1024,
                               min_free_bytes: int = 50 * 1024 * 1024) -> None:
        """Verify run count, total stored bytes, and host free disk space stay within configured bounds."""
        with self._get_connection() as conn:
            run_count = int(conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0])
        if run_count >= max_runs:
            raise ValueError(f"Configured run storage limit reached ({run_count}/{max_runs}).")
        runs_root = self.data_dir / "runs"
        if runs_root.exists():
            used = sum(p.stat().st_size for p in runs_root.rglob("*") if p.is_file())
            if used >= max_bytes:
                raise ValueError("Configured dataset storage quota exceeded.")
        usage = shutil.disk_usage(self.data_dir)
        if usage.free < min_free_bytes:
            raise ValueError("Insufficient free disk space for dataset generation.")

    def recent_live_usage(self, window_seconds: int = 3600) -> Dict[str, int]:
        """Measure recent non-mock provider request count and token consumption in the active window."""
        cutoff = self._checkpoint_timestamp(time.time() - max(1, window_seconds))
        with self._get_connection() as conn:
            row = conn.execute(
                """SELECT COUNT(*) AS reqs, COALESCE(SUM(COALESCE(p.tokens, 0)), 0) AS toks
                   FROM predictions p
                   JOIN evaluations e ON e.evaluation_id = p.evaluation_id
                   WHERE (e.is_mock = 0 OR e.is_mock IS FALSE)
                     AND e.provider_id != 'mock'
                     AND e.created_at >= ?""",
                (cutoff,),
            ).fetchone()
            return {"requests": int(row["reqs"] or 0), "tokens": int(row["toks"] or 0)}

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

    def list_runs(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """List benchmark runs in descending order of creation with SQL pagination."""
        bounded_limit = min(max(1, limit), 500)
        bounded_offset = max(0, offset)
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM runs ORDER BY created_at DESC LIMIT ? OFFSET ?;", (bounded_limit, bounded_offset))
            rows = cursor.fetchall()
            if not rows:
                return []
            run_ids = [r["run_id"] for r in rows]
            placeholders = ",".join("?" for _ in run_ids)
            cursor.execute(
                f"""SELECT run_id, difficulty, COUNT(*) AS generated,
                           SUM(CASE WHEN validation_status = 'accepted' THEN 1 ELSE 0 END) AS accepted,
                           SUM(CASE WHEN validation_status = 'rejected' THEN 1 ELSE 0 END) AS rejected
                    FROM tasks WHERE run_id IN ({placeholders}) GROUP BY run_id, difficulty""",
                tuple(run_ids),
            )
            distributions: Dict[str, Any] = {}
            for row in cursor.fetchall():
                distribution = distributions.setdefault(row["run_id"], {
                    str(level): {"generated": 0, "accepted": 0, "rejected": 0} for level in range(1, 6)
                })
                distribution[str(row["difficulty"])] = {
                    "generated": row["generated"], "accepted": row["accepted"], "rejected": row["rejected"]
                }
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

    def create_checkpointed_evaluation(
        self, summary: EvaluationSummary, plan: List[EvaluationCheckpointPlan],
        client_request_id: Optional[str], request_fingerprint: str,
        retry_parent_id: Optional[str] = None, retry_kind: Optional[str] = None,
        expected_retry_count: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Commit the entire frozen plan before dispatch, or return the existing request."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE")
            now = self._checkpoint_timestamp(time.time())
            if client_request_id is not None:
                existing = cursor.execute("SELECT evaluation_id,request_fingerprint FROM evaluations WHERE client_request_id = ?",
                                          (client_request_id,)).fetchone()
                if existing:
                    if existing["request_fingerprint"] != request_fingerprint:
                        raise EvaluationConflict("The client request ID was already used for a different request.")
                    return {"evaluation_id": existing["evaluation_id"], "created": False}
            if not plan or len({item.task.task_id for item in plan}) != len(plan):
                raise EvaluationConflict("An evaluation requires a nonempty, unique task plan.")
            if any(item.task.run_id != summary.run_id or item.task.validation_status != "accepted" for item in plan):
                raise EvaluationConflict("Only accepted tasks from the selected run can be planned.")
            if retry_parent_id:
                parent = cursor.execute("SELECT * FROM evaluations WHERE evaluation_id = ?", (retry_parent_id,)).fetchone()
                if not parent or (parent["run_id"], parent["provider_id"], parent["model_id"]) != (
                    summary.run_id, summary.provider_id, summary.model_id):
                    raise EvaluationConflict("Retry requires the original run, provider and model.")
                if retry_kind not in {"failed", "uncertain"}:
                    raise EvaluationConflict("An explicit retry kind is required.")
                if parent["checkpoint_version"] == 0 and retry_kind == "uncertain":
                    raise EvaluationConflict("Legacy evaluations do not have uncertain checkpoints.")
                if parent["checkpoint_version"] > 0:
                    if parent["lease_token"] and (parent["lease_expires_at"] or 0) > time.time():
                        raise EvaluationBusy("The source evaluation is still running.")
                    for item in plan:
                        checkpoint = cursor.execute("""SELECT c.*,p.status AS prediction_status
                            FROM evaluation_task_checkpoints c LEFT JOIN predictions p ON p.id=c.prediction_id
                            WHERE c.evaluation_id=? AND c.task_id=?""", (retry_parent_id, item.task.task_id)).fetchone()
                        eligible = checkpoint and (checkpoint["state"] == "uncertain" if retry_kind == "uncertain"
                            else checkpoint["state"] == "completed" and checkpoint["prediction_status"] == "failed")
                        if not eligible or checkpoint["retry_evaluation_id"] is not None:
                            raise EvaluationConflict("A source task is not retryable or already belongs to a retry evaluation.")
                if expected_retry_count is not None:
                    if parent["checkpoint_version"]:
                        rows = cursor.execute("""SELECT c.task_id,c.state,p.status FROM evaluation_task_checkpoints c
                            LEFT JOIN predictions p ON p.id=c.prediction_id
                            WHERE c.evaluation_id=? AND c.retry_evaluation_id IS NULL""", (retry_parent_id,))
                        current_ids = {row["task_id"] for row in rows if row["state"] == "uncertain"} if retry_kind == "uncertain" else {
                            row["task_id"] for row in rows if row["state"] == "completed" and row["status"] == "failed"}
                    else:
                        current_ids = {row[0] for row in cursor.execute(
                            "SELECT DISTINCT task_id FROM predictions WHERE evaluation_id=? AND status='failed'", (retry_parent_id,))}
                    if len(current_ids) != expected_retry_count or current_ids != {item.task.task_id for item in plan}:
                        raise EvaluationConflict("The retryable task count changed before reservation. Review and confirm the current count.")
            provenance = {**summary.provenance, "task_ids": [item.task.task_id for item in plan],
                          "task_set_sha256": public_task_set_sha256([item.task for item in plan])}
            cursor.execute("""INSERT INTO evaluations (evaluation_id,run_id,model_id,status,total_tasks,
                evaluated_tasks,successful_requests,failed_requests,correct_count,accuracy,
                difficulty_breakdown_json,task_type_breakdown_json,created_at,is_mock,provider_id,provenance_json,
                client_request_id,request_fingerprint,checkpoint_version)
                VALUES (?,?,?,'pending',?,0,0,0,0,NULL,'{}','{}',?,?,?,?,?,?,1)""",
                (summary.evaluation_id, summary.run_id, summary.model_id, len(plan), summary.created_at,
                 summary.is_mock, summary.provider_id, json.dumps(provenance), client_request_id, request_fingerprint))
            for ordinal, item in enumerate(plan):
                cursor.execute("""INSERT INTO evaluation_task_checkpoints
                    (evaluation_id,task_id,ordinal,state,public_task_json,image_sha256,prompt_sha256,scoring_sha256,created_at,updated_at)
                    VALUES (?,?,?,'pending',?,?,?,?,?,?)""", (summary.evaluation_id, item.task.task_id, ordinal,
                    item.task.to_public_safe().model_dump_json(), item.image_sha256, item.prompt_sha256, item.scoring_sha256, now, now))
                if retry_parent_id:
                    cursor.execute("""UPDATE evaluation_task_checkpoints SET retry_evaluation_id=?,updated_at=?
                        WHERE evaluation_id=? AND task_id=? AND retry_evaluation_id IS NULL""",
                        (summary.evaluation_id, now, retry_parent_id, item.task.task_id))
            return {"evaluation_id": summary.evaluation_id, "created": True}

    def get_evaluation_by_client_request_id(self, client_request_id: str,
                                             request_fingerprint: Optional[str] = None) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            row = conn.execute("SELECT evaluation_id,request_fingerprint FROM evaluations WHERE client_request_id=?", (client_request_id,)).fetchone()
            if row and request_fingerprint is not None and row["request_fingerprint"] != request_fingerprint:
                raise EvaluationConflict("The client request ID was already used for a different request.")
        return self.get_evaluation(row["evaluation_id"]) if row else None

    def get_evaluation_plan(self, evaluation_id: str) -> List[Dict[str, Any]]:
        """Internal only: includes private scoring fingerprints, never expose through API records."""
        with self._get_connection() as conn:
            return [dict(row) for row in conn.execute("SELECT * FROM evaluation_task_checkpoints WHERE evaluation_id=? ORDER BY ordinal",
                                                    (evaluation_id,))]

    @staticmethod
    def _checkpoint_timestamp(now: float) -> str:
        return datetime.datetime.fromtimestamp(now, datetime.timezone.utc).isoformat()

    @staticmethod
    def _require_evaluation_lease(cursor, evaluation_id, token, epoch, now):
        row = cursor.execute("""SELECT * FROM evaluations WHERE evaluation_id=? AND checkpoint_version>0
            AND lease_token=? AND lease_epoch=? AND lease_expires_at>?""", (evaluation_id, token, epoch, now)).fetchone()
        if not row:
            raise EvaluationLeaseLost("The evaluation lease was lost or expired.")
        return row

    def acquire_evaluation_lease(self, evaluation_id: str, *, now: Optional[float] = None,
                                 ttl: float = EVALUATION_LEASE_TTL) -> Dict[str, Any]:
        if ttl < EVALUATION_LEASE_TTL:
            raise ValueError("The lease must outlast the capped 120 second provider timeout.")
        token = secrets.token_urlsafe(32)
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE")
            now = time.time() if now is None else now
            row = cursor.execute("SELECT * FROM evaluations WHERE evaluation_id=?", (evaluation_id,)).fetchone()
            if not row or row["checkpoint_version"] == 0:
                raise EvaluationConflict("The evaluation has no durable execution plan.")
            if row["lease_token"] and (row["lease_expires_at"] or 0) > now:
                raise EvaluationBusy("Another worker owns the active evaluation lease.")
            cursor.execute("""UPDATE evaluation_task_checkpoints SET state='uncertain',updated_at=?
                WHERE evaluation_id=? AND state='in_flight'""", (self._checkpoint_timestamp(now), evaluation_id))
            epoch = row["lease_epoch"] + 1
            cursor.execute("UPDATE evaluations SET lease_token=?,lease_epoch=?,lease_expires_at=?,status='running' WHERE evaluation_id=?",
                           (token, epoch, now + ttl, evaluation_id))
            return {"lease_token": token, "lease_epoch": epoch, "lease_expires_at": now + ttl}

    def claim_next_evaluation_task(self, evaluation_id: str, token: str, epoch: int,
                                   *, now: Optional[float] = None) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE")
            now = time.time() if now is None else now
            self._require_evaluation_lease(cursor, evaluation_id, token, epoch, now)
            if cursor.execute("SELECT 1 FROM evaluation_task_checkpoints WHERE evaluation_id=? AND state='in_flight'",
                              (evaluation_id,)).fetchone():
                raise EvaluationConflict("A task is already in flight for this evaluation.")
            row = cursor.execute("""SELECT * FROM evaluation_task_checkpoints WHERE evaluation_id=? AND state='pending'
                ORDER BY ordinal LIMIT 1""", (evaluation_id,)).fetchone()
            if not row:
                return None
            timestamp = self._checkpoint_timestamp(now)
            cursor.execute("""UPDATE evaluation_task_checkpoints SET state='in_flight',claimed_at=?,updated_at=?
                WHERE evaluation_id=? AND task_id=? AND state='pending'""", (timestamp, timestamp, evaluation_id, row["task_id"]))
            cursor.execute("UPDATE evaluations SET lease_expires_at=? WHERE evaluation_id=?", (now + EVALUATION_LEASE_TTL, evaluation_id))
            return {**dict(row), "state": "in_flight", "claimed_at": timestamp, "updated_at": timestamp}

    @staticmethod
    def _insert_prediction(cursor: sqlite3.Cursor, prediction: ModelPrediction) -> int:
        cursor.execute("""INSERT INTO predictions (evaluation_id,task_id,model_id,response_text,parsed_answer,status,
            latency_ms,tokens,scoring_rule_version,correct,error_message,error_category,is_mock,provider_id,provenance_json)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (prediction.evaluation_id, prediction.task_id, prediction.model_id,
            prediction.response_text, prediction.parsed_answer, prediction.status, prediction.latency_ms, prediction.tokens,
            prediction.scoring_rule_version, None if prediction.correct is None else int(prediction.correct),
            prediction.error_message, prediction.error_category, prediction.is_mock, prediction.provider_id, json.dumps(prediction.provenance)))
        return cursor.lastrowid

    @staticmethod
    def _refresh_checkpoint_summary(cursor: sqlite3.Cursor, evaluation_id: str) -> None:
        rows = cursor.execute("""SELECT c.public_task_json,p.status,p.correct,p.provenance_json
            FROM evaluation_task_checkpoints c JOIN predictions p ON p.id=c.prediction_id
            WHERE c.evaluation_id=? AND c.state='completed'""", (evaluation_id,)).fetchall()
        successful = sum(row["status"] == "succeeded" for row in rows)
        failed = sum(row["status"] == "failed" for row in rows)
        correct = sum(row["status"] == "succeeded" and row["correct"] == 1 for row in rows)
        difficulty, task_types, returned_models = {}, {}, set()
        for row in rows:
            task = json.loads(row["public_task_json"])
            for group, key in ((difficulty, f"Level {task['difficulty']}"), (task_types, task["task_type"])):
                entry = group.setdefault(key, {"total": 0, "correct": 0, "failed": 0})
                entry["total"] += 1
                entry["correct"] += int(row["status"] == "succeeded" and row["correct"] == 1)
                entry["failed"] += int(row["status"] == "failed")
            returned_model = json.loads(row["provenance_json"]).get("returned_model_id")
            if returned_model:
                returned_models.add(returned_model)
        for group in (difficulty, task_types):
            for entry in group.values():
                scored = entry["total"] - entry["failed"]
                entry["accuracy"] = round(entry["correct"] / scored, 4) if scored else None
        provenance = json.loads(cursor.execute("SELECT provenance_json FROM evaluations WHERE evaluation_id=?", (evaluation_id,)).fetchone()[0])
        provenance["returned_model_ids"] = sorted(returned_models)
        cursor.execute("""UPDATE evaluations SET evaluated_tasks=?,successful_requests=?,failed_requests=?,correct_count=?,accuracy=?,
            difficulty_breakdown_json=?,task_type_breakdown_json=?,provenance_json=? WHERE evaluation_id=?""",
            (len(rows), successful, failed, correct, round(correct / successful, 4) if successful else None,
             json.dumps(difficulty), json.dumps(task_types), json.dumps(provenance), evaluation_id))

    def complete_evaluation_task(self, evaluation_id: str, task_id: str, prediction: ModelPrediction,
                                 token: str, epoch: int, *, now: Optional[float] = None) -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE")
            now = time.time() if now is None else now
            owner = self._require_evaluation_lease(cursor, evaluation_id, token, epoch, now)
            row = cursor.execute("SELECT * FROM evaluation_task_checkpoints WHERE evaluation_id=? AND task_id=?",
                                 (evaluation_id, task_id)).fetchone()
            if not row or row["state"] != "in_flight" or (prediction.evaluation_id, prediction.task_id,
                prediction.model_id, prediction.provider_id) != (evaluation_id, task_id, owner["model_id"], owner["provider_id"]):
                raise EvaluationConflict("The prediction does not match the claimed evaluation task.")
            stored_mock = bool(owner["is_mock"]) if owner["is_mock"] is not None else None
            if prediction.is_mock is not stored_mock or any(prediction.provenance.get(field) != row[field]
                for field in ("image_sha256", "prompt_sha256")):
                raise EvaluationConflict("The prediction identity or actual public input hashes changed.")
            if (prediction.status not in {"succeeded", "failed"}
                or (prediction.status == "failed" and prediction.correct is not None)
                or (prediction.status == "succeeded" and prediction.correct is None)):
                raise EvaluationConflict("A completed request must have a valid scored or failed outcome.")
            prediction_id = self._insert_prediction(cursor, prediction)
            timestamp = self._checkpoint_timestamp(now)
            cursor.execute("""UPDATE evaluation_task_checkpoints SET state='completed',prediction_id=?,completed_at=?,updated_at=?
                WHERE evaluation_id=? AND task_id=?""", (prediction_id, timestamp, timestamp, evaluation_id, task_id))
            self._refresh_checkpoint_summary(cursor, evaluation_id)

    def finish_evaluation(self, evaluation_id: str, token: str, epoch: int, *, now: Optional[float] = None) -> None:
        self._release_evaluation(evaluation_id, token, epoch, now=now, interrupted=False)

    def interrupt_evaluation(self, evaluation_id: str, token: str, epoch: int, *, now: Optional[float] = None) -> None:
        self._release_evaluation(evaluation_id, token, epoch, now=now, interrupted=True)

    def _release_evaluation(self, evaluation_id, token, epoch, *, now, interrupted):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE")
            now = time.time() if now is None else now
            self._require_evaluation_lease(cursor, evaluation_id, token, epoch, now)
            if not interrupted and cursor.execute("SELECT 1 FROM evaluation_task_checkpoints WHERE evaluation_id=? AND state='in_flight'",
                                                  (evaluation_id,)).fetchone():
                raise EvaluationConflict("An in-flight request must complete or be marked uncertain before release.")
            if interrupted:
                cursor.execute("UPDATE evaluation_task_checkpoints SET state='uncertain',updated_at=? WHERE evaluation_id=? AND state='in_flight'",
                               (self._checkpoint_timestamp(now), evaluation_id))
            remaining = cursor.execute("SELECT 1 FROM evaluation_task_checkpoints WHERE evaluation_id=? AND state!='completed' LIMIT 1",
                                       (evaluation_id,)).fetchone()
            self._refresh_checkpoint_summary(cursor, evaluation_id)
            row = cursor.execute("SELECT successful_requests,failed_requests FROM evaluations WHERE evaluation_id=?", (evaluation_id,)).fetchone()
            status = "interrupted" if remaining else "partial" if row["successful_requests"] and row["failed_requests"] else "failed" if row["failed_requests"] else "completed"
            cursor.execute("UPDATE evaluations SET status=?,lease_token=NULL,lease_expires_at=NULL WHERE evaluation_id=?", (status, evaluation_id))

    def save_evaluation(
        self,
        summary: EvaluationSummary,
        predictions: List[ModelPrediction],
        status: str = "completed",
    ) -> None:
        """Save model evaluation summary and individual predictions."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE")
            existing = cursor.execute("SELECT checkpoint_version FROM evaluations WHERE evaluation_id=?", (summary.evaluation_id,)).fetchone()
            if existing and existing["checkpoint_version"] > 0:
                raise EvaluationConflict("Durable evaluations must be updated through their fenced checkpoints.")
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

            stats = self._checkpoint_counts(cursor, evaluation_id=evaluation_id)
            return {**self._evaluation_metadata(row, stats.get(evaluation_id)), "predictions": predictions}

    @staticmethod
    def _checkpoint_counts(cursor: sqlite3.Cursor, *, evaluation_id=None, run_id=None) -> Dict[str, Any]:
        query = """SELECT c.evaluation_id,c.state,c.retry_evaluation_id,p.status AS prediction_status
            FROM evaluation_task_checkpoints c LEFT JOIN predictions p ON p.id=c.prediction_id WHERE """
        if evaluation_id is not None:
            query += "c.evaluation_id=?"
            parameter = evaluation_id
        else:
            query += "c.evaluation_id IN (SELECT evaluation_id FROM evaluations WHERE run_id=?)"
            parameter = run_id
        statistics = {}
        for checkpoint in cursor.execute(query, (parameter,)):
            entry = statistics.setdefault(checkpoint["evaluation_id"], {
                "checkpoint_counts": dict.fromkeys(("pending", "in_flight", "completed", "uncertain"), 0),
                "retryable_failed": 0, "retryable_uncertain": 0, "retry_children": set()})
            entry["checkpoint_counts"][checkpoint["state"]] += 1
            if checkpoint["retry_evaluation_id"]:
                entry["retry_children"].add(checkpoint["retry_evaluation_id"])
            elif checkpoint["state"] == "uncertain":
                entry["retryable_uncertain"] += 1
            elif checkpoint["state"] == "completed" and checkpoint["prediction_status"] == "failed":
                entry["retryable_failed"] += 1
        for entry in statistics.values():
            entry["retry_children"] = sorted(entry["retry_children"])
        return statistics

    @staticmethod
    def _evaluation_metadata(row: sqlite3.Row, checkpoint_stats: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        is_mock = bool(row["is_mock"]) if row["is_mock"] is not None else None
        active = bool(row["lease_token"] and (row["lease_expires_at"] or 0) > time.time())
        counts = checkpoint_stats["checkpoint_counts"] if checkpoint_stats else None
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
            "client_request_id": row["client_request_id"],
            "checkpoint_version": row["checkpoint_version"],
            "checkpoint_counts": counts,
            "retryable_failed": checkpoint_stats["retryable_failed"] if checkpoint_stats else row["failed_requests"],
            "retryable_uncertain": checkpoint_stats["retryable_uncertain"] if checkpoint_stats else 0,
            "retry_children": checkpoint_stats["retry_children"] if checkpoint_stats else [],
            "execution": {"lease_active": active, "lease_epoch": row["lease_epoch"],
                          "lease_expires_at": row["lease_expires_at"]} if row["checkpoint_version"] else None,
            "resume_available": bool(counts and not active and (counts["pending"] or counts["in_flight"] or row["status"] == "running")),
        }

    def list_evaluations_for_run(self, run_id: str, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """List evaluations conducted for a specific benchmark run with SQL pagination."""
        bounded_limit = min(max(1, limit), 500)
        bounded_offset = max(0, offset)
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM evaluations WHERE run_id = ? ORDER BY created_at DESC LIMIT ? OFFSET ?;",
                (run_id, bounded_limit, bounded_offset),
            )
            rows = cursor.fetchall()
            stats = self._checkpoint_counts(cursor, run_id=run_id)
            return [self._evaluation_metadata(row, stats.get(row["evaluation_id"])) for row in rows]

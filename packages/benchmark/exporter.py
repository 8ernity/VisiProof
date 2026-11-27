"""Dataset Exporter and Packaging Engine for Visual Task Factory.

Exports benchmark runs to canonical JSONL and Parquet formats and creates secure ZIP bundles,
strictly enforcing answer-key isolation and validation data sanitization during export.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import zipfile
from pathlib import Path
from typing import List, Optional
import pandas as pd

from .schemas import (
    AnswerKeyRecord,
    RunManifest,
    TaskRecord,
    ValidationReportRecord,
    public_run_metadata,
    public_task_set_sha256,
)


class DatasetExporter:
    """Exports and packages benchmark run artifacts."""

    @staticmethod
    def export_run_artifacts(
        run_dir: Path,
        manifest: RunManifest,
        tasks: List[TaskRecord],
        answers: List[AnswerKeyRecord],
        validations: List[ValidationReportRecord],
        output_format: str = "jsonl",
    ) -> None:
        """Write public tasks, restricted answer keys, validation logs, and manifest to run directory."""
        run_dir.mkdir(parents=True, exist_ok=True)

        # 1. Public task records (NO ANSWER KEYS, NO INSTANCE LEAKAGE IN EVIDENCE_REFS)
        tasks_file = run_dir / "tasks.jsonl"
        with tasks_file.open("w", encoding="utf-8") as f:
            for t in tasks:
                f.write(t.to_public_safe().model_dump_json() + "\n")

        # 2. Restricted answer key records
        ans_file = run_dir / "answer_key.jsonl"
        with ans_file.open("w", encoding="utf-8") as f:
            for a in answers:
                f.write(a.model_dump_json() + "\n")

        # 3. Full diagnostic validation report records (for reviewers)
        val_file = run_dir / "validation.jsonl"
        with val_file.open("w", encoding="utf-8") as f:
            for v in validations:
                f.write(v.model_dump_json() + "\n")

        # 4. Public-safe validation report records (zero answer disclosure)
        val_public_file = run_dir / "validation_public.jsonl"
        with val_public_file.open("w", encoding="utf-8") as f:
            for v in validations:
                f.write(v.to_public_safe().model_dump_json() + "\n")

        # 5. Parquet export when requested or alongside JSONL
        try:
            if tasks:
                df_tasks = pd.DataFrame([t.to_public_safe().model_dump() for t in tasks])
                df_tasks.to_parquet(run_dir / "tasks.parquet", index=False)

            if answers:
                df_ans = pd.DataFrame([a.model_dump() for a in answers])
                # Convert dict columns to json strings for clean parquet serialization
                for col in ["scoring_rule", "oracle_inputs"]:
                    if col in df_ans.columns:
                        df_ans[col] = df_ans[col].apply(json.dumps)
                df_ans.to_parquet(run_dir / "answer_key.parquet", index=False)

            if validations:
                df_val = pd.DataFrame([v.model_dump() for v in validations])
                if "checks" in df_val.columns:
                    df_val["checks"] = df_val["checks"].apply(json.dumps)
                df_val.to_parquet(run_dir / "validation.parquet", index=False)

                df_val_pub = pd.DataFrame([v.to_public_safe().model_dump() for v in validations])
                if "checks" in df_val_pub.columns:
                    df_val_pub["checks"] = df_val_pub["checks"].apply(json.dumps)
                df_val_pub.to_parquet(run_dir / "validation_public.parquet", index=False)
        except Exception as e:
            # Never silently suppress Parquet serialization errors when Parquet was requested
            if output_format == "parquet":
                raise RuntimeError(f"Parquet serialization failed for requested output format: {str(e)}") from e
            import logging
            logging.getLogger(__name__).warning("Parquet serialization skipped or encountered issue: %s", e)

        # 6. Run manifest
        manifest_file = run_dir / "manifest.json"
        manifest_file.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

    @staticmethod
    def create_export_zip_file(
        run_dir: Path,
        include_answer_key: bool = False,
        output_format: str = "jsonl",
        max_archive_bytes: Optional[int] = None,
    ) -> Path:
        """Create a file-backed temporary ZIP bundle so large exports avoid full-archive memory buffering.

        Caller is responsible for unlinking the returned temporary Path after streaming/reading.
        """
        public_tasks = []
        if not include_answer_key:
            task_file = run_dir / "tasks.jsonl"
            if task_file.exists():
                public_tasks = [json.loads(line) for line in task_file.read_text(encoding="utf-8").splitlines() if line.strip()]
                public_tasks = [TaskRecord(**task).to_public_safe().model_dump()
                                for task in public_tasks if task.get("validation_status") == "accepted"]
            if output_format == "parquet":
                if not (run_dir / "tasks.parquet").exists():
                    raise FileNotFoundError("Requested Parquet export failed: 'tasks.parquet' was not found.")
                frame = pd.read_parquet(run_dir / "tasks.parquet")
                public_tasks = [TaskRecord(**record).to_public_safe().model_dump()
                                for record in frame[frame["validation_status"].eq("accepted")].to_dict("records")]
        public_images = {task["image_path"] for task in public_tasks}
        public_ids = {task["task_id"] for task in public_tasks}

        fd, tmp_name = tempfile.mkstemp(prefix="visiproof_export_", suffix=".zip")
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            with zipfile.ZipFile(tmp_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
                manifest_path = run_dir / "manifest.json"
                if manifest_path.exists():
                    if include_answer_key:
                        zf.write(manifest_path, arcname="manifest.json")
                    else:
                        manifest = public_run_metadata(json.loads(manifest_path.read_text(encoding="utf-8")))
                        manifest["export_scope"] = "accepted_tasks"
                        manifest["exported_tasks"] = len(public_tasks)
                        manifest["exported_task_set_sha256"] = public_task_set_sha256(
                            [TaskRecord(**record) for record in public_tasks])
                        manifest["exported_task_hash_scope"] = "accepted_tasks"
                        manifest["artifacts"] = {"tasks": f"tasks.{output_format}", "validation": f"validation.{output_format}",
                                                 "manifest": "manifest.json", "images_dir": "images/"}
                        zf.writestr("manifest.json", json.dumps(manifest, indent=2))

                if output_format == "parquet":
                    tasks_pq = run_dir / "tasks.parquet"
                    if tasks_pq.exists():
                        if include_answer_key:
                            zf.write(tasks_pq, arcname="tasks.parquet")
                        else:
                            buffer = io.BytesIO()
                            pd.DataFrame(public_tasks, columns=list(TaskRecord.model_fields)).to_parquet(buffer, index=False)
                            zf.writestr("tasks.parquet", buffer.getvalue())
                    else:
                        raise FileNotFoundError(
                            f"Requested Parquet export failed: 'tasks.parquet' was not found in {run_dir}."
                        )

                    if include_answer_key:
                        val_pq = run_dir / "validation.parquet"
                        if val_pq.exists():
                            zf.write(val_pq, arcname="validation.parquet")
                        else:
                            raise FileNotFoundError(
                                f"Requested Parquet export failed: 'validation.parquet' was not found in {run_dir}."
                            )
                        ans_pq = run_dir / "answer_key.parquet"
                        if ans_pq.exists():
                            zf.write(ans_pq, arcname="answer_key.parquet")
                        else:
                            raise FileNotFoundError(
                                f"Requested Parquet export failed: 'answer_key.parquet' was not found in {run_dir}."
                            )
                    else:
                        val_pub_pq = run_dir / "validation_public.parquet"
                        if val_pub_pq.exists():
                            frame = pd.read_parquet(val_pub_pq)
                            safe_records = []
                            for record in frame[frame["task_id"].isin(public_ids)].to_dict("records"):
                                if isinstance(record.get("checks"), str):
                                    record["checks"] = json.loads(record["checks"])
                                safe = ValidationReportRecord(**record).to_public_safe().model_dump()
                                safe["checks"] = json.dumps(safe["checks"])
                                safe_records.append(safe)
                            buffer = io.BytesIO()
                            pd.DataFrame(safe_records, columns=list(ValidationReportRecord.model_fields)).to_parquet(buffer, index=False)
                            zf.writestr("validation.parquet", buffer.getvalue())
                        else:
                            raise FileNotFoundError(
                                f"Requested Parquet export failed: 'validation_public.parquet' was not found in {run_dir}."
                            )
                else:
                    tasks_path = run_dir / "tasks.jsonl"
                    if tasks_path.exists():
                        if include_answer_key:
                            zf.write(tasks_path, arcname="tasks.jsonl")
                        else:
                            zf.writestr("tasks.jsonl", "".join(json.dumps(task) + "\n" for task in public_tasks))

                    if include_answer_key:
                        val_path = run_dir / "validation.jsonl"
                        if val_path.exists():
                            zf.write(val_path, arcname="validation.jsonl")
                        ans_path = run_dir / "answer_key.jsonl"
                        if ans_path.exists():
                            zf.write(ans_path, arcname="answer_key.jsonl")
                    else:
                        val_pub_path = run_dir / "validation_public.jsonl"
                        if val_pub_path.exists():
                            records = [json.loads(line) for line in val_pub_path.read_text(encoding="utf-8").splitlines() if line.strip()]
                            zf.writestr("validation.jsonl", "".join(
                                ValidationReportRecord(**record).to_public_safe().model_dump_json() + "\n"
                                for record in records if record["task_id"] in public_ids))
                        else:
                            val_path = run_dir / "validation.jsonl"
                            if val_path.exists():
                                sanitized_lines = []
                                for line in val_path.read_text(encoding="utf-8").splitlines():
                                    if not line.strip():
                                        continue
                                    rec = ValidationReportRecord.model_validate_json(line)
                                    if rec.task_id in public_ids:
                                        sanitized_lines.append(rec.to_public_safe().model_dump_json())
                                zf.writestr("validation.jsonl", "\n".join(sanitized_lines) + "\n")

                images_dir = run_dir / "images"
                if images_dir.exists():
                    for img_file in images_dir.glob("*.png"):
                        image_path = f"images/{img_file.name}"
                        if include_answer_key or image_path in public_images:
                            zf.write(img_file, arcname=image_path)

                if include_answer_key:
                    private_dir = run_dir / "private"
                    if private_dir.exists():
                        for p_file in private_dir.rglob("*"):
                            if p_file.is_file():
                                rel = p_file.relative_to(run_dir)
                                zf.write(p_file, arcname=str(rel).replace("\\", "/"))

            if max_archive_bytes is not None and tmp_path.stat().st_size > max_archive_bytes:
                raise ValueError("Export archive exceeds configured maximum size limit.")
            return tmp_path
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

    @staticmethod
    def create_export_zip(
        run_dir: Path,
        include_answer_key: bool = False,
        output_format: str = "jsonl",
        max_archive_bytes: Optional[int] = None,
    ) -> bytes:
        """Create a ZIP bundle of the benchmark dataset via temporary disk backing.

        Security Invariants:
        1. When include_answer_key=False, answer_key files are completely excluded.
        2. When include_answer_key=False, validation records are strictly sanitized using
           to_public_safe(), preventing any ground truth answer leakage.
        3. Protects against Zip-Slip path manipulation.
        """
        tmp_path = DatasetExporter.create_export_zip_file(
            run_dir,
            include_answer_key=include_answer_key,
            output_format=output_format,
            max_archive_bytes=max_archive_bytes,
        )
        try:
            return tmp_path.read_bytes()
        finally:
            tmp_path.unlink(missing_ok=True)

    @staticmethod
    def verify_export_bundle(zip_bytes: bytes) -> dict:
        """Verify the structural integrity and security invariants of an exported ZIP bundle."""
        zip_buffer = io.BytesIO(zip_bytes)
        with zipfile.ZipFile(zip_buffer, mode="r") as zf:
            namelist = zf.namelist()
            # Zip-Slip check: no file should contain '..' or start with '/'
            for name in namelist:
                if ".." in name or name.startswith("/") or name.startswith("\\"):
                    raise ValueError(f"Insecure path detected in ZIP entry: {name}")

            has_manifest = "manifest.json" in namelist
            has_tasks = "tasks.jsonl" in namelist or "tasks.parquet" in namelist
            has_validation = "validation.jsonl" in namelist or "validation.parquet" in namelist
            has_answer_key = "answer_key.jsonl" in namelist or "answer_key.parquet" in namelist
            image_count = sum(1 for n in namelist if n.startswith("images/") and n.endswith(".png"))

            return {
                "valid": has_manifest and has_tasks,
                "has_manifest": has_manifest,
                "has_tasks": has_tasks,
                "has_validation": has_validation,
                "has_answer_key": has_answer_key,
                "image_count": image_count,
                "total_entries": len(namelist),
            }

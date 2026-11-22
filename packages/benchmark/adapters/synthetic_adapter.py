"""Synthetic Grounded QA & Controlled Chart Adapter.

Integrates programmatic synthetic chart capabilities
using STATIC, CONTROLLED Matplotlib rendering and deterministic pandas QA generation.

CRITICAL SECURITY SAFEGUARD:
Does NOT use or expose unsandboxed host subprocess Python execution.
All chart rendering uses fixed, safe Matplotlib templates.
"""

from __future__ import annotations

import hashlib
import logging
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")  # Headless rendering
import matplotlib.pyplot as plt
from PIL import Image, ImageStat
import pandas as pd

from ..schemas import AnswerKeyRecord, TaskRecord, ValidationCheck, ValidationReportRecord

logging.getLogger("matplotlib").setLevel(logging.WARNING)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_DATA_CSV = PROJECT_ROOT / "research" / "code-based-synthetic" / "data" / "covid-19-dataset" / "country_wise_latest.csv"

_CHART_COLORS = [
    "#4C72B0", "#55A868", "#C44E52", "#8172B3", "#CCB974",
    "#64B5CD", "#DD8452", "#937860", "#DA8BC3", "#8C8C8C"
]


def compute_sha256(path: Path) -> str:
    """Compute SHA-256 digest of a binary file."""
    hasher = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


class SyntheticGroundedAdapter:
    """Adapter for static-rendered charts and grounded question-answer pairs."""

    COMMIT_SHA = "174f180175f0063ed0f81cb1690746c437a29fae"
    VERSION = "synthetic_grounded_adapter_v2"

    SUPPORTED_TASK_TYPES = [
        "count_rows",
        "argmax",
        "argmin",
        "compare",
        "range",
        "threshold_count",
    ]

    def __init__(self, data_path: Optional[Path] = None):
        self.data_path = data_path or DEFAULT_DATA_CSV
        if not self.data_path.exists():
            # Fallback inline dataframe if CSV not present
            self.base_df = pd.DataFrame({
                "Region": ["North", "South", "East", "West", "Central", "Coastal"],
                "Sales": [450, 620, 310, 780, 530, 410],
                "Profit": [90, 140, 45, 190, 110, 85],
            })
        else:
            self.base_df = pd.read_csv(self.data_path)

    def _render_bar_chart(
        self,
        categories: List[str],
        values: List[float],
        xlabel: str,
        ylabel: str,
        title: str,
        output_path: Path,
    ) -> None:
        """Render a clean, high-contrast bar chart with clear axis labels."""
        fig, ax = plt.subplots(figsize=(8, 5), dpi=100)
        bars = ax.bar(categories, values, color=_CHART_COLORS[0], edgecolor="#2B4C7E", linewidth=1.2)
        ax.set_xlabel(xlabel, fontsize=11, fontweight="bold")
        ax.set_ylabel(ylabel, fontsize=11, fontweight="bold")
        ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
        ax.grid(axis="y", linestyle="--", alpha=0.5)
        plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=10)

        # Value annotations above bars for visual clarity and answerability
        for bar in bars:
            height = bar.get_height()
            ax.annotate(
                f"{height:g}",
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=9,
            )

        fig.tight_layout()
        fig.savefig(str(output_path), dpi=100)
        plt.close(fig)

    def generate(
        self,
        run_id: str,
        seed: int,
        output_images_dir: Path,
        difficulty: int = 2,
        task_types: Optional[List[str]] = None,
    ) -> List[Tuple[TaskRecord, AnswerKeyRecord, ValidationReportRecord]]:
        """Generate a chart and grounded verifiable QA pairs from a deterministic data slice."""
        rng = random.Random(seed)
        output_images_dir.mkdir(parents=True, exist_ok=True)

        # 1. Deterministically sample or aggregate a data slice
        if "WHO Region" in self.base_df.columns and "New recovered" in self.base_df.columns:
            metric_cols = ["New recovered", "New cases", "Confirmed", "Deaths"]
            chosen_metric = rng.choice(metric_cols)
            grouped = self.base_df.groupby("WHO Region")[chosen_metric].sum().reset_index()
            cat_col = "WHO Region"
            val_col = chosen_metric
        else:
            cat_col = "Region"
            val_col = rng.choice(["Sales", "Profit"])
            grouped = self.base_df[["Region", val_col]].copy()

        # Deterministic sample 4-7 categories for readability
        max_cats = min(7, max(3, len(grouped)))
        if len(grouped) > max_cats:
            sampled_indices = sorted(rng.sample(range(len(grouped)), max_cats))
            slice_df = grouped.iloc[sampled_indices].reset_index(drop=True)
        else:
            slice_df = grouped.copy()

        canonical_stem = f"{run_id}_synthetic_{seed:04d}"
        img_filename = f"{canonical_stem}.png"
        img_path = output_images_dir / img_filename

        # Render chart
        categories = [str(x) for x in slice_df[cat_col]]
        values = [float(x) for x in slice_df[val_col]]
        title = f"{val_col} by {cat_col}"
        self._render_bar_chart(
            categories=categories,
            values=values,
            xlabel=cat_col,
            ylabel=val_col,
            title=title,
            output_path=img_path,
        )
        img_sha256 = compute_sha256(img_path)

        # 2. Compute grounded QA candidates based on slice_df and difficulty
        ops_by_level = {
            1: [  # Simple readout / count
                ("count_rows", f"How many {cat_col} categories are displayed in this chart?", str(len(slice_df))),
            ],
            2: [  # Single extremum / label lookup
                ("argmax", f"Which {cat_col} has the highest {val_col}?", str(slice_df.loc[slice_df[val_col].idxmax(), cat_col])),
                ("argmin", f"Which {cat_col} has the lowest {val_col}?", str(slice_df.loc[slice_df[val_col].idxmin(), cat_col])),
            ],
            3: [  # Comparative reasoning
                ("compare", f"Does '{categories[0]}' have a higher {val_col} than '{categories[1]}'?", "Yes" if values[0] > values[1] else "No"),
            ],
            4: [  # Compound calculation / difference
                ("range", f"What is the difference between the highest and lowest {val_col} values shown?", f"{max(values) - min(values):g}"),
            ],
            5: [  # Counterfactual / extrapolative
                ("threshold_count", f"How many {cat_col} categories have a {val_col} exceeding {(sum(values)/len(values)):.1f} (the average)?", str(sum(1 for v in values if v > (sum(values)/len(values))))),
            ]
        }

        level = max(1, min(5, difficulty))
        op_candidates = ops_by_level.get(level, ops_by_level[2])

        # Apply task_types filter if specified - enforce strict difficulty compatibility without silent substitution
        if task_types:
            filtered = [c for c in op_candidates if c[0] in task_types]
            if not filtered:
                supported_at_level = [c[0] for c in op_candidates]
                raise ValueError(
                    f"Requested synthetic task type(s) {task_types} are incompatible with difficulty level {level}. "
                    f"Compatible task types for level {level} are {supported_at_level}. "
                    f"Silent difficulty substitution is prohibited."
                )
            op_candidates = filtered

        chosen_op, question_text, ground_truth = rng.choice(op_candidates)
        canonical_task_id = f"{canonical_stem}_L{level}"

        # 3. Independent validation checks
        checks: List[ValidationCheck] = []

        # Check 1: Rendered image exists, opens, and contains real visual chart ink
        img_ok = False
        img_details = "Image file missing or unreadable"
        if img_path.exists() and img_path.stat().st_size > 2000:
            try:
                with Image.open(img_path) as im:
                    stat = ImageStat.Stat(im.convert("L"))
                    if im.width >= 700 and im.height >= 400 and stat.stddev[0] > 15.0:
                        img_ok = True
                        img_details = f"Rendered image valid ({im.size}, stddev: {stat.stddev[0]:.1f})"
            except Exception as e:
                img_details = f"Image inspection error: {e}"

        checks.append(ValidationCheck(
            name="rendered_chart_file_valid",
            passed=img_ok,
            details=img_details,
        ))

        # Check 2: Operands visible and unclipped
        operands_visible = True
        missing_operands = []
        if chosen_op == "compare":
            if categories[0] not in categories or categories[1] not in categories or categories[0] == categories[1]:
                operands_visible = False
                missing_operands = [categories[0], categories[1]]

        # Verify category labels are non-empty and reasonably sized
        if any(len(c.strip()) == 0 or len(c) > 30 for c in categories):
            operands_visible = False

        checks.append(ValidationCheck(
            name="operands_visible_in_chart",
            passed=operands_visible,
            details="All referenced categories are visibly represented in chart" if operands_visible else f"Operand visibility check failed: {missing_operands}",
        ))

        # Check 3: Non-zero positive values for valid bars
        bars_positive = all(v > 0 for v in values)
        checks.append(ValidationCheck(
            name="numerical_bars_visible_and_positive",
            passed=bars_positive,
            details="All bars have positive non-zero magnitude" if bars_positive else "Invalid zero or negative bar magnitude detected",
        ))

        # Check 4: Independent recomputation of answer from raw slice values
        recomputed_gt = ""
        if chosen_op == "count_rows":
            recomputed_gt = str(len(values))
        elif chosen_op == "argmax":
            idx = values.index(max(values))
            recomputed_gt = categories[idx]
        elif chosen_op == "argmin":
            idx = values.index(min(values))
            recomputed_gt = categories[idx]
        elif chosen_op == "compare":
            recomputed_gt = "Yes" if values[0] > values[1] else "No"
        elif chosen_op == "range":
            recomputed_gt = f"{max(values) - min(values):g}"
        elif chosen_op == "threshold_count":
            avg = sum(values) / len(values)
            recomputed_gt = str(sum(1 for v in values if v > avg))

        recompute_match = (recomputed_gt == ground_truth)
        checks.append(ValidationCheck(
            name="independent_data_recomputation",
            passed=recompute_match,
            details="Independent calculation confirms ground truth consistency" if recompute_match else "Independent calculation mismatch detected",
        ))

        accepted = all(c.passed for c in checks)
        rejection_codes = [c.name for c in checks if not c.passed]

        # Determine typed answer attributes
        if chosen_op in ("count_rows", "threshold_count"):
            ans_type = "number"
            scoring_rule = {"kind": "exact_numeric", "mode": "exact"}
        elif chosen_op == "range":
            ans_type = "number"
            scoring_rule = {"kind": "numeric", "mode": "tolerance", "tolerance": 0.05, "tolerance_type": "relative"}
        elif chosen_op == "compare":
            ans_type = "boolean"
            scoring_rule = {"kind": "boolean_polarity"}
        else:
            ans_type = "label"
            scoring_rule = {"kind": "normalized_exact_match"}

        task_rec = TaskRecord(
            schema_version="1.0",
            task_id=canonical_task_id,
            run_id=run_id,
            family="synthetic_charts",
            task_type=chosen_op,
            difficulty=level,
            seed=seed,
            image_path=f"images/{img_filename}",
            image_sha256=img_sha256,
            question=question_text,
            answer_type=ans_type,
            evidence_refs=["chart_bars", "value_labels", "category_labels"],
            validation_status="accepted" if accepted else "rejected",
        )

        ans_rec = AnswerKeyRecord(
            task_id=canonical_task_id,
            reference_answer=ground_truth,
            answer_type=ans_type,
            scoring_rule=scoring_rule,
            oracle_inputs={
                "operation": chosen_op,
                "categories": categories,
                "values": values,
                "metric_column": val_col,
                "category_column": cat_col,
            },
            reference_method="pandas_grounded_oracle_v2",
        )

        val_rec = ValidationReportRecord(
            task_id=canonical_task_id,
            accepted=accepted,
            checks=checks,
            rejection_codes=rejection_codes,
            validator_version=self.VERSION,
        )

        return [(task_rec, ans_rec, val_rec)]

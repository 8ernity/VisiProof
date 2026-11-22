"""
MMAD Evaluation Methodology Adapter for VisiProof AI.
Adapts benchmark questions and predictions into the MMAD multimodal
reasoning taxonomy (classification, counting, spatial localization, region comprehension)
for rigorous error analysis and cross-model comparison.
"""

from typing import Any, Dict, List, Optional


class MMADEvaluationAdapter:
    """
    Translates VisiProof tasks and model predictions into standardized
    multimodal evaluation categories matching the MMAD benchmark taxonomy.
    """

    TAXONOMY_MAP = {
        "identification": "Classification / Semantic Identification",
        "counting": "Discrete Defect Counting",
        "spatial": "Spatial Reasoning & Quadrant Localization",
        "comparison": "Relational Comparison & Size Ranking",
        "region": "Constrained Region Comprehension",
    }

    @classmethod
    def get_canonical_category(cls, task_type: str) -> str:
        return cls.TAXONOMY_MAP.get(task_type.lower(), "General Visual Reasoning")

    @classmethod
    def categorize_failure(
        cls, task_type: str, prediction: str, ground_truth: str
    ) -> str:
        """
        Classifies prediction error into an evidence-grounded error category.
        """
        p_clean = prediction.strip().lower()
        g_clean = ground_truth.strip().lower()

        if task_type == "counting":
            try:
                p_num = int(p_clean)
                g_num = int(g_clean)
                if abs(p_num - g_num) == 1:
                    return "off_by_one_counting"
                return "severe_counting_error"
            except ValueError:
                return "format_or_parse_error"

        if task_type == "spatial":
            quadrants = ["top-left", "top-right", "bottom-left", "bottom-right"]
            if p_clean in quadrants:
                return "spatial_mislocalization"
            return "invalid_location_format"

        if task_type == "comparison":
            return "size_comparison_inversion"

        if task_type == "identification":
            return "defect_misclassification"

        if task_type == "region":
            return "region_boundary_confusion"

        return "reasoning_error"

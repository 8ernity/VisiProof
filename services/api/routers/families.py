"""Task Families and Capability Metadata endpoints."""

from typing import Any, Dict, List
from fastapi import APIRouter
from pydantic import BaseModel
from packages.benchmark.orchestrator import FAMILY_TASK_TYPES

router = APIRouter(prefix="/api/v1/families", tags=["Families"])


class FamilyMetadata(BaseModel):
    id: str
    name: str
    description: str
    source_repository: str
    source_commit: str
    supported_task_types: List[str]
    supported_difficulty_levels: List[int]
    cognitive_operations: List[str]
    evidence_types: List[str]
    validator_types: List[str]


@router.get("", response_model=List[FamilyMetadata])
async def list_families():
    """List all supported visual reasoning benchmark task families."""
    return [
        FamilyMetadata(
            id="manufacturing_defects",
            name="Manufacturing Surface Quality Inspection",
            description="High-precision industrial metal defect reasoning benchmarking scratches, cracks, dents, pitting, stains, and defect-free control.",
            source_repository="https://github.com/IshankMittal/AutoDefect-CV",
            source_commit="98c5d6d193b6a07393c220bfb5389a86d5608111",
            supported_task_types=[
                "identification",
                "counting",
                "spatial",
                "comparison",
                "region",
            ],
            supported_difficulty_levels=[1, 2, 3, 4, 5],
            cognitive_operations=[
                "Single Defect Perception & Identification (L1)",
                "Discrete Multi-Instance Counting & Quadrant Localization (L2)",
                "Relational Area Comparison & Size Ranking (L3)",
                "Compound Spatial Inspection & Region Comprehension (L4)",
                "Multi-Step Visual Reasoning & Paired Distractor Analysis (L5)",
            ],
            evidence_types=["surface_substrate", "instance_mask", "bounding_box", "spatial_marker"],
            validator_types=[
                "Independent Connected Components Analysis",
                "Bounding Box Pixel Consistency",
                "Substrate Contrast Delta Verification",
                "Deterministic Geometry Recomputation",
            ]
        ),
        FamilyMetadata(
            id="gauges",
            name="Analog Instrument & Gauge Reading",
            description="High-precision industrial speedometer, pressure gauge, and temperature dials with 5-level cognitive reasoning progression.",
            source_repository="https://github.com/bilaljawaid980/Geomatric-Reasoning-Benchmark-Dataset",
            source_commit="0681023279aec945228b44077ce20332d38fdded",
            supported_task_types=[
                "minimum_scale_value",
                "lower_or_upper_half",
                "needle_value_nearest_tick",
                "danger_zone_status",
                "quarter_range_increase"
            ],
            supported_difficulty_levels=[1, 2, 3, 4, 5],
            cognitive_operations=[
                "Perception & Minimum Scale Reading (L1)",
                "Spatial Bisection & Relational Classification (L2)",
                "Tick Rounding & Interpolation (L3)",
                "Threshold Evaluation & Safety Zone Rules (L4)",
                "Counterfactual Scale Projection & Ceiling Check (L5)"
            ],
            evidence_types=["gauge_dial", "needle_tip", "scale_ticks"],
            validator_types=["Pillow Raster Color Mask Analysis", "Exact Fraction Rational Geometry Recomputation"]
        ),
        FamilyMetadata(
            id="charts",
            name="Verifiable Scientific Bar Charts",
            description="Deterministic single-series ordered bar charts with verifiable order statistics and pixel mark annotations.",
            source_repository="VisiProof Scientific Engine",
            source_commit="5657d0dd154f385ddc4053a89fc89b103af1a097",
            supported_task_types=[
                "order_statistic_label",
                "maximum_label",
                "minimum_label"
            ],
            supported_difficulty_levels=[1, 2, 3],
            cognitive_operations=[
                "Extreme Mark Identification",
                "Order Statistic Ranking (K-th lowest/highest)",
                "Category Label Association"
            ],
            evidence_types=["statistic_mark_point", "bar_geometry", "axis_labels"],
            validator_types=["Annotation Coordinate Bounds Check", "Resolution Threshold", "Scene Ground-Truth Contract"]
        ),
        FamilyMetadata(
            id="synthetic_charts",
            name="Grounded Tabular Charts",
            description="Controlled static headless Matplotlib visualizations with verifiable pandas aggregation queries.",
            source_repository="https://github.com/dantelok/Code-based-Synthetic-Multimodal-Data-Generation",
            source_commit="174f180175f0063ed0f81cb1690746c437a29fae",
            supported_task_types=[
                "count_rows",
                "argmax",
                "argmin",
                "compare",
                "range",
                "threshold_count"
            ],
            supported_difficulty_levels=[1, 2, 3, 4, 5],
            cognitive_operations=[
                "Category Counting",
                "Max/Min Category Lookup",
                "Pairwise Bar Height Comparison",
                "Data Range Computation",
                "Average Threshold Exceedance"
            ],
            evidence_types=["chart_bars", "value_labels", "category_labels"],
            validator_types=["Operand Visibility Verification", "Pandas Ground-Truth Recomputation", "PNG File Integrity"]
        ),
        FamilyMetadata(
            id="combined",
            name="Multi-Domain Unified Benchmark",
            description="Balanced multi-domain benchmark distributing tasks across Gauges, Bar Charts, and Grounded Synthetic Charts.",
            source_repository="Multi-Source Ensemble",
            source_commit="Multi-Commit Orchestration",
            supported_task_types=sorted({task_type for family in ("gauges", "charts", "synthetic_charts")
                                         for task_type in FAMILY_TASK_TYPES[family]}),
            supported_difficulty_levels=[1, 2, 3, 4, 5],
            cognitive_operations=["Full Spectrum Visual & Mathematical Reasoning"],
            evidence_types=["multi_modal_evidence"],
            validator_types=["Independent Multi-Engine Suite"]
        ),
    ]

"""Task benchmark generator adapters with lazy loading."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .trace_adapter import TraceTaskAdapter
    from .grip_adapter import GripTaskAdapter
    from .grip_validator import GripValidationAdapter
    from .synthetic_adapter import SyntheticGroundedAdapter

__all__ = [
    "TraceTaskAdapter",
    "GripTaskAdapter",
    "GripValidationAdapter",
    "SyntheticGroundedAdapter",
]


def __getattr__(name: str):
    if name == "TraceTaskAdapter":
        from .trace_adapter import TraceTaskAdapter
        return TraceTaskAdapter
    elif name == "GripTaskAdapter":
        from .grip_adapter import GripTaskAdapter
        return GripTaskAdapter
    elif name == "GripValidationAdapter":
        from .grip_validator import GripValidationAdapter
        return GripValidationAdapter
    elif name == "SyntheticGroundedAdapter":
        from .synthetic_adapter import SyntheticGroundedAdapter
        return SyntheticGroundedAdapter
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

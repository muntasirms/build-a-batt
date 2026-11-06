"""
Structured, non-fatal generation warnings.

Fatal problems raise ``GeometryStepError``. Everything that still lets the
geometry generate - a silently applied fallback, an ignored parameter, a
design that is likely to perform poorly - is reported as a
``GenerationWarning`` so it can be exported alongside the design files.

Emitting a warning from anywhere in the codebase (generator, manifold
patterns, future physics / manufacturability checks) is a single call::

    from buildabatt.diagnostics import emit_warning

    emit_warning(
        "rib_below_laser_kerf",                    # stable, machine-readable code
        "Rib thickness is thinner than the laser kerf and will not survive cutting.",
        category="manufacturability",
        rib_thickness=self.rib_thickness,          # any extra kwargs -> parameters
    )

Warnings are captured by the innermost active ``collect_warnings()`` context.
When nothing is collecting (e.g. a generator method called directly from a
notebook) they fall back to Python's ``warnings`` module as ``GeometryWarning``
so they are never lost.
"""
from __future__ import annotations

import warnings as _py_warnings
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Iterator, List, Optional

__all__ = [
    "GenerationWarning",
    "GeometryWarning",
    "WarningCollector",
    "collect_warnings",
    "emit_warning",
    "current_step",
    "SEVERITIES",
]

#: ``info`` is purely informational; ``warning`` means the output may not be
#: what the user intended (and fails ``--strict`` runs).
SEVERITIES = ("info", "warning")


@dataclass
class GenerationWarning:
    code: str
    message: str
    severity: str = "warning"
    category: str = "geometry"
    step: Optional[str] = None
    parameters: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.severity not in SEVERITIES:
            raise ValueError(f"severity must be one of {SEVERITIES}, got {self.severity!r}")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def __str__(self) -> str:
        where = f" [{self.step}]" if self.step else ""
        return f"{self.severity.upper()} {self.code}{where}: {self.message}"


class GeometryWarning(UserWarning):
    """Python ``warnings`` category used when no collector is active."""

    def __init__(self, warning: GenerationWarning):
        super().__init__(str(warning))
        self.warning = warning


class WarningCollector:
    """Ordered, de-duplicated list of warnings for one generation run.

    The same check is often reached several times per run (e.g. the channel
    layout is built for the flow frame, the fluid domain and the wireframe),
    so identical warnings are only recorded once.
    """

    def __init__(self):
        self._warnings: List[GenerationWarning] = []
        self._seen = set()

    def add(self, warning: GenerationWarning) -> None:
        key = (warning.code, warning.step, warning.message)
        if key not in self._seen:
            self._seen.add(key)
            self._warnings.append(warning)

    def extend(self, warnings: List[GenerationWarning]) -> None:
        for w in warnings:
            self.add(w)

    @property
    def warnings(self) -> List[GenerationWarning]:
        return list(self._warnings)

    def to_list(self) -> List[Dict[str, Any]]:
        return [w.to_dict() for w in self._warnings]

    def __len__(self) -> int:
        return len(self._warnings)

    def __iter__(self) -> Iterator[GenerationWarning]:
        return iter(self._warnings)


_active_collector: ContextVar[Optional[WarningCollector]] = ContextVar("buildabatt_warning_collector", default=None)
_current_step: ContextVar[Optional[str]] = ContextVar("buildabatt_current_step", default=None)


def current_step() -> Optional[str]:
    """Name of the innermost ``@geometry_step`` currently executing, if any."""
    return _current_step.get()


@contextmanager
def collect_warnings() -> Iterator[WarningCollector]:
    """Capture every warning emitted inside the block.

    Context-local (safe under threads / asyncio). Nested collectors forward
    what they captured to the enclosing collector on exit.
    """
    parent = _active_collector.get()
    collector = WarningCollector()
    token = _active_collector.set(collector)
    try:
        yield collector
    finally:
        _active_collector.reset(token)
        if parent is not None:
            parent.extend(collector.warnings)


def emit_warning(
    code: str,
    message: str,
    *,
    severity: str = "warning",
    category: str = "geometry",
    step: Optional[str] = None,
    **parameters: Any,
) -> GenerationWarning:
    """Record a non-fatal generation warning (see module docstring)."""
    warning = GenerationWarning(
        code=code,
        message=message,
        severity=severity,
        category=category,
        step=step if step is not None else current_step(),
        parameters=parameters,
    )
    collector = _active_collector.get()
    if collector is not None:
        collector.add(warning)
    else:
        _py_warnings.warn(GeometryWarning(warning), stacklevel=2)
    return warning

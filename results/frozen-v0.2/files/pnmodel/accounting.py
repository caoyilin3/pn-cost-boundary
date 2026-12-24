"""PN-01 accounting kernel.

This module implements the bookkeeping identities in 01-形式模型.md:

* a closed energy ledger (workload energy, with setup amortised over repeats);
* a serialised latency ledger and exposed-movement share;
* the single-axis upper bound from improving movement alone;
* the conversion budget for comparing a candidate with a baseline;
* the F0--F3 fusion vector for a declared workload.

It deliberately contains no device parameters, no default energy numbers, and
no crossbar physics. Every number supplied by a caller must declare its own
source in the surrounding evaluation. The demo uses explicitly synthetic data.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import inf, isfinite
from typing import Iterable, Mapping

FUSION_LEVELS: tuple[str, ...] = ("F0", "F1", "F2", "F3")
ENERGY_TERMS: tuple[str, ...] = (
    "act", "move", "conv", "write", "overhead", "setup_amortized"
)
ENERGY_EVENT_CATEGORIES: tuple[str, ...] = ("act", "mov", "conv", "wr", "oh", "setup")


def _nonnegative(name: str, value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number")
    if not isfinite(float(value)):
        raise ValueError(f"{name} must be finite")
    if value < 0:
        raise ValueError(f"{name} must be non-negative, got {value!r}")


@dataclass(frozen=True)
class EnergyLedger:
    """Whole-workload energy, in one caller-declared unit (normally joules).

    e_setup is paid once and amortised over ``repeats`` evaluations. The
    amortised amount is included in every comparison and share below.
    e_conv is the total DAC/ADC/quantisation/format-conversion cost.
    """

    e_act: float
    e_move: float
    e_conv: float
    e_write: float
    e_oh: float = 0.0
    e_setup: float = 0.0
    repeats: int = 1

    def __post_init__(self) -> None:
        for name in ("e_act", "e_move", "e_conv", "e_write", "e_oh", "e_setup"):
            _nonnegative(name, getattr(self, name))
        if isinstance(self.repeats, bool) or not isinstance(self.repeats, int):
            raise TypeError("repeats must be an integer")
        if self.repeats < 1:
            raise ValueError("repeats must be at least 1")

    @property
    def e_setup_amortized(self) -> float:
        return self.e_setup / self.repeats

    @property
    def e_work(self) -> float:
        """Energy of one evaluation excluding the amortised one-time setup."""
        return self.e_act + self.e_move + self.e_conv + self.e_write + self.e_oh

    @property
    def e_total(self) -> float:
        return self.e_work + self.e_setup_amortized

    def fractions(self) -> dict[str, float]:
        """Return all energy shares; they sum to 1 for a positive ledger."""
        total = self.e_total
        if total <= 0:
            raise ValueError("energy fractions are undefined for a zero-energy ledger")
        parts = {
            "act": self.e_act,
            "move": self.e_move,
            "conv": self.e_conv,
            "write": self.e_write,
            "overhead": self.e_oh,
            "setup_amortized": self.e_setup_amortized,
        }
        return {name: value / total for name, value in parts.items()}

    @property
    def f_move(self) -> float:
        total = self.e_total
        if total <= 0:
            raise ValueError("energy shares are undefined for a zero-energy ledger")
        return self.e_move / total

    def energy_per_use(self, n_use: float) -> float:
        """Energy per effective (non-skipped) MAC; n_use must be positive."""
        if isinstance(n_use, bool) or not isinstance(n_use, (int, float)):
            raise TypeError("n_use must be a real number")
        if not isfinite(float(n_use)) or n_use <= 0:
            raise ValueError("n_use must be finite and positive")
        return self.e_total / n_use

    def with_move_improved(self, factor: float) -> "EnergyLedger":
        """Return a ledger whose movement energy is divided by ``factor``."""
        if isinstance(factor, bool) or not isinstance(factor, (int, float)):
            raise TypeError("factor must be a real number")
        if not isfinite(float(factor)) or factor <= 0:
            raise ValueError("factor must be finite and positive")
        return EnergyLedger(
            e_act=self.e_act,
            e_move=self.e_move / factor,
            e_conv=self.e_conv,
            e_write=self.e_write,
            e_oh=self.e_oh,
            e_setup=self.e_setup,
            repeats=self.repeats,
        )

    def move_only_gain(self, factor: float) -> float:
        """System-energy gain when *only* movement improves by ``factor``."""
        if self.e_total <= 0:
            raise ValueError("gain is undefined for a zero-energy ledger")
        return self.e_total / self.with_move_improved(factor).e_total

    @property
    def max_move_only_gain(self) -> float:
        """Limit as move energy -> 0, all other terms unchanged.

        This is a single-axis counterfactual upper bound, NOT a CIM forecast.
        It is unbounded only in the degenerate case where every term is movement.
        """
        if self.e_total <= 0:
            raise ValueError("gain is undefined for a zero-energy ledger")
        other = self.e_total - self.e_move
        if other <= 0:
            return inf
        return self.e_total / other


@dataclass(frozen=True)
class SerialLatency:
    """Latency for a non-overlapped, serialised execution only.

    For a pipelined system use the makespan/critical path instead. Components
    here are exposed times on that serial path; hidden transfer time belongs in
    neither t_move_exposed nor t_oh.
    """

    t_act: float
    t_move_exposed: float
    t_conv: float = 0.0
    t_write_exposed: float = 0.0
    t_oh: float = 0.0

    def __post_init__(self) -> None:
        for name in ("t_act", "t_move_exposed", "t_conv", "t_write_exposed", "t_oh"):
            _nonnegative(name, getattr(self, name))

    @property
    def t_total(self) -> float:
        return self.t_act + self.t_move_exposed + self.t_conv + self.t_write_exposed + self.t_oh

    @property
    def eta_move(self) -> float:
        total = self.t_total
        if total <= 0:
            raise ValueError("latency shares are undefined for a zero-time ledger")
        return self.t_move_exposed / total

    def with_move_improved(self, factor: float) -> "SerialLatency":
        if isinstance(factor, bool) or not isinstance(factor, (int, float)):
            raise TypeError("factor must be a real number")
        if not isfinite(float(factor)) or factor <= 0:
            raise ValueError("factor must be finite and positive")
        return SerialLatency(
            t_act=self.t_act,
            t_move_exposed=self.t_move_exposed / factor,
            t_conv=self.t_conv,
            t_write_exposed=self.t_write_exposed,
            t_oh=self.t_oh,
        )

    def move_only_gain(self, factor: float) -> float:
        if self.t_total <= 0:
            raise ValueError("gain is undefined for a zero-time ledger")
        return self.t_total / self.with_move_improved(factor).t_total

    @property
    def max_move_only_gain(self) -> float:
        if self.t_total <= 0:
            raise ValueError("gain is undefined for a zero-time ledger")
        other = self.t_total - self.t_move_exposed
        if other <= 0:
            return inf
        return self.t_total / other


@dataclass(frozen=True)
class ConversionBudget:
    """Headroom left for conversion after all candidate non-conversion terms.

    headroom B_C = E_baseline - (E_candidate - E_conv)
    ratio chi_C = E_conv / B_C (None when B_C <= 0)
    Candidate is strictly better iff chi_C < 1, equivalently E_candidate < E_baseline.
    """

    baseline_total: float
    candidate_without_conversion_total: float
    conversion_energy: float

    def __post_init__(self) -> None:
        for name in ("baseline_total", "candidate_without_conversion_total", "conversion_energy"):
            _nonnegative(name, getattr(self, name))

    @property
    def headroom(self) -> float:
        return self.baseline_total - self.candidate_without_conversion_total

    @property
    def candidate_total(self) -> float:
        return self.candidate_without_conversion_total + self.conversion_energy

    @property
    def ratio(self) -> float | None:
        if self.headroom <= 0:
            return None
        return self.conversion_energy / self.headroom

    @property
    def net_saving(self) -> float:
        """Positive means the candidate uses less energy than the baseline."""
        return self.baseline_total - self.candidate_total

    @property
    def passes(self) -> bool:
        """Strict energy improvement; ties do not pass."""
        return self.candidate_total < self.baseline_total


def conversion_budget(baseline: EnergyLedger, candidate: EnergyLedger) -> ConversionBudget:
    """Build the conversion budget for two whole-workload ledgers.

    Both ledgers must use the same workload, boundaries, quality constraint,
    and repeat count. Those are scientific preconditions, not things this
    arithmetic helper can verify.
    """
    candidate_without_conversion = EnergyLedger(
        e_act=candidate.e_act,
        e_move=candidate.e_move,
        e_conv=0.0,
        e_write=candidate.e_write,
        e_oh=candidate.e_oh,
        e_setup=candidate.e_setup,
        repeats=candidate.repeats,
    )
    return ConversionBudget(
        baseline_total=baseline.e_total,
        candidate_without_conversion_total=candidate_without_conversion.e_total,
        conversion_energy=candidate.e_conv,
    )


def combine_energy_ledgers(ledgers: Iterable[EnergyLedger]) -> EnergyLedger:
    """Add ledgers for serial layers sharing the same repeat count R.

    Used for an end-to-end network: compare the *summed* baseline and candidate
    ledgers, never an average of per-layer chi ratios.
    """
    items = list(ledgers)
    if not items:
        raise ValueError("at least one ledger is required")
    repeats = items[0].repeats
    if any(item.repeats != repeats for item in items):
        raise ValueError("all ledgers must share the same repeat count R")
    return EnergyLedger(
        e_act=sum(item.e_act for item in items),
        e_move=sum(item.e_move for item in items),
        e_conv=sum(item.e_conv for item in items),
        e_write=sum(item.e_write for item in items),
        e_oh=sum(item.e_oh for item in items),
        e_setup=sum(item.e_setup for item in items),
        repeats=repeats,
    )


@dataclass(frozen=True)
class FusionVector:
    """Shares of executed MAC stages at levels F0--F3 (sum to 1)."""

    f0: float
    f1: float
    f2: float
    f3: float

    def __post_init__(self) -> None:
        for level, value in zip(FUSION_LEVELS, self.as_tuple()):
            _nonnegative(f"f_{level}", value)
        if abs(sum(self.as_tuple()) - 1.0) > 1e-9:
            raise ValueError("fusion shares must sum to 1")

    @classmethod
    def from_counts(cls, counts: Mapping[str, int]) -> "FusionVector":
        """Count executed MAC stages by level; omitted levels count as zero."""
        unknown = set(counts) - set(FUSION_LEVELS)
        if unknown:
            raise ValueError(f"unknown fusion levels: {sorted(unknown)!r}")
        total = 0
        values: dict[str, int] = {}
        for level in FUSION_LEVELS:
            count = counts.get(level, 0)
            if isinstance(count, bool) or not isinstance(count, int):
                raise TypeError(f"count for {level} must be an integer")
            if count < 0:
                raise ValueError(f"count for {level} must be non-negative")
            values[level] = count
            total += count
        if total <= 0:
            raise ValueError("at least one executed MAC stage is required")
        return cls(*(values[level] / total for level in FUSION_LEVELS))

    def as_tuple(self) -> tuple[float, float, float, float]:
        return (self.f0, self.f1, self.f2, self.f3)

    def as_dict(self) -> dict[str, float]:
        return dict(zip(FUSION_LEVELS, self.as_tuple()))

    def share(self, level: str) -> float:
        if level not in FUSION_LEVELS:
            raise ValueError(f"unknown fusion level: {level!r}")
        return self.as_dict()[level]


@dataclass(frozen=True)
class EnergyEvent:
    """One bookkeeping event, not a measured physical process by itself.

    Every event must say what domain it happens in, at which declared boundary,
    what kind of event it is, and which ledger category it belongs to. A hard
    uniqueness rule in EventLedger prevents an event from being counted twice
    under different categories (for example act and mov).
    """

    event_id: str
    category: str
    domain: str
    boundary: str
    event_type: str
    energy: float

    def __post_init__(self) -> None:
        for name in ("event_id", "domain", "boundary", "event_type"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if self.category not in ENERGY_EVENT_CATEGORIES:
            raise ValueError(
                f"category must be one of {ENERGY_EVENT_CATEGORIES}, got {self.category!r}"
            )
        _nonnegative("energy", self.energy)


@dataclass(frozen=True)
class EventLedger:
    """Validated collection of energy events.

    Event IDs must be unique. This is deliberately stricter than forbidding
    only an act/mov conflict: no event may be entered twice at all. The
    conversion to EnergyLedger is the only bridge from events to category totals.
    """

    events: tuple[EnergyEvent, ...]

    def __init__(self, events: Iterable[EnergyEvent]) -> None:
        frozen_events = tuple(events)
        seen: set[str] = set()
        for event in frozen_events:
            if not isinstance(event, EnergyEvent):
                raise TypeError("EventLedger accepts EnergyEvent instances only")
            if event.event_id in seen:
                raise ValueError(
                    f"duplicate energy event_id {event.event_id!r}; "
                    "an event cannot be entered under two categories or twice"
                )
            seen.add(event.event_id)
        object.__setattr__(self, "events", frozen_events)

    def totals(self) -> dict[str, float]:
        totals = {category: 0.0 for category in ENERGY_EVENT_CATEGORIES}
        for event in self.events:
            totals[event.category] += event.energy
        return totals

    def total_energy(self) -> float:
        return sum(event.energy for event in self.events)

    def to_energy_ledger(self, *, repeats: int = 1) -> EnergyLedger:
        totals = self.totals()
        return EnergyLedger(
            e_act=totals["act"],
            e_move=totals["mov"],
            e_conv=totals["conv"],
            e_write=totals["wr"],
            e_oh=totals["oh"],
            e_setup=totals["setup"],
            repeats=repeats,
        )


__all__ = [
    "FUSION_LEVELS",
    "ENERGY_TERMS",
    "ENERGY_EVENT_CATEGORIES",
    "EnergyLedger",
    "SerialLatency",
    "ConversionBudget",
    "conversion_budget",
    "combine_energy_ledgers",
    "FusionVector",
    "EnergyEvent",
    "EventLedger",
]

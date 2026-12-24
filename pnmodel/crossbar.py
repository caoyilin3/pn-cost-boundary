"""PN-02: a deliberately small, falsifiable memristor-crossbar GEMV simulator.

What is real in this module:
  * quantisers, Ohm's-law multiplication, KCL column summation, clipping,
    differential conductance pairs, random device/read perturbations;
  * a closed event ledger and a separately modelled explicit-movement baseline.

What is NOT claimed:
  * no energy coefficient in this module is a measured chip value by default;
    callers must supply an EnergyAssumptions with a provenance label;
  * no circuit-level ADC/DAC, IR-drop, sneak-path or transistor model;
  * no mapping optimiser. A batch is processed as B sequential vector passes.

The first controlled target is GEMV, not a claim about complete accelerators.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite, log2
from typing import Literal

import numpy as np

from .accounting import ConversionBudget, EnergyEvent, EnergyLedger, EventLedger, conversion_budget

__all__ = [
    "quantize_signed",
    "quantize_dac",
    "EnergyAssumptions",
    "BaselineConfig",
    "WriteSchedule",
    "CrossbarConfig",
    "ConductancePair",
    "SparsityStats",
    "UtilizationStats",
    "GemvResult",
    "weights_to_conductance",
    "crossbar_gemv",
    "run_gemv",
]


def _check_nonneg(name: str, value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number")
    if not isfinite(float(value)) or value < 0:
        raise ValueError(f"{name} must be finite and non-negative, got {value!r}")


def _check_bits(name: str, value: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if not 2 <= value <= 32:
        raise ValueError(f"{name} must be in [2, 32], got {value!r}")


def quantize_signed(values, bits: int, vmax: float) -> np.ndarray:
    """Symmetric mid-tread quantiser with saturation in [-vmax, +vmax].

    Positive and negative levels are symmetric: codes run from
    -(2^(bits-1)-1) to +(2^(bits-1)-1).  This is a simple declared quantiser,
    not a claimed model of a particular ADC/DAC circuit.
    """
    _check_bits("bits", bits)
    if isinstance(vmax, bool) or not isinstance(vmax, (int, float)):
        raise TypeError("vmax must be a real number")
    if not isfinite(float(vmax)) or vmax <= 0:
        raise ValueError("vmax must be finite and positive")
    arr = np.asarray(values, dtype=float)
    if not np.all(np.isfinite(arr)):
        raise ValueError("values must be finite")
    max_code = (1 << (bits - 1)) - 1
    scaled = np.clip(arr / float(vmax), -1.0, 1.0) * max_code
    codes = np.sign(scaled) * np.floor(np.abs(scaled) + 0.5)
    codes = np.clip(codes, -max_code, max_code)
    return (codes / max_code) * float(vmax)


def quantize_dac(values, bits: int, vmax: float | None = None) -> np.ndarray:
    """Convenience wrapper for the shared signed quantiser.

    If vmax is omitted, the data range is derived from the sample. For hardware
    simulations use an explicit range; a data-dependent full scale would be a
    different (auto-ranging) architecture.
    """
    arr = np.asarray(values, dtype=float)
    if vmax is None:
        vmax = float(np.max(np.abs(arr))) if arr.size else 0.0
        if vmax == 0.0:
            return np.zeros_like(arr, dtype=float)
    return quantize_signed(arr, bits, vmax)


@dataclass(frozen=True, kw_only=True)
class EnergyAssumptions:
    """All energy coefficients are pJ unless a field says otherwise.

    provenance is mandatory. A bare number without a label such as
    "synthetic:scenario_S1" or "literature:Horowitz2014:45nm:approx" should
    never leak into a result table as if it were measured silicon.
    """

    provenance: str
    e_host_pj_per_bit: float = 0.0
    e_digital_mac_pj: float = 0.0
    e_digital_control_pj_per_pass: float = 0.0
    e_analog_cell_pj: float = 0.0
    e_analog_control_pj_per_pass: float = 0.0
    e_dac_pj_at_ref: float = 0.0
    e_adc_pj_at_ref: float = 0.0
    converter_ref_bits: int = 8
    converter_energy_exp2: bool = True
    e_dac_instance_pj: float = 0.0
    e_adc_instance_pj: float = 0.0
    e_weight_program_pj: float = 0.0
    e_weight_verify_pj: float = 0.0
    write_attempts: float = 1.0

    def __post_init__(self) -> None:
        if not isinstance(self.provenance, str) or self.provenance.strip().lower() in {
            "", "unspecified", "unknown", "todo", "none",
        }:
            raise ValueError("EnergyAssumptions.provenance must label the source/evidence")
        for name in (
            "e_host_pj_per_bit", "e_digital_mac_pj", "e_digital_control_pj_per_pass",
            "e_analog_cell_pj", "e_analog_control_pj_per_pass", "e_dac_pj_at_ref",
            "e_adc_pj_at_ref", "e_dac_instance_pj", "e_adc_instance_pj",
            "e_weight_program_pj", "e_weight_verify_pj",
        ):
            _check_nonneg(name, getattr(self, name))
        _check_bits("converter_ref_bits", self.converter_ref_bits)
        if not isinstance(self.converter_energy_exp2, bool):
            raise TypeError("converter_energy_exp2 must be a boolean")
        _check_nonneg("write_attempts", self.write_attempts)
        if self.write_attempts < 1.0:
            raise ValueError("write_attempts must be at least 1")

    def conversion_energy_pj(self, kind: Literal["dac", "adc"], bits: int) -> float:
        _check_bits("bits", bits)
        if kind == "dac":
            ref = self.e_dac_pj_at_ref
        elif kind == "adc":
            ref = self.e_adc_pj_at_ref
        else:
            raise ValueError("kind must be 'dac' or 'adc'")
        factor = 2.0 ** (bits - self.converter_ref_bits) if self.converter_energy_exp2 else 1.0
        return ref * factor

    def write_cost_per_weight_pj(self, include_verify_retry: bool) -> float:
        """Programming cost for one logical weight update.

        With verification disabled, verify energy and retry attempts are both
        omitted. Otherwise the declared verify energy and expected attempt
        count are included. This choice is made explicit at every call site.
        """
        if include_verify_retry:
            return (self.e_weight_program_pj + self.e_weight_verify_pj) * self.write_attempts
        return self.e_weight_program_pj


@dataclass(frozen=True, kw_only=True)
class BaselineConfig:
    """Explicit-movement digital baseline settings.

    The default baseline streams all logical weights from the host-visible
    memory on every GEMV call, reuses them across the batch, moves inputs and
    outputs, and skips zero MACs if enabled. It is one declared baseline, not a
    claim about every GPU or accelerator.
    """

    reads_weights_per_call: bool = True
    skip_zero_macs: bool = True
    sparse_weight_storage: bool = False

    def __post_init__(self) -> None:
        for name in ("reads_weights_per_call", "skip_zero_macs", "sparse_weight_storage"):
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"{name} must be a boolean")


@dataclass(frozen=True, kw_only=True)
class WriteSchedule:
    """Amortisation and update policy. R is the workload repeat count.

    static_inference: weights programmed once (if initial_program) and amortised
        over R evaluations; no online weight update.
    online_per_sample: each evaluation's batch has B samples, each triggering
        updates_per_sample update events; every event writes weights_per_update.
    online_per_batch: each evaluation corresponds to one batch and triggers
        updates_per_batch update events.

    include_verify_retry is explicit and is passed to the per-weight write-cost
    formula. refresh_fraction_per_eval is a fraction (0..1) of all weights
    refreshed per evaluation; it is charged in E_wr.
    """

    mode: Literal["static_inference", "online_per_sample", "online_per_batch"] = "static_inference"
    R: int = 1
    weights_per_update: int = 0
    updates_per_sample: int = 1
    updates_per_batch: int = 1
    initial_program: bool = True
    include_verify_retry: bool = True
    refresh_fraction_per_eval: float = 0.0

    def __post_init__(self) -> None:
        if self.mode not in {"static_inference", "online_per_sample", "online_per_batch"}:
            raise ValueError(f"unknown write mode: {self.mode!r}")
        if isinstance(self.R, bool) or not isinstance(self.R, int):
            raise TypeError("R must be an integer")
        if self.R < 1:
            raise ValueError("R must be at least 1")
        if isinstance(self.weights_per_update, bool) or not isinstance(self.weights_per_update, int):
            raise TypeError("weights_per_update must be an integer")
        if self.weights_per_update < 0:
            raise ValueError("weights_per_update must be non-negative")
        if self.mode != "static_inference" and self.weights_per_update <= 0:
            raise ValueError("online write modes need weights_per_update > 0")
        for name in ("updates_per_sample", "updates_per_batch"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        for name in ("initial_program", "include_verify_retry"):
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"{name} must be a boolean")
        _check_nonneg("refresh_fraction_per_eval", self.refresh_fraction_per_eval)
        if self.refresh_fraction_per_eval > 1.0:
            raise ValueError("refresh_fraction_per_eval must be in [0, 1]")


@dataclass(frozen=True, kw_only=True)
class CrossbarConfig:
    """Configuration for one physical crossbar and its converters.

    rows, cols are *physical* array dimensions. A logical W with K<=rows and
    N<=cols is zero-padded into the unused physical positions.

    Batch mapping in v0.1: B input vectors are B sequential passes through the
    same array (one vector per pass). weight reuse across B happens in the
    weight-stationary cells; baseline weights are loaded once per batch. More
    aggressive batch replication is intentionally not simulated here.

    DAC sharing is per_row (one converter per driven row) or time_shared (one
    converter reused across driven rows). ADC sharing is per_column or
    time_shared. Sharing changes instance overhead and the latency proxy, not
    the count of conversion events.
    """

    rows: int
    cols: int
    energy: EnergyAssumptions
    input_bits: int = 8
    weight_bits: int = 8
    output_bits: int = 8
    dac_bits: int = 8
    adc_bits: int = 8
    input_range: float = 1.0
    weight_range: float = 1.0
    output_range: float = 1.0
    adc_range: float = 1.0
    g_min: float = 0.05
    g_max: float = 1.0
    d2d_rel_sigma: float = 0.0
    c2c_rel_sigma: float = 0.0
    read_noise_rel_std: float = 0.0
    drift_per_read: float = 0.0
    iv_nonlinearity: float = 0.0
    current_saturation: float | None = None
    skip_zero_input_rows: bool = False
    column_gating: bool = False
    dac_sharing: Literal["per_row", "time_shared"] = "per_row"
    adc_sharing: Literal["per_column", "time_shared"] = "per_column"
    baseline: BaselineConfig = field(default_factory=BaselineConfig)
    write_schedule: WriteSchedule = field(default_factory=WriteSchedule)

    def __post_init__(self) -> None:
        for name in ("rows", "cols"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        for name in ("input_bits", "weight_bits", "output_bits", "dac_bits", "adc_bits"):
            _check_bits(name, getattr(self, name))
        for name in ("input_range", "weight_range", "output_range", "adc_range"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{name} must be a real number")
            if not isfinite(float(value)) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        _check_nonneg("g_min", self.g_min)
        _check_nonneg("g_max", self.g_max)
        if self.g_max <= self.g_min:
            raise ValueError("g_max must be greater than g_min")
        for name in ("d2d_rel_sigma", "c2c_rel_sigma", "read_noise_rel_std",
                     "drift_per_read", "iv_nonlinearity"):
            _check_nonneg(name, getattr(self, name))
        if self.drift_per_read >= 1.0:
            raise ValueError("drift_per_read must be in [0, 1)")
        if self.current_saturation is not None:
            if isinstance(self.current_saturation, bool) or not isinstance(self.current_saturation, (int, float)):
                raise TypeError("current_saturation must be a real number or None")
            if not isfinite(float(self.current_saturation)) or self.current_saturation <= 0:
                raise ValueError("current_saturation must be finite and positive")
        for name in ("skip_zero_input_rows", "column_gating"):
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"{name} must be a boolean")
        if self.dac_sharing not in {"per_row", "time_shared"}:
            raise ValueError("dac_sharing must be 'per_row' or 'time_shared'")
        if self.adc_sharing not in {"per_column", "time_shared"}:
            raise ValueError("adc_sharing must be 'per_column' or 'time_shared'")
        if not isinstance(self.energy, EnergyAssumptions):
            raise TypeError("energy must be an EnergyAssumptions instance")
        if not isinstance(self.baseline, BaselineConfig):
            raise TypeError("baseline must be a BaselineConfig instance")
        if not isinstance(self.write_schedule, WriteSchedule):
            raise TypeError("write_schedule must be a WriteSchedule instance")


@dataclass(frozen=True)
class ConductancePair:
    """Physical differential conductance arrays plus the logical quantised W.

    plus and minus have shape (physical rows, physical cols). The ideal
    differential current is proportional to plus - minus. w_quantized is the
    logical K x N weight matrix after symmetric signed quantisation.
    """

    plus: np.ndarray
    minus: np.ndarray
    g_unit: float
    w_quantized: np.ndarray

    def __post_init__(self) -> None:
        plus = np.asarray(self.plus, dtype=float)
        minus = np.asarray(self.minus, dtype=float)
        wq = np.asarray(self.w_quantized, dtype=float)
        if plus.shape != minus.shape or plus.ndim != 2:
            raise ValueError("plus and minus must be 2-D arrays of the same shape")
        if wq.ndim != 2 or wq.shape[0] > plus.shape[0] or wq.shape[1] > plus.shape[1]:
            raise ValueError("w_quantized must fit inside the physical conductance arrays")
        if not (np.all(np.isfinite(plus)) and np.all(np.isfinite(minus)) and np.all(np.isfinite(wq))):
            raise ValueError("conductances and weights must be finite")
        if not isfinite(float(self.g_unit)) or self.g_unit <= 0:
            raise ValueError("g_unit must be finite and positive")
        object.__setattr__(self, "plus", plus.copy())
        object.__setattr__(self, "minus", minus.copy())
        object.__setattr__(self, "w_quantized", wq.copy())


@dataclass(frozen=True)
class SparsityStats:
    """Zero-structure counts on the digital-quantised operands."""

    batch: int
    logical_rows: int
    logical_cols: int
    n_nominal: int
    n_use: int
    n_input_zero: int
    n_weight_zero: int
    n_both_zero: int
    weight_active_columns: int
    weight_active_rows: int

    @property
    def n_zero_either(self) -> int:
        return self.n_nominal - self.n_use

    @property
    def useful_fraction(self) -> float:
        return self.n_use / self.n_nominal if self.n_nominal else 0.0

    @property
    def weight_column_activity(self) -> float:
        return self.weight_active_columns / self.logical_cols if self.logical_cols else 0.0

    @property
    def weight_row_activity(self) -> float:
        return self.weight_active_rows / self.logical_rows if self.logical_rows else 0.0


@dataclass(frozen=True)
class UtilizationStats:
    """Analog array/converter activity for the current batch.

    n_exec counts activated (driven row) x (converted column) cell slots,
    including zero weights and zero inputs if the hardware drives/converts
    them. Converter event counts are samples, not energy.
    """

    physical_rows: int
    physical_cols: int
    logical_rows: int
    logical_cols: int
    logical_fill_fraction: float
    batch_passes: int
    active_weight_columns: int
    converted_columns_per_pass: int
    column_gating: bool
    skip_zero_input_rows: bool
    total_driven_rows: int
    mean_driven_row_fraction: float
    n_exec: int
    analog_n_use: int
    useful_fraction_of_exec: float
    dac_conversion_events: int
    adc_conversion_events: int
    dac_active_instance_visits: int
    adc_active_instance_visits: int
    conversion_latency_proxy_cycles: int


@dataclass(frozen=True)
class GemvResult:
    """Outputs and complete accounting for one GEMV call (analog + baseline).

    Energy values are per evaluation with setup amortised over R. All energies
    are in pJ under the assumptions stored in config.energy.
    """

    y_reference: np.ndarray
    y_analog: np.ndarray
    y_digital: np.ndarray
    sparsity: SparsityStats
    analog_utilization: UtilizationStats
    analog_energy: EnergyLedger
    digital_energy: EnergyLedger
    analog_events: EventLedger
    digital_events: EventLedger
    conversion_budget: ConversionBudget
    analog_movement_bits: dict[str, float]
    digital_movement_bits: dict[str, float]
    digital_n_exec: int
    provenance: str
    config: CrossbarConfig
    seed: int

    @staticmethod
    def _rel_l2(y: np.ndarray, ref: np.ndarray) -> float:
        err = float(np.linalg.norm(y - ref))
        den = float(np.linalg.norm(ref))
        if den == 0.0:
            return 0.0 if err == 0.0 else float("inf")
        return err / den

    @property
    def n_nominal(self) -> int:
        return self.sparsity.n_nominal

    @property
    def n_use(self) -> int:
        return self.sparsity.n_use

    @property
    def analog_n_exec(self) -> int:
        return self.analog_utilization.n_exec

    @property
    def analog_relative_l2_error(self) -> float:
        return self._rel_l2(self.y_analog, self.y_reference)

    @property
    def digital_relative_l2_error(self) -> float:
        return self._rel_l2(self.y_digital, self.y_reference)

    @property
    def analog_max_abs_error(self) -> float:
        return float(np.max(np.abs(self.y_analog - self.y_reference)))

    @property
    def digital_max_abs_error(self) -> float:
        return float(np.max(np.abs(self.y_digital - self.y_reference)))


def _validate_window_and_inputs(W, x, config: CrossbarConfig) -> tuple[np.ndarray, np.ndarray]:
    W_arr = np.asarray(W, dtype=float)
    x_arr = np.asarray(x, dtype=float)
    if W_arr.ndim != 2:
        raise ValueError("W must be a 2-D array of shape (logical_rows, logical_cols)")
    if x_arr.ndim == 1:
        x_arr = x_arr.reshape(1, -1)
    if x_arr.ndim != 2:
        raise ValueError("x must have shape (batch, logical_rows) or (logical_rows,)")
    if W_arr.shape[0] != x_arr.shape[1]:
        raise ValueError("W.shape[0] must equal x's last dimension")
    if W_arr.shape[0] > config.rows or W_arr.shape[1] > config.cols:
        raise ValueError("logical W does not fit in the physical array")
    if not (np.all(np.isfinite(W_arr)) and np.all(np.isfinite(x_arr))):
        raise ValueError("W and x must be finite")
    return W_arr, x_arr


def weights_to_conductance(W, config: CrossbarConfig) -> ConductancePair:
    """Quantise logical weights and map them to a nominal differential pair.

    Zero weight maps to G+ = G- = g_min, not to a physically zero conductance.
    The mapping is sign-magnitude: the active branch carries the magnitude;
    both branches sit at g_min for zero. D2D/C2C noise is applied separately.
    """
    W_arr, _ = _validate_window_and_inputs(W, np.zeros((1, np.asarray(W).shape[0])), config)
    Wq = quantize_signed(W_arr, config.weight_bits, config.weight_range)
    g_unit = (config.g_max - config.g_min) / config.weight_range
    plus = np.full((config.rows, config.cols), config.g_min, dtype=float)
    minus = np.full((config.rows, config.cols), config.g_min, dtype=float)
    K, N = Wq.shape
    plus[:K, :N] = config.g_min + np.maximum(Wq, 0.0) * g_unit
    minus[:K, :N] = config.g_min + np.maximum(-Wq, 0.0) * g_unit
    return ConductancePair(plus=plus, minus=minus, g_unit=g_unit, w_quantized=Wq)


def _apply_d2d(G: ConductancePair, config: CrossbarConfig, rng: np.random.Generator) -> ConductancePair:
    if config.d2d_rel_sigma == 0.0:
        return G
    plus = G.plus * (1.0 + rng.normal(0.0, config.d2d_rel_sigma, size=G.plus.shape))
    minus = G.minus * (1.0 + rng.normal(0.0, config.d2d_rel_sigma, size=G.minus.shape))
    plus = np.clip(plus, 0.0, config.g_max)
    minus = np.clip(minus, 0.0, config.g_max)
    return ConductancePair(plus=plus, minus=minus, g_unit=G.g_unit, w_quantized=G.w_quantized)


def _active_weight_columns(Wq: np.ndarray, config: CrossbarConfig) -> np.ndarray:
    return np.any(Wq != 0.0, axis=0)


def _utilization_stats(Wq: np.ndarray, x_dac: np.ndarray, cfg: CrossbarConfig) -> UtilizationStats:
    B, K = x_dac.shape
    N = Wq.shape[1]
    active_col_mask = _active_weight_columns(Wq, cfg)
    active_logical_cols = int(np.count_nonzero(active_col_mask))
    converted_cols = active_logical_cols if cfg.column_gating else cfg.cols
    driven_rows_per_pass: list[int] = []
    for b in range(B):
        if cfg.skip_zero_input_rows:
            driven_rows_per_pass.append(int(np.count_nonzero(x_dac[b] != 0.0)))
        else:
            driven_rows_per_pass.append(cfg.rows)
    total_driven = sum(driven_rows_per_pass)
    n_exec = total_driven * converted_cols
    dac_events = total_driven
    adc_events = B * converted_cols
    if cfg.dac_sharing == "per_row":
        dac_instance_visits = total_driven
        dac_cycles = sum(1 for r in driven_rows_per_pass if r > 0)
    else:
        dac_instance_visits = sum(1 for r in driven_rows_per_pass if r > 0)
        dac_cycles = total_driven
    if cfg.adc_sharing == "per_column":
        adc_instance_visits = B * converted_cols
        adc_cycles = B if converted_cols > 0 else 0
    else:
        adc_instance_visits = B if converted_cols > 0 else 0
        adc_cycles = adc_events
    analog_n_use = int(np.count_nonzero((x_dac != 0.0)[:, :, None] & (Wq != 0.0)[None, :, :]))
    return UtilizationStats(
        physical_rows=cfg.rows,
        physical_cols=cfg.cols,
        logical_rows=K,
        logical_cols=N,
        logical_fill_fraction=(K * N) / (cfg.rows * cfg.cols),
        batch_passes=B,
        active_weight_columns=active_logical_cols,
        converted_columns_per_pass=converted_cols,
        column_gating=cfg.column_gating,
        skip_zero_input_rows=cfg.skip_zero_input_rows,
        total_driven_rows=total_driven,
        mean_driven_row_fraction=total_driven / (B * cfg.rows) if B else 0.0,
        n_exec=n_exec,
        analog_n_use=analog_n_use,
        useful_fraction_of_exec=(analog_n_use / n_exec if n_exec else 0.0),
        dac_conversion_events=dac_events,
        adc_conversion_events=adc_events,
        dac_active_instance_visits=dac_instance_visits,
        adc_active_instance_visits=adc_instance_visits,
        conversion_latency_proxy_cycles=dac_cycles + adc_cycles,
    )


def crossbar_gemv(
    x,
    G: ConductancePair,
    cfg: CrossbarConfig,
    *,
    rng: np.random.Generator | None = None,
    read_index: int = 0,
) -> np.ndarray:
    """Run a GEMV through the array; returns shape (batch, logical_cols).

    The pass sequence is: digital input quantiser -> DAC quantiser -> row drive
    -> optional analog I-V nonlinearity -> Ohm/KCL summation -> optional read
    noise -> optional current saturation -> ADC -> output quantiser. If
    column_gating is enabled, logical all-zero-weight columns are skipped and
    their digital outputs are set to zero. Random perturbations are reproducible
    by passing a Generator seeded by the caller.
    """
    if not isinstance(G, ConductancePair):
        raise TypeError("G must be a ConductancePair")
    if not isinstance(cfg, CrossbarConfig):
        raise TypeError("cfg must be a CrossbarConfig")
    G = ConductancePair(G.plus, G.minus, G.g_unit, G.w_quantized)
    K, N = G.w_quantized.shape
    if G.plus.shape != (cfg.rows, cfg.cols) or G.minus.shape != (cfg.rows, cfg.cols):
        raise ValueError("conductance arrays do not match cfg.rows/cfg.cols")
    if isinstance(read_index, bool) or not isinstance(read_index, int) or read_index < 0:
        raise ValueError("read_index must be a non-negative integer")
    x_arr = np.asarray(x, dtype=float)
    if x_arr.ndim == 1:
        x_arr = x_arr.reshape(1, -1)
    if x_arr.ndim != 2 or x_arr.shape[1] != K:
        raise ValueError("x must have shape (batch, logical_rows) or (logical_rows,)")
    if not np.all(np.isfinite(x_arr)):
        raise ValueError("x must be finite")
    if rng is None:
        rng = np.random.default_rng()

    B = x_arr.shape[0]
    x_digital = quantize_signed(x_arr, cfg.input_bits, cfg.input_range)
    x_dac = quantize_signed(x_digital, cfg.dac_bits, cfg.input_range)
    y_out = np.zeros((B, N), dtype=float)
    active_col_mask = _active_weight_columns(G.w_quantized, cfg)
    read_full_scale = G.g_unit * cfg.input_range * cfg.rows * cfg.weight_range

    for b in range(B):
        v_full = np.zeros(cfg.rows, dtype=float)
        v_full[:K] = x_dac[b]
        # Optional C2C/read perturbation. Applied independently per pass.
        gp = np.array(G.plus, copy=True)
        gm = np.array(G.minus, copy=True)
        if cfg.drift_per_read > 0.0:
            decay = max(0.0, 1.0 - cfg.drift_per_read * (read_index + b))
            gp *= decay
            gm *= decay
        if cfg.c2c_rel_sigma > 0.0:
            gp *= 1.0 + rng.normal(0.0, cfg.c2c_rel_sigma, size=gp.shape)
            gm *= 1.0 + rng.normal(0.0, cfg.c2c_rel_sigma, size=gm.shape)
        gp = np.clip(gp, 0.0, None)
        gm = np.clip(gm, 0.0, None)
        if cfg.iv_nonlinearity > 0.0:
            v_eff = v_full * (1.0 + cfg.iv_nonlinearity * (v_full / cfg.input_range) ** 2)
        else:
            v_eff = v_full
        current = v_eff @ gp - v_eff @ gm
        if cfg.read_noise_rel_std > 0.0:
            current = current + rng.normal(
                0.0, cfg.read_noise_rel_std * read_full_scale, size=current.shape
            )
        y_pre = current / G.g_unit
        if cfg.current_saturation is not None:
            y_pre = np.clip(y_pre, -cfg.current_saturation, cfg.current_saturation)
        y_adc = quantize_signed(y_pre, cfg.adc_bits, cfg.adc_range)
        y_digit = quantize_signed(y_adc, cfg.output_bits, cfg.output_range)
        y_digit = y_digit[:N]
        if cfg.column_gating:
            y_digit = np.where(active_col_mask, y_digit, 0.0)
        y_out[b, :] = y_digit
    return y_out


def _sparsity_stats(x_digital: np.ndarray, Wq: np.ndarray, B: int) -> SparsityStats:
    K, N = Wq.shape
    x_nonzero = x_digital != 0.0
    w_nonzero = Wq != 0.0
    n_nom = B * K * N
    n_input_zero = (B * K - int(np.count_nonzero(x_nonzero))) * N
    n_weight_zero = B * (K * N - int(np.count_nonzero(w_nonzero)))
    both_zero = (~x_nonzero)[:, :, None] & (~w_nonzero)[None, :, :]
    n_both_zero = int(np.count_nonzero(both_zero))
    n_use = int(np.count_nonzero(x_nonzero[:, :, None] & w_nonzero[None, :, :]))
    return SparsityStats(
        batch=B,
        logical_rows=K,
        logical_cols=N,
        n_nominal=n_nom,
        n_use=n_use,
        n_input_zero=n_input_zero,
        n_weight_zero=n_weight_zero,
        n_both_zero=n_both_zero,
        weight_active_columns=int(np.count_nonzero(np.any(w_nonzero, axis=0))),
        weight_active_rows=int(np.count_nonzero(np.any(w_nonzero, axis=1))),
    )


def _append_event(events: list[EnergyEvent], event_id: str, category: str, domain: str,
                  boundary: str, event_type: str, energy_pj: float) -> None:
    if energy_pj > 0.0:
        events.append(EnergyEvent(event_id, category, domain, boundary, event_type, energy_pj))


def _movement_bits_analog(W_shape: tuple[int, int], B: int, cfg: CrossbarConfig) -> dict[str, float]:
    K, N = W_shape
    sched = cfg.write_schedule
    bits = {
        "host_input_per_eval": float(B * K * cfg.input_bits),
        "host_output_per_eval": float(B * N * cfg.output_bits),
        "host_weight_download_amortized": (
            float(K * N * cfg.weight_bits) / sched.R if sched.initial_program else 0.0
        ),
    }
    return bits


def _weight_read_bits(Wq: np.ndarray, cfg: CrossbarConfig) -> float:
    K, N = Wq.shape
    if not cfg.baseline.sparse_weight_storage:
        return float(K * N * cfg.weight_bits)
    nnz = int(np.count_nonzero(Wq))
    col_index_bits = max(1, int(log2(max(1, N - 1))) + 1) if N > 1 else 0
    row_ptr_bits = max(1, int(log2(nnz + 1)) + 1)
    return float(nnz * (cfg.weight_bits + col_index_bits) + (K + 1) * row_ptr_bits)


def _movement_bits_digital(W_shape: tuple[int, int], B: int, Wq: np.ndarray,
                           cfg: CrossbarConfig) -> dict[str, float]:
    K, N = W_shape
    weight_bits = _weight_read_bits(Wq, cfg) if cfg.baseline.reads_weights_per_call else 0.0
    return {
        "host_input_per_eval": float(B * K * cfg.input_bits),
        "host_output_per_eval": float(B * N * cfg.output_bits),
        "host_weight_read_per_eval": weight_bits,
    }


def _write_energy_per_eval(cfg: CrossbarConfig, B: int) -> tuple[float, float]:
    """Return (online update E_wr, refresh E_wr) per evaluation, in pJ."""
    sched = cfg.write_schedule
    per_weight = cfg.energy.write_cost_per_weight_pj(sched.include_verify_retry)
    if sched.mode == "static_inference":
        updates = 0
    elif sched.mode == "online_per_sample":
        updates = B * sched.updates_per_sample * sched.weights_per_update
    else:
        updates = sched.updates_per_batch * sched.weights_per_update
    return float(updates * per_weight), float(
        sched.refresh_fraction_per_eval * cfg.rows * cfg.cols * per_weight
    )


def _check_schedule_for_weights(cfg: CrossbarConfig, K: int, N: int) -> None:
    sched = cfg.write_schedule
    if sched.weights_per_update > K * N:
        raise ValueError("weights_per_update exceeds the logical weight count")
    if sched.refresh_fraction_per_eval > 0.0 and cfg.rows * cfg.cols == 0:
        raise ValueError("refresh fraction requires a non-empty array")


def _build_analog_events(cfg: CrossbarConfig, B: int, K: int, N: int,
                         util: UtilizationStats, Wq: np.ndarray) -> tuple[EventLedger, dict[str, float]]:
    en = cfg.energy
    sched = cfg.write_schedule
    R = sched.R
    events: list[EnergyEvent] = []
    n_weights = K * N
    per_weight = en.write_cost_per_weight_pj(sched.include_verify_retry)
    mov = _movement_bits_analog((K, N), B, cfg)

    _append_event(events, "A.act.cells", "act", "analog_array", "array_slice",
                  "activated_cell_slots", util.n_exec * en.e_analog_cell_pj)
    _append_event(events, "A.oh.control", "oh", "peripheral_control", "array_slice",
                  "pass_control", B * en.e_analog_control_pj_per_pass)
    _append_event(events, "A.mov.host_input", "mov", "host_interface", "host_device",
                  "host_input_read", mov["host_input_per_eval"] * en.e_host_pj_per_bit)
    _append_event(events, "A.mov.host_output", "mov", "host_interface", "host_device",
                  "host_output_write", mov["host_output_per_eval"] * en.e_host_pj_per_bit)
    _append_event(events, "A.mov.weight_download_amortized", "mov", "host_interface", "host_device",
                  "weight_download_amortized", mov["host_weight_download_amortized"] * en.e_host_pj_per_bit)

    dac_dyn = util.dac_conversion_events * en.conversion_energy_pj("dac", cfg.dac_bits)
    adc_dyn = util.adc_conversion_events * en.conversion_energy_pj("adc", cfg.adc_bits)
    _append_event(events, "A.conv.dac_dynamic", "conv", "dac_bank", "digital_to_analog",
                  "dac_conversions", dac_dyn)
    _append_event(events, "A.conv.adc_dynamic", "conv", "adc_bank", "analog_to_digital",
                  "adc_conversions", adc_dyn)
    _append_event(events, "A.conv.dac_instances", "conv", "dac_bank", "digital_to_analog",
                  "active_instance_visits", util.dac_active_instance_visits * en.e_dac_instance_pj)
    _append_event(events, "A.conv.adc_instances", "conv", "adc_bank", "analog_to_digital",
                  "active_instance_visits", util.adc_active_instance_visits * en.e_adc_instance_pj)

    updates, refresh = _write_energy_per_eval(cfg, B)
    _append_event(events, "A.wr.online_updates", "wr", "weight_cells", "weight_write",
                  "online_weight_updates", updates)
    _append_event(events, "A.wr.refresh", "wr", "weight_cells", "state_maintenance",
                  "refresh_writes", refresh)
    if sched.initial_program:
        _append_event(events, "A.setup.weight_program", "setup", "weight_programming",
                      "weight_cells", "initial_weight_program", n_weights * per_weight)
    return EventLedger(events), mov


def _build_digital_events(cfg: CrossbarConfig, B: int, K: int, N: int,
                          n_use: int, n_nominal: int, Wq: np.ndarray) -> tuple[EventLedger, dict[str, float]]:
    en = cfg.energy
    sched = cfg.write_schedule
    events: list[EnergyEvent] = []
    mov = _movement_bits_digital((K, N), B, Wq, cfg)
    n_digital = n_use if cfg.baseline.skip_zero_macs else n_nominal

    _append_event(events, "B.act.digital_macs", "act", "digital_alu", "unified_memory_boundary",
                  "digital_macs", n_digital * en.e_digital_mac_pj)
    _append_event(events, "B.oh.dispatch", "oh", "host_runtime", "unified_memory_boundary",
                  "launch_control", B * en.e_digital_control_pj_per_pass)
    for event_id, key, event_type in (
        ("B.mov.host_input", "host_input_per_eval", "host_input_read"),
        ("B.mov.host_output", "host_output_per_eval", "host_output_write"),
        ("B.mov.host_weights", "host_weight_read_per_eval", "host_weight_read"),
    ):
        _append_event(events, event_id, "mov", "host_interface", "host_device",
                      event_type, mov[key] * en.e_host_pj_per_bit)
    updates, refresh = _write_energy_per_eval(cfg, B)
    _append_event(events, "B.wr.online_updates", "wr", "memory_arrays", "weight_write",
                  "online_weight_updates", updates)
    _append_event(events, "B.wr.refresh", "wr", "memory_arrays", "state_maintenance",
                  "refresh_writes", refresh)
    return EventLedger(events), mov


def run_gemv(W, x, cfg: CrossbarConfig, *, seed: int = 0) -> GemvResult:
    """Run one GEMV instance (analog candidate + explicit-movement baseline).

    Batch x is processed as B sequential analog passes. Seeds are explicit for
    reproducibility. Reference y is the float64 x @ W; both candidate and
    baseline outputs are reported separately against it.
    """
    if not isinstance(cfg, CrossbarConfig):
        raise TypeError("cfg must be a CrossbarConfig")
    W_arr, x_arr = _validate_window_and_inputs(W, x, cfg)
    K, N = W_arr.shape
    B = x_arr.shape[0]
    _check_schedule_for_weights(cfg, K, N)
    R = cfg.write_schedule.R
    rng = np.random.default_rng(seed)

    x_digital = quantize_signed(x_arr, cfg.input_bits, cfg.input_range)
    Wq = quantize_signed(W_arr, cfg.weight_bits, cfg.weight_range)
    x_dac = quantize_signed(x_digital, cfg.dac_bits, cfg.input_range)
    stats = _sparsity_stats(x_digital, Wq, B)
    util = _utilization_stats(Wq, x_dac, cfg)

    G_nominal = weights_to_conductance(Wq, cfg)
    G_programmed = _apply_d2d(G_nominal, cfg, rng)
    y_analog = crossbar_gemv(x_arr, G_programmed, cfg, rng=rng, read_index=0)
    y_reference = x_arr @ W_arr
    y_digital = quantize_signed(x_digital @ Wq, cfg.output_bits, cfg.output_range)

    analog_events, analog_mov = _build_analog_events(cfg, B, K, N, util, Wq)
    digital_events, digital_mov = _build_digital_events(cfg, B, K, N, stats.n_use,
                                                        stats.n_nominal, Wq)
    analog_ledger = analog_events.to_energy_ledger(repeats=R)
    digital_ledger = digital_events.to_energy_ledger(repeats=R)
    budget = conversion_budget(digital_ledger, analog_ledger)

    return GemvResult(
        y_reference=y_reference,
        y_analog=y_analog,
        y_digital=y_digital,
        sparsity=stats,
        analog_utilization=util,
        analog_energy=analog_ledger,
        digital_energy=digital_ledger,
        analog_events=analog_events,
        digital_events=digital_events,
        conversion_budget=budget,
        analog_movement_bits=analog_mov,
        digital_movement_bits=digital_mov,
        digital_n_exec=stats.n_use if cfg.baseline.skip_zero_macs else stats.n_nominal,
        provenance=cfg.energy.provenance,
        config=cfg,
        seed=seed,
    )

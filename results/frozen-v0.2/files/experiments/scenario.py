"""The single, explicitly synthetic energy scenario used by the first controls.

These numbers are illustrative. They are NOT measurements and MUST NOT be
cited as evidence about any actual chip, device, or process. Their purpose is
to exercise the simulator and find qualitative boundaries in its own model.
"""

from __future__ import annotations

from math import sqrt

from pnmodel.crossbar import (
    BaselineConfig,
    CrossbarConfig,
    EnergyAssumptions,
    WriteSchedule,
)

PROVENANCE = "synthetic:PN-S1-illustrative-v0.1"
ACCURACY_THRESHOLD_REL_L2 = 0.01
DEFAULT_R = 1000


S1_ENERGY = EnergyAssumptions(
    provenance=PROVENANCE,
    e_host_pj_per_bit=2.0,
    e_digital_mac_pj=0.2,
    e_digital_control_pj_per_pass=50.0,
    e_analog_cell_pj=0.01,
    e_analog_control_pj_per_pass=50.0,
    e_dac_pj_at_ref=20.0,
    e_adc_pj_at_ref=400.0,
    converter_ref_bits=8,
    converter_energy_exp2=True,
    e_dac_instance_pj=2.0,
    e_adc_instance_pj=5.0,
    e_weight_program_pj=1.0,
    e_weight_verify_pj=0.2,
    write_attempts=1.2,
)


def make_config(
    rows: int,
    cols: int,
    *,
    dac_bits: int = 8,
    adc_bits: int | None = None,
    digital_bits: int = 12,
    output_bits: int = 16,
    R: int = DEFAULT_R,
    **overrides,
) -> CrossbarConfig:
    """Build a controlled-GEMV configuration with the S1 synthetic scenario."""
    if adc_bits is None:
        adc_bits = dac_bits
    adc_range = max(64.0, 8.0 * sqrt(max(rows, 1) / 3.0))
    values = dict(
        rows=rows,
        cols=cols,
        energy=S1_ENERGY,
        input_bits=digital_bits,
        weight_bits=digital_bits,
        output_bits=output_bits,
        dac_bits=dac_bits,
        adc_bits=adc_bits,
        input_range=1.0,
        weight_range=1.0,
        adc_range=adc_range,
        output_range=adc_range,
        skip_zero_input_rows=False,
        column_gating=False,
        write_schedule=WriteSchedule(
            mode="static_inference", R=R, initial_program=True,
            include_verify_retry=True,
        ),
        baseline=BaselineConfig(
            reads_weights_per_call=True, skip_zero_macs=True,
            sparse_weight_storage=False,
        ),
    )
    values.update(overrides)
    return CrossbarConfig(**values)

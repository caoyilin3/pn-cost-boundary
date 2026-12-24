"""Post-freeze policy helpers (v0.3). Do not import this from frozen v0.2 code.

Two small, auditable models live here:

* split conversion energy into DAC and ADC parts for an existing v0.2 ledger;
* construct the ledger for repeated *readout* of one held DAC input.

Repeat-read accounting assumption (explicit, not measured):
  each extra read revisits array cells and the ADC bank and repeats per-pass
  control energy. The DAC input is held, so DAC conversion energy is paid once.
  Host I/O, setup and write/refresh energy are also paid once.
"""

from __future__ import annotations

from .accounting import EnergyLedger
from .crossbar import CrossbarConfig, UtilizationStats


def conversion_energy_breakdown(cfg: CrossbarConfig, util: UtilizationStats) -> dict[str, float]:
    """Return the DAC/ADC dynamic + instance components included in E_conv."""
    en = cfg.energy
    dac = (
        util.dac_conversion_events * en.conversion_energy_pj("dac", cfg.dac_bits)
        + util.dac_active_instance_visits * en.e_dac_instance_pj
    )
    adc = (
        util.adc_conversion_events * en.conversion_energy_pj("adc", cfg.adc_bits)
        + util.adc_active_instance_visits * en.e_adc_instance_pj
    )
    return {"dac": float(dac), "adc": float(adc)}


def repeat_read_ledger(
    base: EnergyLedger,
    cfg: CrossbarConfig,
    util: UtilizationStats,
    repeats: int,
) -> EnergyLedger:
    """Ledger for averaging ``repeats`` independent readouts of held inputs.

    Only the extra readout/ADC/control energy is charged. The extra energy per
    repeat is ``e_adc + e_act + e_oh``; DAC, host I/O, setup and E_wr are not
    repeated. This is a declared accounting model; its physics is a separate
    assumption from the core PN-02 model.
    """
    if isinstance(repeats, bool) or not isinstance(repeats, int) or repeats < 1:
        raise ValueError("repeats must be a positive integer")
    parts = conversion_energy_breakdown(cfg, util)
    if abs((parts["dac"] + parts["adc"]) - base.e_conv) > 1e-6 * max(1.0, base.e_conv):
        raise ValueError("base ledger E_conv does not match cfg/util conversion split")
    if repeats == 1:
        return base
    return EnergyLedger(
        e_act=base.e_act * repeats,
        e_move=base.e_move,
        # The base already includes one ADC conversion. Only add the extra
        # r-1 readouts; subtracting DAC and adding ADC*r would double-count
        # one ADC and also over-charge relative to the declared model.
        e_conv=base.e_conv + parts["adc"] * (repeats - 1),
        e_write=base.e_write,
        e_oh=base.e_oh * repeats,
        e_setup=base.e_setup,
        repeats=base.repeats,
    )


__all__ = ["conversion_energy_breakdown", "repeat_read_ledger"]

"""Run a deliberately synthetic demonstration of the PN-01 accounting kernel.

    python -m pnmodel.demo

Nothing here is a measurement or a forecast. The numbers are chosen to make
the identities visible, not to describe any chip, device, or workload.
"""

from __future__ import annotations

from dataclasses import replace

from .accounting import EnergyLedger, FusionVector, SerialLatency, conversion_budget


def _print_shares(label: str, ledger: EnergyLedger) -> None:
    shares = ledger.fractions()
    print(f"  {label}: total={ledger.e_total:.1f}  "
          f"move={shares['move']:.1%}  conv={shares['conv']:.1%}  "
          f"write={shares['write']:.1%}")
    print("    " + "  ".join(f"{name}={value:.1%}" for name, value in shares.items()))


def main() -> None:
    print("=" * 82)
    print("PN-01 ACCOUNTING KERNEL | SYNTHETIC DEMO, NOT A MEASUREMENT OR FORECAST")
    print("=" * 82)

    # Illustrative baseline: movement-heavy, no conversion cost, small setup.
    baseline = EnergyLedger(
        e_act=8.0, e_move=80.0, e_conv=0.0, e_write=0.0,
        e_oh=7.0, e_setup=5.0, repeats=1,
    )
    # Illustrative candidate before its variable conversion cost.
    candidate_fixed = EnergyLedger(
        e_act=20.0, e_move=3.0, e_conv=0.0, e_write=4.0,
        e_oh=5.0, e_setup=6.0, repeats=2,
    )

    print("\n[1] Closed ledger, same synthetic workload")
    _print_shares("baseline ", baseline)
    _print_shares("candidate", candidate_fixed)
    print(f"  baseline movement share f_move = {baseline.f_move:.1%}")
    print(f"  max gain if ONLY movement -> 0: {baseline.max_move_only_gain:.3f}x "
          "(single-axis bound, not a CIM claim)")

    print("\n[2] Conversion budget = E_baseline - E_candidate_without_conversion")
    base_budget = conversion_budget(baseline, candidate_fixed)
    print(f"  headroom B_C = {base_budget.headroom:.1f}; "
          "candidate non-conversion terms = "
          f"{base_budget.candidate_without_conversion_total:.1f}")
    for e_conv in (40.0, 60.0, 65.0, 70.0):
        candidate = replace(candidate_fixed, e_conv=e_conv)
        budget = conversion_budget(baseline, candidate)
        ratio = "n/a" if budget.ratio is None else f"{budget.ratio:.3f}"
        status = "PASS (strict)" if budget.passes else "FAIL"
        print(f"  E_conv={e_conv:5.1f} -> E_total={budget.candidate_total:6.1f}, "
              f"chi={ratio:>5}, saving={budget.net_saving:+6.1f}  {status}")

    print("\n[3] Serialised latency ledger (no pipelined overlap assumed)")
    latency = SerialLatency(t_act=8.0, t_move_exposed=30.0, t_conv=4.0,
                            t_write_exposed=2.0, t_oh=6.0)
    print(f"  T_seq={latency.t_total:.1f}; eta_move={latency.eta_move:.1%}; "
          f"movement-only gain at 2x = {latency.move_only_gain(2.0):.3f}x")

    print("\n[4] Fusion vector from executed MAC stages (not a product label)")
    vector = FusionVector.from_counts({"F0": 1, "F2": 2, "F3": 7})
    print("  counts F0=1, F1=0, F2=2, F3=7 -> "
          f"Phi = ({vector.f0:.2f}, {vector.f1:.2f}, {vector.f2:.2f}, {vector.f3:.2f})")
    print("  The same product can therefore be a hybrid; do not call it 'pure CIM'.")

    print("\n[5] What this does NOT do")
    print("  No Ohm's law, no KCL, no DAC/ADC, no device noise, no MNIST, no measured energy.")
    print("  Those belong to the next, separately tested simulator stage.")


if __name__ == "__main__":
    main()

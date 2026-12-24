from __future__ import annotations

import math
import unittest
from dataclasses import replace

from pnmodel.accounting import (
    ENERGY_TERMS,
    EnergyEvent,
    EnergyLedger,
    EventLedger,
    FusionVector,
    SerialLatency,
    combine_energy_ledgers,
    conversion_budget,
)


def ledger(**overrides) -> EnergyLedger:
    values = dict(e_act=10.0, e_move=20.0, e_conv=5.0, e_write=2.0,
                  e_oh=3.0, e_setup=8.0, repeats=2)
    values.update(overrides)
    return EnergyLedger(**values)


class EnergyLedgerTests(unittest.TestCase):
    def test_closed_identity_and_setup_amortisation(self) -> None:
        item = ledger()
        self.assertAlmostEqual(item.e_work, 40.0)
        self.assertAlmostEqual(item.e_setup_amortized, 4.0)
        self.assertAlmostEqual(item.e_total, 44.0)
        self.assertAlmostEqual(item.e_act + item.e_move + item.e_conv + item.e_write
                               + item.e_oh + item.e_setup_amortized, item.e_total)

    def test_shares_are_complete_and_sum_to_one(self) -> None:
        shares = ledger().fractions()
        self.assertEqual(set(shares), set(ENERGY_TERMS))
        self.assertAlmostEqual(sum(shares.values()), 1.0)
        self.assertAlmostEqual(shares["move"], 20.0 / 44.0)
        self.assertAlmostEqual(shares["setup_amortized"], 4.0 / 44.0)

    def test_move_only_upper_bound(self) -> None:
        item = EnergyLedger(e_act=10.0, e_move=80.0, e_conv=5.0,
                            e_write=3.0, e_oh=2.0, e_setup=0.0)
        self.assertAlmostEqual(item.f_move, 0.8)
        self.assertAlmostEqual(item.max_move_only_gain, 5.0)
        # halving movement: 10 + 40 + 5 + 3 + 2 = 60, so 100/60
        self.assertAlmostEqual(item.with_move_improved(2.0).e_total, 60.0)
        self.assertAlmostEqual(item.move_only_gain(2.0), 100.0 / 60.0)

    def test_other_terms_limit_the_gain(self) -> None:
        item = ledger()
        self.assertAlmostEqual(item.max_move_only_gain, 44.0 / 24.0)
        self.assertAlmostEqual(item.with_move_improved(10.0).e_conv, 5.0)
        self.assertAlmostEqual(item.with_move_improved(10.0).e_setup, 8.0)

    def test_all_move_is_unbounded_in_the_limit(self) -> None:
        item = EnergyLedger(e_act=0.0, e_move=10.0, e_conv=0.0, e_write=0.0)
        self.assertTrue(math.isinf(item.max_move_only_gain))

    def test_energy_per_useful_operation(self) -> None:
        item = ledger()
        self.assertAlmostEqual(item.energy_per_use(22.0), 2.0)
        with self.assertRaises(ValueError):
            item.energy_per_use(0.0)
        with self.assertRaises(ValueError):
            item.energy_per_use(float("nan"))

    def test_validation(self) -> None:
        with self.assertRaises(ValueError):
            ledger(e_move=-1.0)
        with self.assertRaises(ValueError):
            ledger(e_act=float("inf"))
        with self.assertRaises(ValueError):
            ledger(repeats=0)
        with self.assertRaises(TypeError):
            ledger(repeats=True)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            ledger().with_move_improved(0.0)
        with self.assertRaises(ValueError):
            EnergyLedger(0.0, 0.0, 0.0, 0.0).fractions()

    def test_ledger_is_immutable(self) -> None:
        item = ledger()
        with self.assertRaises(Exception):
            item.e_move = 0.0  # type: ignore[misc]


class ConversionBudgetTests(unittest.TestCase):
    def test_break_even_and_ratio(self) -> None:
        baseline = ledger(e_act=8.0, e_move=80.0, e_conv=0.0, e_write=0.0,
                          e_oh=7.0, e_setup=5.0, repeats=1)
        candidate_fixed = ledger(e_act=20.0, e_move=3.0, e_conv=0.0, e_write=4.0,
                                 e_oh=5.0, e_setup=6.0, repeats=2)
        self.assertAlmostEqual(baseline.e_total, 100.0)
        budget = conversion_budget(baseline, candidate_fixed)
        self.assertAlmostEqual(budget.candidate_without_conversion_total, 35.0)
        self.assertAlmostEqual(budget.headroom, 65.0)
        self.assertAlmostEqual(budget.ratio, 0.0)
        self.assertTrue(budget.passes)

        below = conversion_budget(baseline, replace(candidate_fixed, e_conv=60.0))
        self.assertAlmostEqual(below.candidate_total, 95.0)
        self.assertAlmostEqual(below.ratio, 60.0 / 65.0)
        self.assertAlmostEqual(below.net_saving, 5.0)
        self.assertTrue(below.passes)

        exact = conversion_budget(baseline, replace(candidate_fixed, e_conv=65.0))
        self.assertAlmostEqual(exact.candidate_total, 100.0)
        self.assertAlmostEqual(exact.ratio, 1.0)
        self.assertFalse(exact.passes)  # ties are not a net benefit

        above = conversion_budget(baseline, replace(candidate_fixed, e_conv=70.0))
        self.assertAlmostEqual(above.ratio, 70.0 / 65.0)
        self.assertLess(above.net_saving, 0.0)
        self.assertFalse(above.passes)

    def test_no_headroom_means_no_positive_conversion_can_pass(self) -> None:
        baseline = ledger(e_act=5.0, e_move=10.0, e_conv=0.0, e_write=0.0,
                          e_oh=0.0, e_setup=0.0, repeats=1)
        candidate = ledger(e_act=20.0, e_move=3.0, e_conv=1.0, e_write=4.0,
                           e_oh=5.0, e_setup=0.0, repeats=1)
        budget = conversion_budget(baseline, candidate)
        self.assertLess(budget.headroom, 0.0)
        self.assertIsNone(budget.ratio)
        self.assertFalse(budget.passes)
        self.assertFalse(conversion_budget(baseline, replace(candidate, e_conv=0.0)).passes)

    def test_candidate_total_is_used_not_only_chip_energy(self) -> None:
        baseline = ledger()
        candidate = replace(baseline, e_oh=100.0)
        budget = conversion_budget(baseline, candidate)
        self.assertFalse(budget.passes)
        self.assertLess(budget.net_saving, 0.0)


class SerialLatencyTests(unittest.TestCase):
    def test_exposed_share_and_additive_identity(self) -> None:
        item = SerialLatency(t_act=8.0, t_move_exposed=30.0, t_conv=4.0,
                             t_write_exposed=2.0, t_oh=6.0)
        self.assertAlmostEqual(item.t_total, 50.0)
        self.assertAlmostEqual(item.eta_move, 0.6)
        self.assertAlmostEqual(item.move_only_gain(2.0), 50.0 / 35.0)
        self.assertAlmostEqual(item.max_move_only_gain, 2.5)

    def test_conversion_and_write_are_not_optional(self) -> None:
        item = SerialLatency(t_act=10.0, t_move_exposed=10.0,
                             t_conv=100.0, t_write_exposed=0.0, t_oh=0.0)
        self.assertAlmostEqual(item.eta_move, 10.0 / 120.0)
        self.assertLess(item.eta_move, 0.1)

    def test_validation(self) -> None:
        with self.assertRaises(ValueError):
            SerialLatency(-1.0, 2.0)
        with self.assertRaises(ValueError):
            SerialLatency(0.0, 0.0).eta_move
        with self.assertRaises(ValueError):
            SerialLatency(1.0, 1.0).with_move_improved(-2.0)


class FusionVectorTests(unittest.TestCase):
    def test_from_counts_normalises_and_omitted_levels_are_zero(self) -> None:
        vector = FusionVector.from_counts({"F0": 1, "F2": 2, "F3": 7})
        self.assertEqual(vector.as_tuple(), (0.1, 0.0, 0.2, 0.7))
        self.assertAlmostEqual(sum(vector.as_dict().values()), 1.0)
        self.assertAlmostEqual(vector.share("F3"), 0.7)
        with self.assertRaises(ValueError):
            vector.share("F4")

    def test_invalid_counts(self) -> None:
        with self.assertRaises(ValueError):
            FusionVector.from_counts({"F0": 0})
        with self.assertRaises(ValueError):
            FusionVector.from_counts({"F0": -1, "F1": 2})
        with self.assertRaises(ValueError):
            FusionVector.from_counts({"F0": 1, "CIM": 2})
        with self.assertRaises(TypeError):
            FusionVector.from_counts({"F0": 1.5})  # type: ignore[dict-item]
        with self.assertRaises(ValueError):
            FusionVector(0.5, 0.2, 0.2, 0.2)
        with self.assertRaises(ValueError):
            FusionVector(-0.1, 0.4, 0.4, 0.3)


class EventLedgerTests(unittest.TestCase):
    def test_events_aggregate_and_convert_to_ledger(self) -> None:
        events = [
            EnergyEvent("e1", "act", "analog_array", "array_slice", "cell_slots", 10.0),
            EnergyEvent("e2", "mov", "host_interface", "host_device", "input_read", 4.0),
            EnergyEvent("e3", "setup", "weight_programming", "weight_cells", "program", 6.0),
        ]
        ledger = EventLedger(events)
        self.assertEqual(ledger.totals()["setup"], 6.0)
        self.assertEqual(ledger.total_energy(), 20.0)
        cost = ledger.to_energy_ledger(repeats=3)
        self.assertEqual(cost.e_act, 10.0)
        self.assertEqual(cost.e_move, 4.0)
        self.assertEqual(cost.e_setup, 6.0)
        self.assertAlmostEqual(cost.e_total, 16.0)

    def test_duplicate_event_id_is_rejected_even_across_categories(self) -> None:
        with self.assertRaises(ValueError):
            EventLedger([
                EnergyEvent("same", "act", "array", "slice", "compute", 1.0),
                EnergyEvent("same", "mov", "host", "host_device", "read", 2.0),
            ])
        with self.assertRaises(ValueError):
            EventLedger([
                EnergyEvent("same", "act", "array", "slice", "compute", 1.0),
                EnergyEvent("same", "act", "array", "slice", "compute", 1.0),
            ])

    def test_event_fields_are_validated(self) -> None:
        with self.assertRaises(ValueError):
            EnergyEvent("e", "bogus", "array", "slice", "compute", 1.0)
        with self.assertRaises(ValueError):
            EnergyEvent("e", "act", "", "slice", "compute", 1.0)
        with self.assertRaises(ValueError):
            EnergyEvent("e", "act", "array", "slice", "compute", -1.0)


class CombineLedgerTests(unittest.TestCase):
    def test_serial_layers_add(self) -> None:
        a = EnergyLedger(e_act=1, e_move=2, e_conv=3, e_write=4, e_oh=5,
                         e_setup=6, repeats=4)
        b = EnergyLedger(e_act=10, e_move=20, e_conv=30, e_write=40, e_oh=50,
                         e_setup=60, repeats=4)
        total = combine_energy_ledgers([a, b])
        self.assertAlmostEqual(total.e_act, 11)
        self.assertAlmostEqual(total.e_move, 22)
        self.assertAlmostEqual(total.e_conv, 33)
        self.assertAlmostEqual(total.e_write, 44)
        self.assertAlmostEqual(total.e_oh, 55)
        self.assertAlmostEqual(total.e_setup, 66)
        self.assertEqual(total.repeats, 4)
        self.assertAlmostEqual(total.e_setup_amortized, 16.5)

    def test_cannot_combine_different_repeat_counts(self) -> None:
        with self.assertRaises(ValueError):
            combine_energy_ledgers([ledger(repeats=1), ledger(repeats=2)])
        with self.assertRaises(ValueError):
            combine_energy_ledgers([])


if __name__ == "__main__":
    unittest.main()

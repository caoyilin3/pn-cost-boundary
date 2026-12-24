from __future__ import annotations

import unittest

import numpy as np

from pnmodel.policy import conversion_energy_breakdown, repeat_read_ledger
from pnmodel.stats import bootstrap_mean_ci
from pnmodel.crossbar import run_gemv
from experiments.scenario import make_config


class RepeatReadAccountingTests(unittest.TestCase):
    def test_repeat_read_ledger_matches_declared_readout_model(self) -> None:
        rng = np.random.default_rng(5)
        W = rng.uniform(-1.0, 1.0, size=(4, 3))
        x = rng.uniform(-1.0, 1.0, size=(2, 4))
        cfg = make_config(4, 3, dac_bits=10, adc_bits=10)
        res = run_gemv(W, x, cfg, seed=0)
        parts = conversion_energy_breakdown(cfg, res.analog_utilization)
        self.assertAlmostEqual(parts["dac"] + parts["adc"],
                               res.analog_energy.e_conv)
        for repeats in (1, 2, 4, 8):
            ledger = repeat_read_ledger(
                res.analog_energy, cfg, res.analog_utilization, repeats
            )
            self.assertAlmostEqual(ledger.e_act, res.analog_energy.e_act * repeats)
            self.assertAlmostEqual(ledger.e_oh, res.analog_energy.e_oh * repeats)
            self.assertAlmostEqual(ledger.e_move, res.analog_energy.e_move)
            self.assertAlmostEqual(ledger.e_write, res.analog_energy.e_write)
            self.assertAlmostEqual(ledger.e_setup, res.analog_energy.e_setup)
            expected_conv = res.analog_energy.e_conv + parts["adc"] * (repeats - 1)
            self.assertAlmostEqual(ledger.e_conv, expected_conv)
            extra = (repeats - 1) * (
                parts["adc"] + res.analog_energy.e_act + res.analog_energy.e_oh
            )
            self.assertAlmostEqual(ledger.e_total,
                                   res.analog_energy.e_total + extra)

    def test_repeat_read_ledger_validates_repeats(self) -> None:
        W = np.ones((4, 3))
        x = np.ones((1, 4))
        cfg = make_config(4, 3, dac_bits=10, adc_bits=10)
        res = run_gemv(W, x, cfg, seed=0)
        with self.assertRaises(ValueError):
            repeat_read_ledger(res.analog_energy, cfg, res.analog_utilization, 0)


class BootstrapTests(unittest.TestCase):
    def test_bootstrap_ci_is_deterministic_and_brackets_mean(self) -> None:
        values = [1.0, 2.0, 3.0, 4.0, 5.0]
        a = bootstrap_mean_ci(values, seed=7, n_resamples=2000)
        b = bootstrap_mean_ci(values, seed=7, n_resamples=2000)
        self.assertEqual(a, b)
        self.assertAlmostEqual(a["mean"], 3.0)
        self.assertLessEqual(a["ci_low"], a["mean"])
        self.assertGreaterEqual(a["ci_high"], a["mean"])
        self.assertEqual(a["n"], 5)

    def test_bootstrap_rejects_empty(self) -> None:
        with self.assertRaises(ValueError):
            bootstrap_mean_ci([])
        with self.assertRaises(ValueError):
            bootstrap_mean_ci([1.0, 2.0], n_resamples=10)


if __name__ == "__main__":
    unittest.main()

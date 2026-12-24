from __future__ import annotations

import unittest

import numpy as np

from pnmodel.crossbar import (
    CrossbarConfig,
    EnergyAssumptions,
    WriteSchedule,
    crossbar_gemv,
    quantize_signed,
    run_gemv,
    weights_to_conductance,
)


def energy(**overrides) -> EnergyAssumptions:
    values = dict(
        provenance="synthetic:unit-tests-only",
        e_host_pj_per_bit=1.0,
        e_digital_mac_pj=0.2,
        e_digital_control_pj_per_pass=0.5,
        e_analog_cell_pj=0.01,
        e_analog_control_pj_per_pass=0.5,
        e_dac_pj_at_ref=10.0,
        e_adc_pj_at_ref=20.0,
        converter_ref_bits=8,
        converter_energy_exp2=True,
        e_dac_instance_pj=0.2,
        e_adc_instance_pj=0.3,
        e_weight_program_pj=1.0,
        e_weight_verify_pj=0.2,
        write_attempts=1.2,
    )
    values.update(overrides)
    return EnergyAssumptions(**values)


def config(**overrides) -> CrossbarConfig:
    values = dict(
        rows=4,
        cols=3,
        energy=energy(),
        input_bits=8,
        weight_bits=8,
        output_bits=8,
        dac_bits=8,
        adc_bits=8,
        input_range=1.0,
        weight_range=1.0,
        output_range=16.0,
        adc_range=16.0,
        g_min=0.05,
        g_max=1.0,
    )
    values.update(overrides)
    return CrossbarConfig(**values)


class IdealCrossbarTests(unittest.TestCase):
    def test_energy_provenance_is_required(self) -> None:
        for bad in ("", "unspecified", "TODO"):
            with self.assertRaises(ValueError):
                EnergyAssumptions(provenance=bad)

    def test_ohm_kcl_matches_numpy_with_high_precision(self) -> None:
        rng = np.random.default_rng(11)
        W = rng.uniform(-1.0, 1.0, size=(5, 4))
        x = rng.uniform(-1.0, 1.0, size=(3, 5))
        cfg = config(
            rows=5, cols=4,
            input_bits=24, weight_bits=24, output_bits=24, dac_bits=24, adc_bits=24,
            input_range=1.0, weight_range=1.0, output_range=32.0, adc_range=32.0,
        )
        G = weights_to_conductance(W, cfg)
        y = crossbar_gemv(x, G, cfg)
        # The quantised reference path (higher precision than float64 noise) agrees.
        xq = quantize_signed(x, cfg.input_bits, cfg.input_range)
        y_expected = quantize_signed(xq @ G.w_quantized, cfg.adc_bits, cfg.adc_range)
        y_expected = quantize_signed(y_expected, cfg.output_bits, cfg.output_range)
        np.testing.assert_allclose(y, y_expected, rtol=0.0, atol=1e-8)
        np.testing.assert_allclose(y, x @ W, rtol=0.0, atol=2e-4)

    def test_quantisation_error_decreases_with_bits(self) -> None:
        rng = np.random.default_rng(22)
        z = rng.uniform(-1.0, 1.0, size=(1000,))
        errors = [float(np.mean((quantize_signed(z, b, 1.0) - z) ** 2)) for b in (3, 4, 6, 8)]
        self.assertTrue(all(a > b for a, b in zip(errors, errors[1:])))

        W = rng.uniform(-1.0, 1.0, size=(16, 8))
        x = rng.uniform(-1.0, 1.0, size=(64, 16))
        analog_errors = []
        for b in (4, 6, 8, 10):
            cfg = config(
                rows=16, cols=8,
                input_bits=16, weight_bits=16, output_bits=16,
                dac_bits=b, adc_bits=b,
                input_range=1.0, weight_range=1.0, adc_range=32.0, output_range=32.0,
            )
            res = run_gemv(W, x, cfg, seed=22)
            analog_errors.append(res.analog_relative_l2_error)
            self.assertLess(res.digital_relative_l2_error, 1e-3)
        self.assertTrue(all(a > b for a, b in zip(analog_errors, analog_errors[1:])),
                        analog_errors)

    def test_output_bits_and_adc_bits_are_separate_stages(self) -> None:
        W = np.ones((4, 3))
        x = np.ones((1, 4))
        cfg = config(
            input_bits=16, weight_bits=16, dac_bits=16, adc_bits=16, output_bits=4,
            input_range=1.0, weight_range=1.0, output_range=8.0, adc_range=8.0,
        )
        result = run_gemv(W, x, cfg)
        # ADC at 16 bits, then the declared 4-bit digital output stage. The
        # extra 4-bit rounding at the output stage is observable by design.
        self.assertGreater(result.analog_relative_l2_error, 0.0)
        self.assertTrue(np.all(np.abs(result.y_analog) <= 8.0))


class NoiseAndReproducibilityTests(unittest.TestCase):
    def test_d2d_c2c_nonlinearity_read_noise_degrade_quality(self) -> None:
        rng = np.random.default_rng(7)
        W = rng.uniform(-1.0, 1.0, size=(8, 6))
        x = rng.uniform(-1.0, 1.0, size=(4, 8))
        cfg0 = config(rows=8, cols=6, adc_range=16.0, output_range=16.0)
        ideal = run_gemv(W, x, cfg0, seed=13)
        perturbations = {
            "d2d": {"d2d_rel_sigma": 0.04},
            "c2c": {"c2c_rel_sigma": 0.04},
            "nonlinearity": {"iv_nonlinearity": 0.20},
            "read_noise": {"read_noise_rel_std": 0.02},
        }
        for name, params in perturbations.items():
            with self.subTest(name=name):
                res = run_gemv(W, x, config(rows=8, cols=6, adc_range=16.0, output_range=16.0,
                                             **params), seed=13)
                self.assertGreater(res.analog_relative_l2_error,
                                   ideal.analog_relative_l2_error)

    def test_noise_is_reproducible_with_seed(self) -> None:
        rng = np.random.default_rng(8)
        W = rng.uniform(-1.0, 1.0, size=(8, 6))
        x = rng.uniform(-1.0, 1.0, size=(4, 8))
        cfg = config(rows=8, cols=6, adc_range=16.0, output_range=16.0,
                     d2d_rel_sigma=0.04, c2c_rel_sigma=0.04, read_noise_rel_std=0.02,
                     iv_nonlinearity=0.1)
        a = run_gemv(W, x, cfg, seed=99)
        b = run_gemv(W, x, cfg, seed=99)
        c = run_gemv(W, x, cfg, seed=100)
        np.testing.assert_array_equal(a.y_analog, b.y_analog)
        self.assertFalse(np.array_equal(a.y_analog, c.y_analog))

    def test_zero_weight_has_nonzero_g_min_not_physical_zero(self) -> None:
        W = np.array([[0.0, 1.0], [-2.0, 0.0]])
        cfg = config(rows=2, cols=2, weight_bits=12, weight_range=2.0,
                     g_min=0.05, g_max=1.0)
        G = weights_to_conductance(W, cfg)
        self.assertAlmostEqual(G.plus[0, 0], cfg.g_min)
        self.assertAlmostEqual(G.minus[0, 0], cfg.g_min)
        self.assertAlmostEqual(G.plus[1, 1], cfg.g_min)
        self.assertAlmostEqual(G.minus[1, 1], cfg.g_min)
        # differential current is the chosen weight; unused branch stays at g_min
        np.testing.assert_allclose((G.plus - G.minus) / G.g_unit, G.w_quantized,
                                   rtol=0.0, atol=1e-12)


class SparsityAndUtilizationTests(unittest.TestCase):
    def test_zero_counts_decompose_exactly(self) -> None:
        x = np.array([[1.0, 0.0, 2.0, 0.0],
                      [0.0, 3.0, 0.0, 4.0]])
        W = np.array([[0.0, 1.0, -2.0, 0.0],
                      [0.0, 0.0, 1.0, 0.0],
                      [2.0, 0.0, 0.0, 0.0],
                      [0.0, 0.0, 0.0, 0.0]])
        res = run_gemv(W, x, config(rows=4, cols=4), seed=0)
        s = res.sparsity
        self.assertEqual(s.n_nominal, 32)
        self.assertEqual(s.n_use, 4)
        self.assertEqual(s.n_input_zero + s.n_weight_zero - s.n_both_zero,
                         s.n_zero_either)
        self.assertEqual(s.n_use + s.n_zero_either, s.n_nominal)
        self.assertEqual(s.n_weight_zero, 24)
        self.assertEqual(s.weight_active_columns, 3)
        self.assertEqual(s.weight_active_rows, 3)
        self.assertEqual(s.n_both_zero, 12)

    def test_column_structured_sparsity_helps_more_than_random_at_same_nnz(self) -> None:
        x = np.ones((1, 8))
        W_struct = np.ones((8, 8))
        W_struct[:, :4] = 0.0                    # 32 zeros, 4 inactive columns
        W_random = np.ones((8, 8))
        W_random[:4, :] = 0.0                    # 32 zeros spread over every column
        cfg_gated = config(rows=8, cols=8, column_gating=True,
                           skip_zero_input_rows=False)
        cfg_ungated = config(rows=8, cols=8, column_gating=False,
                             skip_zero_input_rows=False)
        rs = run_gemv(W_struct, x, cfg_gated, seed=0)
        rr = run_gemv(W_random, x, cfg_gated, seed=0)
        self.assertEqual(rs.n_use, rr.n_use)
        self.assertEqual(rs.sparsity.n_weight_zero, rr.sparsity.n_weight_zero)
        self.assertEqual(rs.analog_utilization.active_weight_columns, 4)
        self.assertEqual(rr.analog_utilization.active_weight_columns, 8)
        self.assertEqual(rs.analog_utilization.converted_columns_per_pass, 4)
        self.assertEqual(rr.analog_utilization.converted_columns_per_pass, 8)
        self.assertLess(rs.analog_n_exec, rr.analog_n_exec)
        self.assertLess(rs.analog_energy.e_conv, rr.analog_energy.e_conv)
        self.assertEqual(rs.analog_utilization.adc_conversion_events, 4)
        self.assertEqual(rr.analog_utilization.adc_conversion_events, 8)

        rs_ungated = run_gemv(W_struct, x, cfg_ungated, seed=0)
        rr_ungated = run_gemv(W_random, x, cfg_ungated, seed=0)
        self.assertEqual(rs_ungated.analog_utilization.converted_columns_per_pass, 8)
        self.assertEqual(rr_ungated.analog_utilization.converted_columns_per_pass, 8)
        self.assertEqual(rs_ungated.analog_n_exec, rr_ungated.analog_n_exec)

    def test_input_zero_skipping_is_optional(self) -> None:
        W = np.ones((4, 2))
        x = np.array([[1.0, 0.0, 1.0, 0.0]])
        no_skip = run_gemv(W, x, config(rows=4, cols=2, skip_zero_input_rows=False,
                                       column_gating=False), seed=0)
        skip = run_gemv(W, x, config(rows=4, cols=2, skip_zero_input_rows=True,
                                     column_gating=False), seed=0)
        self.assertEqual(no_skip.analog_utilization.total_driven_rows, 4)
        self.assertEqual(skip.analog_utilization.total_driven_rows, 2)
        self.assertEqual(no_skip.analog_n_exec, 8)
        self.assertEqual(skip.analog_n_exec, 4)
        self.assertLess(skip.analog_energy.e_act, no_skip.analog_energy.e_act)
        self.assertLess(skip.analog_energy.e_conv, no_skip.analog_energy.e_conv)

    def test_padding_and_batch_are_visible_in_utilization(self) -> None:
        W = np.ones((4, 3))
        x = np.ones((2, 4))
        res = run_gemv(W, x, config(rows=6, cols=5, skip_zero_input_rows=False,
                                    column_gating=False), seed=0)
        u = res.analog_utilization
        self.assertAlmostEqual(u.logical_fill_fraction, 12.0 / 30.0)
        self.assertEqual(u.batch_passes, 2)
        self.assertEqual(u.converted_columns_per_pass, 5)
        self.assertEqual(u.total_driven_rows, 12)
        self.assertEqual(u.n_exec, 60)
        self.assertEqual(u.dac_conversion_events, 12)
        self.assertEqual(u.adc_conversion_events, 10)
        self.assertEqual(res.n_nominal, 24)

        gated = run_gemv(W, x, config(rows=6, cols=5, skip_zero_input_rows=True,
                                      column_gating=True), seed=0)
        self.assertEqual(gated.analog_utilization.total_driven_rows, 8)
        self.assertEqual(gated.analog_utilization.converted_columns_per_pass, 3)
        self.assertEqual(gated.analog_n_exec, 24)

    def test_converter_sharing_changes_instances_and_latency_proxy_not_events(self) -> None:
        rng = np.random.default_rng(3)
        W = rng.uniform(-1.0, 1.0, size=(4, 3))
        x = rng.uniform(-1.0, 1.0, size=(2, 4))
        per = run_gemv(W, x, config(adc_sharing="per_column"), seed=5)
        shared = run_gemv(W, x, config(adc_sharing="time_shared"), seed=5)
        self.assertEqual(per.analog_utilization.adc_conversion_events,
                         shared.analog_utilization.adc_conversion_events)
        self.assertEqual(per.analog_utilization.adc_active_instance_visits, 6)
        self.assertEqual(shared.analog_utilization.adc_active_instance_visits, 2)
        self.assertGreater(shared.analog_utilization.conversion_latency_proxy_cycles,
                           per.analog_utilization.conversion_latency_proxy_cycles)
        self.assertLess(shared.analog_energy.e_conv, per.analog_energy.e_conv)

        per_dac = run_gemv(W, x, config(dac_sharing="per_row"), seed=5)
        shared_dac = run_gemv(W, x, config(dac_sharing="time_shared"), seed=5)
        self.assertEqual(per_dac.analog_utilization.dac_conversion_events,
                         shared_dac.analog_utilization.dac_conversion_events)
        self.assertEqual(shared_dac.analog_utilization.dac_active_instance_visits, 2)
        self.assertLess(shared_dac.analog_energy.e_conv, per_dac.analog_energy.e_conv)


class LedgerAndWriteScheduleTests(unittest.TestCase):
    def test_closed_event_ledger_and_schema(self) -> None:
        rng = np.random.default_rng(4)
        W = rng.uniform(-1.0, 1.0, size=(4, 3))
        x = rng.uniform(-1.0, 1.0, size=(2, 4))
        res = run_gemv(W, x, config(), seed=0)
        fields = {"act": "e_act", "mov": "e_move", "conv": "e_conv",
                  "wr": "e_write", "oh": "e_oh", "setup": "e_setup"}
        for events, ledger in ((res.analog_events, res.analog_energy),
                               (res.digital_events, res.digital_energy)):
            totals = events.totals()
            for category, field in fields.items():
                self.assertAlmostEqual(totals[category], getattr(ledger, field))
            self.assertAlmostEqual(sum(totals.values()),
                                   ledger.e_total + ledger.e_setup
                                   - ledger.e_setup_amortized)
            ids = [event.event_id for event in events.events]
            self.assertEqual(len(ids), len(set(ids)))
            for event in events.events:
                self.assertTrue(event.domain)
                self.assertTrue(event.boundary)
                self.assertTrue(event.event_type)

    def test_static_setup_is_amortised_over_R(self) -> None:
        rng = np.random.default_rng(5)
        W = rng.uniform(-1.0, 1.0, size=(4, 3))
        x = rng.uniform(-1.0, 1.0, size=(2, 4))
        one = run_gemv(W, x, config(write_schedule=WriteSchedule(mode="static_inference", R=1)),
                       seed=0)
        many = run_gemv(W, x, config(write_schedule=WriteSchedule(mode="static_inference", R=50)),
                        seed=0)
        expected_setup = 4 * 3 * (1.0 + 0.2) * 1.2
        self.assertAlmostEqual(one.analog_energy.e_setup, expected_setup)
        self.assertAlmostEqual(many.analog_energy.e_setup, expected_setup)
        self.assertAlmostEqual(many.analog_energy.e_setup_amortized, expected_setup / 50.0)
        self.assertLess(many.analog_energy.e_total, one.analog_energy.e_total)
        self.assertEqual(one.digital_energy.e_setup, 0.0)

    def test_online_update_modes_and_verify_retry_are_explicit(self) -> None:
        rng = np.random.default_rng(6)
        W = rng.uniform(-1.0, 1.0, size=(4, 3))
        x = rng.uniform(-1.0, 1.0, size=(3, 4))
        cost = (1.0 + 0.2) * 1.2
        sample_sched = WriteSchedule(mode="online_per_sample", R=10, weights_per_update=6,
                                     updates_per_sample=2, updates_per_batch=1,
                                     initial_program=False, include_verify_retry=True)
        sample = run_gemv(W, x, config(write_schedule=sample_sched), seed=0)
        self.assertAlmostEqual(sample.analog_energy.e_write, 3 * 2 * 6 * cost)
        self.assertEqual(sample.analog_energy.e_setup, 0.0)

        batch_sched = WriteSchedule(mode="online_per_batch", R=10, weights_per_update=4,
                                    updates_per_sample=1, updates_per_batch=3,
                                    initial_program=False, include_verify_retry=True)
        batch = run_gemv(W, x, config(write_schedule=batch_sched), seed=0)
        self.assertAlmostEqual(batch.analog_energy.e_write, 3 * 4 * cost)

        no_verify_sched = WriteSchedule(mode="online_per_batch", R=10, weights_per_update=4,
                                        updates_per_batch=3, initial_program=False,
                                        include_verify_retry=False)
        no_verify = run_gemv(W, x, config(write_schedule=no_verify_sched), seed=0)
        self.assertAlmostEqual(no_verify.analog_energy.e_write, 3 * 4 * 1.0)
        self.assertLess(no_verify.analog_energy.e_write, batch.analog_energy.e_write)

        refresh_sched = WriteSchedule(mode="static_inference", R=1, initial_program=False,
                                      refresh_fraction_per_eval=0.5)
        refresh = run_gemv(W, x, config(write_schedule=refresh_sched), seed=0)
        self.assertAlmostEqual(refresh.analog_energy.e_write, 4 * 3 * 0.5 * cost)

        with self.assertRaises(ValueError):
            WriteSchedule(mode="online_per_batch", weights_per_update=0)
        bad_sched = WriteSchedule(mode="online_per_batch", weights_per_update=13)
        with self.assertRaises(ValueError):
            run_gemv(W, x, config(write_schedule=bad_sched), seed=0)

    def test_baseline_moves_explicit_bytes_and_analog_download_is_amortised(self) -> None:
        W = np.ones((4, 3))
        x = np.ones((2, 4))
        cfg = config(rows=4, cols=3, input_bits=8, weight_bits=8, output_bits=8,
                     write_schedule=WriteSchedule(mode="static_inference", R=10))
        res = run_gemv(W, x, cfg, seed=0)
        self.assertEqual(res.digital_movement_bits["host_input_per_eval"], 2 * 4 * 8)
        self.assertEqual(res.digital_movement_bits["host_output_per_eval"], 2 * 3 * 8)
        self.assertEqual(res.digital_movement_bits["host_weight_read_per_eval"], 4 * 3 * 8)
        self.assertEqual(res.analog_movement_bits["host_weight_download_amortized"],
                         4 * 3 * 8 / 10.0)
        self.assertGreater(res.digital_energy.e_move, 0.0)
        self.assertGreater(res.analog_energy.e_move, 0.0)

    def test_conversion_budget_crosses_one_in_synthetic_scenario(self) -> None:
        en = energy(e_host_pj_per_bit=2.0, e_digital_mac_pj=0.2,
                    e_digital_control_pj_per_pass=50.0, e_analog_cell_pj=0.01,
                    e_analog_control_pj_per_pass=50.0, e_dac_pj_at_ref=20.0,
                    e_adc_pj_at_ref=400.0, converter_ref_bits=8,
                    e_dac_instance_pj=2.0, e_adc_instance_pj=5.0,
                    e_weight_program_pj=1.0, e_weight_verify_pj=0.2,
                    write_attempts=1.2,
                    provenance="synthetic:test-conversion-budget")
        rng = np.random.default_rng(2026)
        W = rng.uniform(-1.0, 1.0, size=(128, 32))
        x = rng.uniform(-1.0, 1.0, size=(1, 128))
        sched = WriteSchedule(mode="static_inference", R=1000)
        ratios = {}
        for bits in (6, 8, 10, 12):
            cfg = CrossbarConfig(rows=128, cols=32, energy=en,
                                 input_bits=12, weight_bits=12, output_bits=12,
                                 dac_bits=bits, adc_bits=bits,
                                 input_range=1.0, weight_range=1.0,
                                 adc_range=32.0, output_range=32.0,
                                 write_schedule=sched)
            res = run_gemv(W, x, cfg, seed=7)
            self.assertEqual(res.conversion_budget.passes,
                             res.analog_energy.e_total < res.digital_energy.e_total)
            ratios[bits] = res.conversion_budget.ratio
        self.assertLess(ratios[6], 1.0)
        self.assertGreaterEqual(ratios[12], 1.0)


if __name__ == "__main__":
    unittest.main()

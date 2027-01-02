"""Tests for tools/spsa_tune.py (#410) and the parameter file support of tools/fixed_count_match.py. No engine and no Cute
Chess run: matches come from tools/tests/sim_cutechess.py, a double that draws games from a quadratic model of the true Elo
and writes logs and PGNs that tools/match_validation.py accepts. What these tests show is that the loop is wired correctly
and keeps its guarantees. They are not evidence about the real engine, and the simulated qualification at the end is not
the qualification of #410, which needs real games.
"""

import contextlib
import io
import json
import os
import random
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(TESTS))

import fixed_count_match as fcm  # noqa: E402
import sim_cutechess as sim  # noqa: E402
import spsa_tune as spsa  # noqa: E402
import tuning_qualification as tq  # noqa: E402

MODEL = {"production": {"ATK_A": 10, "ATK_B": 20, "ATK_C": 5}, "optimum": {"ATK_A": 10, "ATK_B": 20, "ATK_C": 5},
         "radius": {"ATK_A": 8, "ATK_B": 10, "ATK_C": 6}, "weight": {"ATK_A": 1.0, "ATK_B": 0.1, "ATK_C": 0.1},
         "scale": 250.0, "draw": 0.33}


def config(**over):
    raw = {"parameters": [{"name": n, "production": MODEL["production"][n], "radius": MODEL["radius"][n]} for n in MODEL["production"]],
           "seed": 11, "budget_games": 640, "games_per_iteration": 64}
    raw.update(over)
    return raw


PLUS = {"ATK_A": 12, "ATK_B": 22, "ATK_C": 7}
MINUS = {"ATK_A": 8, "ATK_B": 18, "ATK_C": 3}


def sim_play(model=MODEL, fail=None, interrupt=None, seen=None, abnormal=None):
    """An in-process match: the same model as sim_cutechess, no processes. `fail` and `interrupt` are the (k, attempt) pairs
    whose match is a discard or is cut by an interruption; `abnormal` maps a (k, attempt) to its (time forfeits, illegal moves)."""
    def play(folder, plus, minus, games, seed):
        k, attempt = int(folder.name.split("-")[1]), int(folder.name.split("-")[3])
        if seen is not None:
            seen.append((k, attempt, plus, minus, games, seed))
        if (k, attempt) == interrupt:
            raise KeyboardInterrupt
        if (k, attempt) == fail:
            raise spsa.MatchInvalid("an engine disconnected")
        edge = sim.true_elo(model, plus) - sim.true_elo(model, minus)
        p = min(max(1.0 / (1.0 + 10.0 ** (-edge / 400.0)), 0.17), 0.83)
        rng = random.Random(f"sim-{seed}")
        w = l = d = 0
        for _ in range(games):
            u = rng.random()
            if u < p - 0.165:
                w += 1
            elif u < p + 0.165:
                d += 1
            else:
                l += 1
        forfeits, illegal = (abnormal or {}).get((k, attempt), (0, 0))
        return spsa.Outcome(w, l, d, forfeits, games // 2, {}, illegal)
    return play


def records(run_dir):
    return [json.loads(line) for line in (Path(run_dir) / spsa.LOG_NAME).read_text(encoding="utf-8").splitlines()]


def stable(recs):
    return [{k: v for k, v in r.items() if k != "utc"} for r in recs]


class Workspaceless:
    def temp(self):
        d = Path(tempfile.mkdtemp(prefix="spsa-test-")).resolve()
        self.addCleanup(shutil.rmtree, d, True)
        return d

    def drive(self, cfg, run_dir, play, resume=False):
        jar, book = run_dir.parent / "e.jar", run_dir.parent / "b.epd"
        jar.write_bytes(b"jar")
        book.write_text("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -\n")
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                code = spsa.run_loop(cfg, run_dir, play, str(jar), str(book), resume)
        except KeyboardInterrupt:
            code = "interrupted"
        return code


class ConfigTests(unittest.TestCase):
    def test_a_mistyped_key_is_refused_not_defaulted(self):
        with self.assertRaisesRegex(spsa.ConfigError, "unknown config key"):
            spsa.load_config(config(games_per_iteraton=64))

    def test_an_odd_pair_count_a_tiny_radius_contempt_and_a_start_out_of_range_are_refused(self):
        bad = [config(games_per_iteration=63), config(budget_games=32),
               config(parameters=[{"name": "ATK_A", "production": 10, "radius": 3}]),
               config(parameters=[{"name": "CONTEMPT_VALUE", "production": 0, "radius": 8}]),
               config(start={"ATK_A": 99}), config(start={"NOT_TUNED": 1}), config(parameters=[])]
        for raw in bad:
            with self.assertRaises(spsa.ConfigError, msg=str(raw)[:80]):
                spsa.load_config(raw)

    def test_the_gain_exponents_the_stability_fraction_and_the_concurrency_are_range_checked(self):
        for over in ({"alpha": 0.5}, {"alpha": 1.5}, {"alpha": -1.0}, {"alpha": float("nan")}, {"alpha": "0.6"},
                     {"gamma": 0.0}, {"gamma": -0.1}, {"gamma": 0.7}, {"gamma": float("inf")},
                     {"stability_fraction": -0.1}, {"stability_fraction": 1.5},
                     {"concurrency": 0}, {"concurrency": -2}, {"concurrency": 2.5}, {"concurrency": 1000}, {"concurrency": True},
                     {"max_time_forfeits_per_iteration": -1}, {"max_time_forfeits_per_iteration": 65},
                     {"max_time_forfeits_per_iteration": 1.5}):
            with self.assertRaises(spsa.ConfigError, msg=str(over)):
                spsa.load_config(config(**over))
        for over in ({"alpha": 1.0}, {"gamma": 0.3}, {"stability_fraction": 0.0}, {"stability_fraction": 1.0},
                     {"concurrency": 1}, {"max_time_forfeits_per_iteration": 0}):
            spsa.load_config(config(**over))

    def test_two_sided_resign_is_opt_in_and_leaves_existing_configs_and_their_hash_unchanged(self):
        plain = spsa.load_config(config())
        self.assertNotIn("resign_twosided", plain.canonical)  # no default entry, so the config_sha256 is the old one
        self.assertFalse(plain.resign_twosided)
        command = spsa.match_command(plain, "vex.jar", "book.epd", 2, 1, Path("out"), Path("a.txt"), Path("b.txt"), False)
        self.assertNotIn("--resign-twosided", command)
        armed = spsa.load_config(config(resign_twosided=True))
        self.assertTrue(armed.resign_twosided)
        self.assertNotEqual(plain.sha256, armed.sha256)
        command = spsa.match_command(armed, "vex.jar", "book.epd", 2, 1, Path("out"), Path("a.txt"), Path("b.txt"), False)
        self.assertEqual(1, command.count("--resign-twosided"))
        for bad in (1, "true", None):
            with self.assertRaises(spsa.ConfigError, msg=repr(bad)):
                spsa.load_config(config(resign_twosided=bad))

    def test_every_match_passes_hash_16_to_both_engines_and_a_non_positive_hash_is_refused(self):
        for hash_mb in (None, 32):
            cfg = spsa.load_config(config() if hash_mb is None else config(hash_mb=hash_mb))
            expected = 16 if hash_mb is None else hash_mb
            self.assertEqual(expected, cfg.hash_mb)
            self.assertEqual(expected, cfg.canonical["hash_mb"])  # recorded in the run_start config
            command = spsa.match_command(cfg, "vex.jar", "book.epd", 2, 1, Path("out"), Path("a.txt"), Path("b.txt"), False)
            for flag in ("--new-option", "--old-option"):
                self.assertEqual(f"Hash={expected}", command[command.index(flag) + 1], flag)
                self.assertIn((flag, "EvalType=Classical"), list(zip(command, command[1:])))
        for bad in (0, -16, True, 2.5, "16"):
            with self.assertRaises(spsa.ConfigError, msg=repr(bad)):
                spsa.load_config(config(hash_mb=bad))

    def test_one_time_forfeit_per_iteration_is_the_default_policy(self):
        self.assertEqual(1, spsa.load_config(config()).max_time_forfeits)

    def test_the_comparison_settings_are_the_defaults(self):
        cfg = spsa.load_config(config())
        self.assertEqual((0.002, 0.5, 0.602, 0.101, 0.1, 0.2), (cfg.a, cfg.c, cfg.alpha, cfg.gamma, cfg.stability_fraction, cfg.tail_fraction))
        self.assertEqual(10, cfg.iterations)


class PlanTests(unittest.TestCase):
    def test_a_plan_is_a_pure_function_of_seed_k_and_theta(self):
        cfg = spsa.load_config(config())
        theta = [0.1, -0.2, 0.0]
        self.assertEqual(spsa.plan_iteration(cfg, 3, theta), spsa.plan_iteration(cfg, 3, theta))
        self.assertNotEqual(spsa.plan_iteration(cfg, 3, theta)["delta"] + [3], spsa.plan_iteration(cfg, 4, theta)["delta"] + [3, 4])
        other = spsa.load_config(config(seed=12))
        self.assertNotEqual([spsa.plan_iteration(cfg, k, theta)["delta"] for k in range(1, 9)],
                            [spsa.plan_iteration(other, k, theta)["delta"] for k in range(1, 9)])

    def test_plus_and_minus_always_differ_by_whole_values_inside_the_range(self):
        cfg = spsa.load_config(config(budget_games=6400))
        for k in range(1, cfg.iterations + 1):
            for theta in ([0.0] * 3, [1.0, -1.0, 0.9]):
                plan = spsa.plan_iteration(cfg, k, theta)
                for p in cfg.params:
                    self.assertNotEqual(plan["plus_values"][p.name], plan["minus_values"][p.name])
                    for side in ("plus_values", "minus_values"):
                        self.assertLessEqual(abs(plan[side][p.name] - p.production), p.radius)

    def test_every_plan_names_the_keys_whose_perturbation_was_clipped_at_the_range_edge(self):
        cfg = spsa.load_config(config(budget_games=6400))
        centre = spsa.plan_iteration(cfg, 1, [0.0] * 3)
        self.assertEqual([], centre["clipped"])  # c_1 = 0.5 from theta 0 stays inside [-1, 1]
        for k in range(1, cfg.iterations + 1):
            edge = spsa.plan_iteration(cfg, k, [1.0, -1.0, 0.0])
            self.assertEqual(["ATK_A", "ATK_B"], edge["clipped"], k)
            # the pair of a clipped key is still distinct and one side sits on the range edge
            for name, bound in (("ATK_A", "max"), ("ATK_B", "min")):
                values = (edge["plus_values"][name], edge["minus_values"][name])
                self.assertNotEqual(*values)
                p = next(p for p in cfg.params if p.name == name)
                self.assertIn(p.production + p.radius if bound == "max" else p.production - p.radius, values)

    def test_a_perturbation_that_could_round_to_nothing_is_refused_by_the_config(self):
        with self.assertRaisesRegex(spsa.ConfigError, "shrinks below one whole value"):
            spsa.load_config(config(c=0.05))  # 0.05 of a radius of 6 is less than one value
        # The check is exact: the smallest accepted c leaves a last perturbation of at least one whole value, so plus and
        # minus differ for every iteration, every theta (including at the range edge) and every delta.
        cfg = spsa.load_config(config(budget_games=64 * 31, c=0.5))
        for k in range(1, cfg.iterations + 1):
            for theta in ([0.0] * 3, [1.0] * 3, [-1.0] * 3):
                plan = spsa.plan_iteration(cfg, k, theta)
                self.assertTrue(all(plan["plus_values"][n] != plan["minus_values"][n] for n in plan["plus_values"]), (k, theta))

    def test_the_plan_guard_is_still_there_and_a_late_failure_writes_a_run_end(self):
        cfg = spsa.load_config(config())
        same = {"ATK_A": 10, "ATK_B": 20, "ATK_C": 5}
        real = spsa.plan_iteration

        def late(c, k, theta):
            if k == 3:
                raise spsa.ConfigError("iteration 3: the plus and minus values of ['ATK_A'] round to the same integer")
            return real(c, k, theta)
        run = Path(tempfile.mkdtemp(prefix="spsa-late-")).resolve() / "r"
        self.addCleanup(shutil.rmtree, run.parent, True)
        with mock.patch.object(spsa, "plan_iteration", late), self.assertRaisesRegex(spsa.ConfigError, "round to the same integer"):
            Workspaceless.drive(self, cfg, run, sim_play())
        recs = records(run)
        self.assertEqual("run_end", recs[-1]["event"])
        self.assertFalse(recs[-1]["complete"])
        self.assertIn("round to the same integer", recs[-1]["reason"])
        self.assertEqual((128, 0, 640 - 128), (recs[-1]["games_counted"], recs[-1]["games_discarded"], recs[-1]["games_unspent"]))
        self.assertEqual(2, len([r for r in recs if r["event"] == "iteration_end"]))
        self.assertEqual(same.keys(), recs[-1]["final_values"].keys())

    def test_the_update_moves_towards_the_better_side_by_the_applied_separation(self):
        cfg = spsa.load_config(config())
        plan = spsa.plan_iteration(cfg, 1, [0.0] * 3)
        up = spsa.next_theta(cfg, [0.0] * 3, plan, 40.0)
        for t, d in zip(up, plan["delta"]):
            self.assertGreater(t * d, 0)  # plus won: theta moves along delta
        down = spsa.next_theta(cfg, [0.0] * 3, plan, -40.0)
        self.assertEqual([-t for t in up], down)

    def test_a_shutout_is_a_finite_measurement(self):
        self.assertTrue(abs(spsa.measured_elo(32, 0, 0)) < 1000 and abs(spsa.measured_elo(0, 32, 0)) < 1000)


class LoopTests(Workspaceless, unittest.TestCase):
    def test_a_run_is_reproducible_and_the_log_has_everything_the_issue_asks_for(self):
        cfg = spsa.load_config(config())
        a, b = self.temp() / "r", self.temp() / "r"
        self.assertEqual(0, self.drive(cfg, a, sim_play()))
        self.assertEqual(0, self.drive(cfg, b, sim_play()))
        self.assertEqual(stable(records(a)), stable(records(b)))
        recs = records(a)
        start = recs[0]
        self.assertEqual(("run_start", spsa.SCHEMA), (start["event"], start["schema"]))
        self.assertEqual(64, len(start["jar"]["sha256"]))
        starts = [r for r in recs if r["event"] == "iteration_start"]
        ends = [r for r in recs if r["event"] == "iteration_end"]
        self.assertEqual(10, len(starts))
        for field in ("theta", "delta", "plus_values", "minus_values", "match_seed", "games_requested", "a_k", "c_k"):
            self.assertIn(field, starts[0])
        for field in ("wins", "losses", "draws", "games", "diff_elo", "theta_after", "time_forfeits"):
            self.assertIn(field, ends[0])
        self.assertEqual("run_end", recs[-1]["event"])
        c = spsa.load_config(config(seed=12))
        other = self.temp() / "r"
        self.drive(c, other, sim_play())
        self.assertNotEqual(stable(records(a))[1:], stable(records(other))[1:])

    def test_the_log_never_holds_an_absolute_path(self):
        cfg = spsa.load_config(config())
        run = self.temp() / "r"
        self.drive(cfg, run, sim_play())
        text = (run / spsa.LOG_NAME).read_text(encoding="utf-8")
        self.assertNotIn(str(run.parent), text)
        self.assertNotIn(str(Path.home()), text)

    def test_the_budget_is_hard_and_every_game_is_accounted_for(self):
        cfg = spsa.load_config(config(budget_games=700))  # 10 iterations of 64, 60 games unspent by design
        run = self.temp() / "r"
        self.assertEqual(0, self.drive(cfg, run, sim_play()))
        end = records(run)[-1]
        self.assertEqual((640, 0, 60, True), (end["games_counted"], end["games_discarded"], end["games_unspent"], end["complete"]))
        self.assertEqual(700, end["games_counted"] + end["games_discarded"] + end["games_unspent"])

    def test_an_invalid_match_is_charged_never_counted_and_stops_the_run(self):
        cfg = spsa.load_config(config())
        run = self.temp() / "r"
        self.assertEqual(spsa.STOPPED_ON_DISCARD, self.drive(cfg, run, sim_play(fail=(4, 1))))
        recs = records(run)
        self.assertEqual("iteration_discarded", recs[-1]["event"])
        self.assertEqual(3, len([r for r in recs if r["event"] == "iteration_end"]))
        self.assertNotIn("run_end", [r["event"] for r in recs])
        self.assertEqual(3 * 64, spsa.read_state(recs).counted)
        self.assertEqual(64, spsa.read_state(recs).discarded)

    def test_one_time_forfeit_is_counted_and_recorded_but_two_time_forfeits_or_any_illegal_move_discard_the_iteration(self):
        cfg = spsa.load_config(config())
        run = self.temp() / "r"
        self.assertEqual(0, self.drive(cfg, run, sim_play(abnormal={(2, 1): (1, 0)})))
        ends = [r for r in records(run) if r["event"] == "iteration_end"]
        self.assertEqual([0, 1, 0], [ends[0]["time_forfeits"], ends[1]["time_forfeits"], ends[2]["time_forfeits"]])
        self.assertEqual(10 * 64, spsa.read_state(records(run)).counted)
        for abnormal, text in (((2, 0), "2 time forfeit"), ((1, 1), "1 illegal move"), ((0, 1), "1 illegal move"), ((0, 3), "3 illegal move")):
            run = self.temp() / "r"
            self.assertEqual(spsa.STOPPED_ON_DISCARD, self.drive(cfg, run, sim_play(abnormal={(4, 1): abnormal})))
            recs = records(run)
            self.assertEqual("iteration_discarded", recs[-1]["event"])
            self.assertIn(text, recs[-1]["reason"])
            self.assertEqual((abnormal[0], abnormal[1]), (recs[-1]["time_forfeits"], recs[-1]["illegal_moves"]))
            self.assertNotIn("run_end", [r["event"] for r in recs])
            state = spsa.read_state(recs)
            self.assertEqual((3 * 64, 64), (state.counted, state.discarded))   # charged in full, never counted
            self.assertEqual(3, len(state.thetas))                              # theta did not move

    def test_the_forfeit_allowance_is_the_config_value(self):
        cfg = spsa.load_config(config(max_time_forfeits_per_iteration=0))
        run = self.temp() / "r"
        self.assertEqual(spsa.STOPPED_ON_DISCARD, self.drive(cfg, run, sim_play(abnormal={(1, 1): (1, 0)})))
        cfg = spsa.load_config(config(max_time_forfeits_per_iteration=3))
        run = self.temp() / "r"
        self.assertEqual(0, self.drive(cfg, run, sim_play(abnormal={(1, 1): (3, 0)})))

    def test_resume_replays_the_discarded_iteration_with_the_same_seeds_and_double_counts_nothing(self):
        cfg = spsa.load_config(config(budget_games=768))  # 12 iterations of 64
        whole, cut = self.temp() / "r", self.temp() / "r"
        seen_whole, seen_cut = [], []
        self.drive(cfg, whole, sim_play(seen=seen_whole))
        self.drive(cfg, cut, sim_play(fail=(4, 1), seen=seen_cut))
        self.assertEqual(0, self.drive(cfg, cut, sim_play(seen=seen_cut), resume=True))
        retry = [s for s in seen_cut if s[0] == 4]
        self.assertEqual([(4, 1), (4, 2)], [(s[0], s[1]) for s in retry])
        self.assertEqual(retry[0][2:], retry[1][2:])  # the same vectors, games and match seed
        s = spsa.read_state(records(cut))
        self.assertEqual((11 * 64, 64), (s.counted, s.discarded))  # the discard used one iteration of the budget
        self.assertEqual(768, s.counted + s.discarded + records(cut)[-1]["games_unspent"])
        self.assertFalse(records(cut)[-1]["complete"])
        # the first iterations are the ones of the uninterrupted run
        self.assertEqual([r for r in stable(records(whole)) if r["event"] == "iteration_end"][:3],
                         [r for r in stable(records(cut)) if r["event"] == "iteration_end"][:3])

    def test_an_interruption_between_start_and_end_becomes_a_discard_on_resume(self):
        cfg = spsa.load_config(config(budget_games=768))
        run = self.temp() / "r"
        self.assertEqual("interrupted", self.drive(cfg, run, sim_play(interrupt=(5, 1))))
        self.assertEqual("iteration_start", records(run)[-1]["event"])
        self.assertEqual(0, self.drive(cfg, run, sim_play(), resume=True))
        recs = records(run)
        discards = [r for r in recs if r["event"] == "iteration_discarded"]
        self.assertEqual([(5, 1, 64)], [(d["k"], d["attempt"], d["games_charged"]) for d in discards])
        self.assertIn("interrupted", discards[0]["reason"])
        self.assertEqual(11, len([r for r in recs if r["event"] == "iteration_end"]))

    def test_resume_refuses_a_different_run_and_an_existing_log_needs_resume(self):
        cfg = spsa.load_config(config())
        run = self.temp() / "r"
        self.drive(cfg, run, sim_play(fail=(2, 1)))
        with self.assertRaisesRegex(spsa.ConfigError, "--resume"):
            self.drive(cfg, run, sim_play())
        with self.assertRaisesRegex(spsa.ConfigError, "differs from the run"):
            self.drive(spsa.load_config(config(seed=99)), run, sim_play(), resume=True)

    def test_a_damaged_log_is_refused(self):
        cfg = spsa.load_config(config())
        run = self.temp() / "r"
        self.drive(cfg, run, sim_play(fail=(2, 1)))
        path = run / spsa.LOG_NAME
        lines = path.read_text(encoding="utf-8").splitlines()
        path.write_text("\n".join(lines[:2] + lines[3:]) + "\n", encoding="utf-8")  # a record is missing
        with self.assertRaisesRegex(spsa.ConfigError, "seq"):
            self.drive(cfg, run, sim_play(), resume=True)

    def test_a_finished_run_resumes_to_a_no_op(self):
        cfg = spsa.load_config(config())
        run = self.temp() / "r"
        self.drive(cfg, run, sim_play())
        before = (run / spsa.LOG_NAME).read_text(encoding="utf-8")
        self.assertEqual(0, self.drive(cfg, run, sim_play(), resume=True))
        self.assertEqual(before, (run / spsa.LOG_NAME).read_text(encoding="utf-8"))

    def test_a_second_loop_cannot_hold_the_same_log(self):
        run = self.temp() / "r"
        run.mkdir()
        first = spsa.lock(run / spsa.LOG_NAME)
        try:
            with self.assertRaisesRegex(spsa.ConfigError, "another process"):
                spsa.lock(run / spsa.LOG_NAME)
        finally:
            first.close()

    def test_the_simulated_loop_recovers_a_planted_defect_on_every_pre_chosen_seed(self):
        """The loop with the settings of the comparison, 2,000 games as in the #410 cap, on the simulated model of this file
        (a 190 Elo defect on one parameter). The twenty seeds were fixed before the run and every one must recover half."""
        defect = {"ATK_A": 17}
        failures = []
        for seed in range(1, 21):
            cfg = spsa.load_config(config(seed=seed, budget_games=2000, start=defect))
            run = self.temp() / "r"
            self.assertEqual(0, self.drive(cfg, run, sim_play()))
            end = records(run)[-1]
            start_elo = sim.true_elo(MODEL, {**MODEL["production"], **defect})
            final_elo = sim.true_elo(MODEL, end["final_values"])
            if final_elo - start_elo < 0.5 * -start_elo:
                failures.append((seed, round(start_elo), round(final_elo)))
        self.assertEqual([], failures)
        self.assertLess(start_elo, -100)


def fake_executable(path, body):
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


class Bench:
    """A temp directory with a jar, a book, a fake java and a fake cutechess that run tools/tests/sim_cutechess.py."""

    def __init__(self, test, model=MODEL, engine_mode="ok"):
        self.dir = Path(tempfile.mkdtemp(prefix="spsa-bench-")).resolve()
        test.addCleanup(shutil.rmtree, self.dir, True)
        self.jar = self.dir / "vex.jar"
        self.jar.write_bytes(b"engine jar")
        self.book = self.dir / "book.epd"
        self.book.write_text("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -\n")
        (self.dir / "jdk" / "bin").mkdir(parents=True)
        sim_file = TESTS / "sim_cutechess.py"
        fake_executable(self.dir / "jdk" / "bin" / "java", f'exec "{sys.executable}" "{sim_file}" --sim-engine "$@"')
        self.cutechess = fake_executable(self.dir / "cutechess-cli", f'exec "{sys.executable}" "{sim_file}" "$@"')
        self.env = {"JAVA": str(self.dir / "jdk"), "CUTECHESS": str(self.cutechess), "SIM_MODEL": json.dumps(model),
                    "SIM_ENGINE": engine_mode}
        self.config = self.dir / "config.json"

    def write_config(self, **over):
        self.config.write_text(json.dumps(config(**over)), encoding="utf-8")

    def argv(self, command, run, *extra):
        return [command, "--config", str(self.config), "--jar", str(self.jar), "--openings-file", str(self.book),
                "--run-dir", str(run), *extra]

    def main(self, argv, **env):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {**self.env, **env}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = spsa.main(argv)
        return code, out.getvalue(), err.getvalue()


class LauncherParameterFiles(unittest.TestCase):
    def test_the_override_files_follow_the_jar_of_their_own_side_and_nothing_else_changes(self):
        plain = fcm.build_arguments("java", "/w/a.jar", "/w/b.jar", "5+0.05", 64, 2, 1, [], [], "/w/m.pgn", "/w/b.epd", "random", 7)
        withf = fcm.build_arguments("java", "/w/a.jar", "/w/b.jar", "5+0.05", 64, 2, 1, [], [], "/w/m.pgn", "/w/b.epd", "random", 7,
                                    "/w/plus.txt", "/w/minus.txt")
        self.assertEqual(plain, [t for t in withf if t not in ("arg=--param-overrides", "arg=/w/plus.txt", "arg=/w/minus.txt")])
        i = withf.index("arg=/w/a.jar")
        self.assertEqual(["arg=--param-overrides", "arg=/w/plus.txt", "proto=uci"], withf[i + 1:i + 4])
        j = withf.index("arg=/w/b.jar")
        self.assertEqual(["arg=--param-overrides", "arg=/w/minus.txt", "proto=uci"], withf[j + 1:j + 4])

    def test_the_same_jar_on_both_sides_still_puts_each_file_on_its_own_side(self):
        args = fcm.build_arguments("java", "/w/a.jar", "/w/a.jar", "5+0.05", 64, 2, 1, [], [], "/w/m.pgn", "/w/b.epd", "random", 7,
                                   "/w/plus.txt", "/w/minus.txt")
        first, second = (args[s.start:s.stop] for s in fcm.engine_segments(args))
        self.assertIn("arg=/w/plus.txt", first)
        self.assertNotIn("arg=/w/minus.txt", first)
        self.assertIn("arg=/w/minus.txt", second)

    def test_a_relative_override_path_reaches_the_engine_as_an_absolute_one(self):
        # Cute Chess starts the engine in its own working directory: a relative path failed the first real null match
        args = fcm.build_arguments("java", "/w/a.jar", "/w/a.jar", "5+0.05", 64, 2, 1, [], [], "/w/m.pgn", "/w/b.epd", "random", 7,
                                   "run/plus.txt", None)
        self.assertIn("arg=" + os.path.abspath("run/plus.txt"), args)
        self.assertNotIn("arg=run/plus.txt", args)

    def check(self, mode, overrides, options=()):
        bench = Bench(self, engine_mode=mode)
        f = bench.dir / "o.txt"
        f.write_text(overrides, encoding="utf-8")
        args = fcm.build_arguments(str(bench.dir / "jdk" / "bin" / "java"), str(bench.jar), str(bench.jar), "5+0.05", 4, 1, 1, options, [],
                                   "m.pgn", None, "random", 1, str(f), None)
        with mock.patch.dict(os.environ, bench.env):
            return fcm.verify_param_overrides(args, {0: str(f)})

    def test_an_engine_that_echoes_the_file_passes(self):
        record = self.check("ok", "ATK_A=12\nATK_B=19\n")
        self.assertEqual({"ATK_A": 12, "ATK_B": 19}, record["new"]["applied"])

    def test_an_unknown_key_that_the_engine_rejects_is_refused(self):
        with self.assertRaisesRegex(fcm.LauncherError, "exited with 2"):
            self.check("ok", "NOT_A_KEY=3\n")

    def test_an_engine_without_the_option_prints_no_echo_and_is_refused(self):
        with self.assertRaisesRegex(fcm.LauncherError, "did not echo"):
            self.check("ignore", "ATK_A=12\n")

    def test_a_parameter_the_engine_accepts_but_ignores_is_refused(self):
        with self.assertRaisesRegex(fcm.LauncherError, "ignores a parameter"):
            self.check("warn", "ATK_A=12\n")

    def test_evaluation_parameters_need_a_side_that_plays_classical(self):
        for options in ([], ["EvalType=NNUE"]):
            with self.subTest(options=options), self.assertRaisesRegex(fcm.LauncherError, "only Classical reads"):
                self.check("evaluation", "ATK_A=12\n", options)
        self.assertEqual({"ATK_A": 12}, self.check("evaluation", "ATK_A=12\n", ["EvalType=Classical"])["new"]["applied"])

    def test_an_echo_that_differs_from_the_file_is_refused(self):
        bench = Bench(self)
        fake_executable(bench.dir / "jdk" / "bin" / "java",
                        'echo "info string param-overrides applied: {ATK_A=1}" >&2\ncat > /dev/null')
        f = bench.dir / "o.txt"
        f.write_text("ATK_A=12\n", encoding="utf-8")
        args = fcm.build_arguments(str(bench.dir / "jdk" / "bin" / "java"), str(bench.jar), str(bench.jar), "5+0.05", 4, 1, 1, [], [],
                                   "m.pgn", None, "random", 1, str(f), None)
        with self.assertRaisesRegex(fcm.LauncherError, "applied"):
            fcm.verify_param_overrides(args, {0: str(f)})

    @unittest.skipUnless(os.environ.get("VEX_ENGINE_JAR"), "set VEX_ENGINE_JAR to a built engine-uci jar to check the echo against the real engine")
    def test_the_real_engine_echoes_rejects_and_warns_as_the_check_expects(self):
        jar, folder = os.environ["VEX_ENGINE_JAR"], Path(tempfile.mkdtemp(prefix="spsa-echo-"))
        self.addCleanup(shutil.rmtree, folder, True)
        f = folder / "o.txt"

        def trial(text, options=("EvalType=Classical",)):
            f.write_text(text, encoding="utf-8")
            args = fcm.build_arguments("java", jar, jar, "5+0.05", 4, 1, 1, options, [], "m.pgn", None, "random", 1, str(f), None)
            return fcm.verify_param_overrides(args, {0: str(f)})

        self.assertEqual({"ATK_WEIGHT_KNIGHT": 7, "TEMPO": 18}, trial("ATK_WEIGHT_KNIGHT=7\nTEMPO=18\n")["new"]["applied"])
        for text, message in (("NOT_A_KEY=1\n", "exited with 2"), ("ATK_WEIGHT_KNIGHT=99999\n", "exited with 2"),
                              ("CONTEMPT_VALUE=5\n", "ignores a parameter")):
            with self.assertRaisesRegex(fcm.LauncherError, message):
                trial(text)
        with self.assertRaisesRegex(fcm.LauncherError, "only Classical reads"):
            trial("TEMPO=18\n", [])
        self.assertEqual({"RFP_MARGIN": 90}, trial("RFP_MARGIN=90\n", [])["new"]["applied"])

    def test_the_launcher_plays_nothing_when_the_check_fails(self):
        bench = Bench(self, engine_mode="ignore")
        plus = bench.dir / "plus.txt"
        plus.write_text("ATK_A=12\n", encoding="utf-8")
        marker = bench.dir / "played"
        fake_executable(bench.cutechess, f'case "$*" in *-games*) touch "{marker}";; esac\nexit 0')  # --version is not a match
        argv = ["--new", str(bench.jar), "--old", str(bench.jar), "--games", "4", "--seed", "1", "--openings-file", str(bench.book),
                "--log-path", str(bench.dir / "m.log"), "--pgn-path", str(bench.dir / "m.pgn"),
                "--provenance-path", str(bench.dir / "p.json"), "--new-param-overrides", str(plus)]
        with mock.patch.dict(os.environ, bench.env), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(1, fcm.main(argv))
        self.assertFalse(marker.exists())


class EndToEnd(unittest.TestCase):
    """The loop through the real launcher, the real validation and the simulated Cute Chess and engine."""

    def test_a_short_run_records_the_provenance_and_plays_paired_openings(self):
        bench = Bench(self)
        bench.write_config(budget_games=192, games_per_iteration=32)
        run = bench.dir / "run"
        code, out, err = bench.main(bench.argv("run", run))
        self.assertEqual(0, code, err)
        recs = records(run)
        self.assertEqual(6, len([r for r in recs if r["event"] == "iteration_end"]))
        self.assertTrue(all(r["pairs"] == 16 for r in recs if r["event"] == "iteration_end"))
        prov = json.loads((run / "iter-0001-attempt-1" / "provenance.json").read_text(encoding="utf-8"))
        self.assertEqual({"new", "old"}, set(prov["param_overrides"]))
        self.assertEqual(prov["engines"]["new"]["sha256"], prov["engines"]["old"]["sha256"])
        self.assertEqual({"ATK_A", "ATK_B", "ATK_C"}, set(prov["param_overrides_echo"]["new"]["applied"]))
        self.assertTrue(prov["param_overrides_unchanged_after_run"])
        self.assertNotIn("postprocess", prov)  # a loop iteration skips the light PGN pass
        self.assertEqual("COMPLETE_CAP", prov["completion"]["state"])
        plus = (run / "iter-0001-attempt-1" / "plus.txt").read_text(encoding="utf-8")
        self.assertEqual(recs[1]["plus_values"], {k: int(v) for k, v in (l.split("=") for l in plus.split())})

    def test_an_abandoned_game_discards_the_iteration_and_a_resume_replays_it_in_a_new_folder(self):
        bench = Bench(self)
        bench.write_config(budget_games=192, games_per_iteration=32)
        run = bench.dir / "run"
        cfg = spsa.load_config(config(budget_games=192, games_per_iteration=32))
        seed3 = spsa.plan_iteration(cfg, 1, cfg.theta_of(cfg.start))["match_seed"]
        code, out, err = bench.main(bench.argv("run", run), SIM_BREAK=f"{seed3}:abandon")
        self.assertEqual(spsa.STOPPED_ON_DISCARD, code, err)
        self.assertEqual("iteration_discarded", records(run)[-1]["event"])
        self.assertTrue((run / "iter-0001-attempt-1" / "match.log").is_file())
        code, out, err = bench.main(bench.argv("run", run, "--resume"))
        self.assertEqual(0, code, err)
        self.assertTrue((run / "iter-0001-attempt-2" / "match.log").is_file())
        self.assertTrue((run / "iter-0001-attempt-1" / "match.log").is_file())  # the evidence of the discard stays
        end = records(run)[-1]
        self.assertEqual((5 * 32, 32, 0), (end["games_counted"], end["games_discarded"], end["games_unspent"]))
        self.assertFalse(end["complete"])

    def test_a_crash_a_short_log_and_an_engine_that_ignores_the_file_each_discard_or_refuse(self):
        for mode in ("crash", "short"):
            bench = Bench(self)
            bench.write_config(budget_games=64, games_per_iteration=32)
            cfg = spsa.load_config(config(budget_games=64, games_per_iteration=32))
            seed1 = spsa.plan_iteration(cfg, 1, cfg.theta_of(cfg.start))["match_seed"]
            code, _, _ = bench.main(bench.argv("run", bench.dir / "run"), SIM_BREAK=f"{seed1}:{mode}")
            self.assertEqual(spsa.STOPPED_ON_DISCARD, code, mode)
            self.assertEqual(0, spsa.read_state(records(bench.dir / "run")).counted, mode)
        # An engine that ignores the file is caught by the range preflight, before any log record or game exists.
        bench = Bench(self, engine_mode="ignore")
        bench.write_config(budget_games=64, games_per_iteration=32)
        code, _, err = bench.main(bench.argv("run", bench.dir / "run"))
        self.assertEqual(1, code)
        self.assertIn("did not echo", err)
        self.assertFalse((bench.dir / "run" / spsa.LOG_NAME).exists())
        self.assertEqual([], list((bench.dir / "run").glob("iter-*")))
        # The same engine reaches the per-iteration check when the preflight is not asked for (the loop's own guard).
        cfg = spsa.load_config(config(budget_games=64, games_per_iteration=32))
        run = bench.dir / "run2"
        with mock.patch.dict(os.environ, bench.env), contextlib.redirect_stdout(io.StringIO()):
            code = spsa.run_loop(cfg, run, spsa.fixed_count_player(cfg, str(bench.jar), str(bench.book), run), str(bench.jar), str(bench.book), False)
        self.assertEqual(spsa.STOPPED_ON_DISCARD, code)
        self.assertIn("did not echo", records(run)[-1]["reason"])
        self.assertEqual(0, spsa.read_state(records(run)).counted)

    def seed_of(self, k=1, **over):
        cfg = spsa.load_config(config(budget_games=192, games_per_iteration=32, **over))
        return spsa.plan_iteration(cfg, k, cfg.theta_of(cfg.start))["match_seed"]

    def test_one_time_forfeit_is_counted_and_two_or_an_illegal_move_discard_the_iteration(self):
        bench = Bench(self)
        bench.write_config(budget_games=192, games_per_iteration=32)
        code, _, err = bench.main(bench.argv("run", bench.dir / "one"), SIM_BREAK=f"{self.seed_of()}:forfeit")
        self.assertEqual(0, code, err)
        ends = [r for r in records(bench.dir / "one") if r["event"] == "iteration_end"]
        self.assertEqual((6, 1, 0), (len(ends), ends[0]["time_forfeits"], ends[0]["illegal_moves"]))
        for mode, text in (("forfeit2", "2 time forfeit"), ("illegal", "1 illegal move")):
            bench = Bench(self)
            bench.write_config(budget_games=192, games_per_iteration=32)
            run = bench.dir / "run"
            code, _, err = bench.main(bench.argv("run", run), SIM_BREAK=f"{self.seed_of()}:{mode}")
            self.assertEqual(spsa.STOPPED_ON_DISCARD, code, (mode, err))
            last = records(run)[-1]
            self.assertEqual("iteration_discarded", last["event"], mode)
            self.assertIn(text, last["reason"])
            state = spsa.read_state(records(run))
            self.assertEqual((0, 32), (state.counted, state.discarded), mode)
            self.assertTrue((run / "iter-0001-attempt-1" / "match.log").is_file())   # the evidence stays

    def test_an_opening_without_its_colour_reversed_twin_is_refused(self):
        bench = Bench(self)
        bench.write_config(budget_games=192, games_per_iteration=32)
        run = bench.dir / "run"
        code, _, err = bench.main(bench.argv("run", run), SIM_BREAK=f"{self.seed_of()}:orphan")
        self.assertEqual(spsa.STOPPED_ON_DISCARD, code, err)
        last = records(run)[-1]
        self.assertEqual("iteration_discarded", last["event"])
        self.assertEqual(0, spsa.read_state(records(run)).counted)
        self.assertIn("INTERRUPTED", last["reason"])   # the launcher's own validation refuses the orphan first

    def test_the_loops_own_pairing_guard_refuses_a_verdict_with_missing_pairs_even_when_everything_else_passes(self):
        # match_validation and from_validated already refuse an orphan opening, so end to end the loop's guard is never the
        # first to fire. Here the launcher "succeeds" and the verdict is a complete, normal one with the right score but with
        # one opening pair missing, which only the guard in fixed_count_player can see. Without it the iteration would count.
        cfg = spsa.load_config(config(budget_games=64, games_per_iteration=32))
        run = Path(tempfile.mkdtemp(prefix="spsa-guard-")).resolve()
        self.addCleanup(shutil.rmtree, run, True)
        play = spsa.fixed_count_player(cfg, "vex.jar", "book.epd", run)
        done = mock.Mock(returncode=0, stdout="", stderr="")
        for pairs, orphans in ((15, 0), (16, 2)):
            verdict = spsa.mv.RunVerdict(spsa.mv.COMPLETE_CAP, games=32, complete_pairs=pairs, orphan_openings=orphans,
                                         score=("NEW", 12, 10, 10), closed=True)
            with mock.patch.object(spsa.subprocess, "run", return_value=done), \
                    mock.patch.object(spsa.mv, "classify_files", return_value=verdict):
                with self.assertRaisesRegex(spsa.MatchInvalid, "complete opening pairs"):
                    play(run / f"iter-0001-attempt-{pairs}", PLUS, MINUS, 32, 5)
        good = spsa.mv.RunVerdict(spsa.mv.COMPLETE_CAP, games=32, complete_pairs=16, orphan_openings=0, score=("NEW", 12, 10, 10), closed=True)
        (run / "iter-0001-attempt-9").mkdir()
        (run / "iter-0001-attempt-9" / "match.log").write_text("", encoding="utf-8")
        with mock.patch.object(spsa.subprocess, "run", return_value=done), mock.patch.object(spsa.mv, "classify_files", return_value=good):
            out = play(run / "iter-0001-attempt-9", PLUS, MINUS, 32, 5)
        self.assertEqual((12, 10, 10, 16), (out.wins, out.losses, out.draws, out.pairs))

    def test_a_range_the_engine_does_not_accept_fails_before_the_first_game_and_an_accepted_one_passes(self):
        narrow = {**MODEL, "range": {"ATK_A": [2, 18], "ATK_B": [10, 30], "ATK_C": [-1, 11]}}   # exactly production -/+ radius
        bench = Bench(self, model=narrow)
        bench.write_config(budget_games=64, games_per_iteration=32)
        code, _, err = bench.main(bench.argv("run", bench.dir / "ok"))
        self.assertEqual(0, code, err)
        self.assertEqual(1, len(list((bench.dir / "ok").glob("preflight-*"))))
        tight = {**MODEL, "range": {"ATK_A": [2, 18], "ATK_B": [10, 30], "ATK_C": [0, 11]}}   # production - radius = -1 is below 0
        bench = Bench(self, model=tight)
        bench.write_config(budget_games=64, games_per_iteration=32)
        code, _, err = bench.main(bench.argv("run", bench.dir / "bad"))
        self.assertEqual(1, code)
        self.assertIn("does not accept the configured parameter range", err)
        self.assertIn("ATK_C", err)
        self.assertFalse((bench.dir / "bad" / spsa.LOG_NAME).exists())
        self.assertEqual([], list((bench.dir / "bad").glob("iter-*")))

    def test_the_summary_reports_the_budget_identity(self):
        bench = Bench(self)
        bench.write_config(budget_games=96, games_per_iteration=32)
        bench.main(bench.argv("run", bench.dir / "run"))
        code, out, _ = bench.main(["summary", "--run-dir", str(bench.dir / "run")])
        self.assertIn("games counted 96, discarded 0", out)
        self.assertIn("unspent 0", out)


class OfflineQualification(unittest.TestCase):
    """The #437 acceptance rules applied to simulated matches at the pre-registered sizes. The matches are generated, so a
    pass shows that the loop's path produces logs the harness reads and that the rules accept a correct loop. It is not
    evidence about the engine and does not satisfy #410."""

    def harness(self, *argv):
        done = subprocess.run([sys.executable, "-I", str(ROOT / "tools/tuning_qualification.py"), *argv], capture_output=True, text=True)
        return done.returncode, done.stdout

    def test_the_null_match_goes_through_the_loops_own_path_with_one_shared_file(self):
        bench = Bench(self)
        bench.write_config()
        code, out, err = bench.main(bench.argv("match", bench.dir / "run", "--label", "null", "--games", "1000", "--seed", "20261201",
                                               "--new", "production", "--old", "production"))
        self.assertEqual(0, code, err)
        folder = bench.dir / "run" / "null"
        self.assertFalse((folder / "minus.txt").exists())  # one file for both sides
        prov = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
        self.assertEqual(prov["param_overrides"]["new"], prov["param_overrides"]["old"])
        self.assertIn("postprocess", prov)  # the evidence matches keep the light PGN pass
        arguments = json.loads((folder / "arguments.json").read_text(encoding="utf-8"))["Arguments"]
        first, second = (arguments[s.start:s.stop] for s in fcm.engine_segments(arguments))
        self.assertEqual([], tq.engine_args_differences(first, second))
        self.assertEqual(1, arguments.count(f"arg={folder / 'plus.txt'}") // 2)  # the one shared file, named once per side
        rc, text = self.harness("null", "--log", str(folder / "match.log"), "--pgn", str(folder / "match.pgn"), "--candidate", "NEW")
        self.assertEqual(0, rc, text)
        self.assertTrue(text.startswith("PASS"))

    def test_a_match_that_is_not_a_null_match_is_not_run_as_one(self):
        bench = Bench(self)
        bench.write_config()
        code, _, err = bench.main(bench.argv("match", bench.dir / "run", "--label", "m", "--games", "10", "--seed", "1",
                                             "--new", "production", "--old", "start"))
        self.assertEqual(0, code, err)
        self.assertTrue((bench.dir / "run" / "m" / "minus.txt").is_file())
        code, _, err = bench.main(bench.argv("match", bench.dir / "run", "--label", "m", "--games", "10", "--seed", "1",
                                             "--new", "production", "--old", "start"))
        self.assertEqual(1, code)
        self.assertIn("never overwritten", err)

    def test_the_planted_defect_run_end_to_end_with_the_fixed_sizes(self):
        bench = Bench(self)
        defect = {"ATK_A": 17}
        bench.write_config(budget_games=2000, games_per_iteration=64, start=defect, seed=20261202)
        run = bench.dir / "run"
        code, _, err = bench.main(bench.argv("match", run, "--label", "confirm", "--games", "100", "--seed", "31",
                                             "--new", "start", "--old", "production"))
        self.assertEqual(0, code, err)
        code, _, err = bench.main(bench.argv("run", run))
        self.assertEqual(0, code, err)
        code, _, err = bench.main(bench.argv("match", run, "--label", "end", "--games", "400", "--seed", "32",
                                             "--new", "final", "--old", "production"))
        self.assertEqual(0, code, err)
        rc, text = self.harness("planted", "--confirm-log", str(run / "confirm" / "match.log"), "--confirm-pgn", str(run / "confirm" / "match.pgn"),
                                "--end-log", str(run / "end" / "match.log"), "--end-pgn", str(run / "end" / "match.pgn"),
                                "--confirm-candidate", "NEW", "--end-candidate", "NEW")
        self.assertEqual(0, rc, text)
        end = records(run)[-1]
        self.assertEqual((1984, 0, 16), (end["games_counted"], end["games_discarded"], end["games_unspent"]))  # 31 of 31 iterations


if __name__ == "__main__":
    unittest.main()

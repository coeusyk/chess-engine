import contextlib
import io
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import ci_gate  # noqa: E402

HEAD, BASE = "a" * 40, "b" * 40


def run(name, status="completed", conclusion="success"):
    return {"name": name, "status": status, "conclusion": conclusion}


def gate(answers, commits=(HEAD, BASE)):
    def ask(commit):
        answer = answers[commit]
        if isinstance(answer, Exception):
            raise answer
        return answer
    with mock.patch.object(ci_gate, "check_runs", ask), contextlib.redirect_stdout(io.StringIO()) as out:
        return ci_gate.main(list(commits)), out.getvalue()


class CiGate(unittest.TestCase):
    def test_passes_only_when_every_check_of_both_commits_has_passed(self):
        self.assertEqual(0, gate({HEAD: [run("build"), run("docs", conclusion="skipped")], BASE: [run("build")]})[0])

    def test_refuses_a_check_that_still_runs(self):
        # The screen of #609 was started in this state on 2026-12-29.
        code, out = gate({HEAD: [run("build", "in_progress", None)], BASE: [run("build")]})
        self.assertEqual(1, code)
        self.assertIn("build: in_progress", out)

    def test_refuses_a_failed_or_cancelled_check(self):
        for conclusion in ("failure", "cancelled", "timed_out", "action_required"):
            self.assertEqual(1, gate({HEAD: [run("build")], BASE: [run("other"), run("build", conclusion=conclusion)]})[0], conclusion)

    def test_refuses_a_commit_without_checks(self):
        self.assertEqual(1, gate({HEAD: [run("build")], BASE: []})[0])

    def test_refuses_when_github_cannot_be_asked(self):
        for error in (RuntimeError("HTTP 404"), OSError("no gh")):
            self.assertEqual(1, gate({HEAD: error, BASE: [run("build")]})[0])

    def test_refuses_a_short_sha_and_an_empty_call(self):
        self.assertEqual(1, gate({}, ["abc123"])[0])
        self.assertEqual(1, gate({}, [])[0])


if __name__ == "__main__":
    unittest.main()

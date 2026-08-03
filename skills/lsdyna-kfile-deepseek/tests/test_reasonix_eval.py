import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))
import reasonix_eval as runner  # noqa: E402


class ReasonixRunnerTests(unittest.TestCase):
    def test_command_construction_is_explicit(self):
        command = runner.build_command(
            "reasonix.exe", "deepseek/deepseek-v4-pro", "delivery", "high", 30,
            Path("C:/case"), "prompt body",
        )
        self.assertEqual(command[:4], ["reasonix.exe", "run", "--auto", "--model"])
        self.assertIn("--output-format", command)
        self.assertEqual(command[-1], "prompt body")

    def test_environment_manifest_contains_no_values(self):
        result = runner.redacted_environment({"REASONIX_API_KEY": "secret", "PATH": "x"})
        self.assertEqual(result["keys"], ["PATH", "REASONIX_API_KEY"])
        self.assertNotIn("secret", json.dumps(result))
        self.assertTrue(result["values_redacted"])

    def test_noisy_result_json_is_parsed(self):
        value = runner._parse_result("progress\n{\"turns\": 4, \"isError\": false}\n")
        self.assertEqual(value["turns"], 4)

    def test_nonzero_cli_and_logs_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            case = root / "case"
            skill = root / "skill"
            workspace = root / "workspace"
            output = root / "output"
            case.mkdir()
            skill.mkdir()
            (case / "prompt.txt").write_text("do task", encoding="utf-8")
            (skill / "SKILL.md").write_text("name: test", encoding="utf-8")
            completed = __import__("subprocess").CompletedProcess(
                args=["reasonix"], returncode=3, stdout='{"turns": 2}', stderr="secret stderr",
            )
            with patch.object(runner.subprocess, "run", return_value=completed):
                summary = runner.run_case(
                    cli="reasonix.exe", case=case, workspace=workspace, skill_root=skill,
                    output=output,
                )
            self.assertEqual(summary["exit_code"], 3)
            self.assertTrue(summary["is_error"])
            self.assertTrue((output / "stdout.log").is_file())
            self.assertEqual((output / "stderr.log").read_text(encoding="utf-8"), "secret stderr")
            manifest = (output / "command.json").read_text(encoding="utf-8")
            self.assertNotIn("secret stderr", manifest)
            self.assertTrue((workspace / ".reasonix" / "skills" / runner.SKILL_NAME / "SKILL.md").is_file())

    def test_nested_artifact_root_and_cli_status_are_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            workspace = Path(temp) / "workspace"
            nested = workspace / "case"
            nested.mkdir(parents=True)
            (nested / "spec.json").write_text("{}", encoding="utf-8")
            (nested / "baseline.json").write_text("{}", encoding="utf-8")
            (nested / "deck_plan.json").write_text(
                json.dumps({"m2_blocked_reason": "evidence unavailable"}), encoding="utf-8"
            )
            (nested / "l0.json").write_text(json.dumps({"verdict": "PASS"}), encoding="utf-8")
            (nested / "l1_report.json").write_text(json.dumps({"verdict": "PASS"}), encoding="utf-8")
            root = runner._discover_artifact_root(workspace)
            self.assertEqual(root.resolve(), nested.resolve())
            verdict = runner._artifact_verdict(
                root, {"verdict": "PASS"}, {"verdict": "PASS"}, None, False
            )
            self.assertEqual(verdict, "BLOCKED")

    def test_artifact_root_prefers_real_phase_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            workspace = Path(temp) / "workspace"
            workspace.mkdir()
            (workspace / "l0.json").write_text(json.dumps({"verdict": "MISSING"}), encoding="utf-8")
            nested = workspace / "repair_case"
            nested.mkdir()
            (nested / "main.k").write_text("*KEYWORD\n*END\n", encoding="utf-8")
            (nested / "deck_plan.json").write_text(json.dumps({"state": "PLAN_LOCK"}), encoding="utf-8")
            (nested / "l0.json").write_text(json.dumps({"verdict": "PASS"}), encoding="utf-8")
            (nested / "l1_report.json").write_text(json.dumps({"verdict": "PASS"}), encoding="utf-8")
            (nested / "report.json").write_text(json.dumps({"verdict": "PASS"}), encoding="utf-8")
            self.assertEqual(runner._discover_artifact_root(workspace).resolve(), nested.resolve())


if __name__ == "__main__":
    unittest.main()

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))
import validate_deepseek_artifacts as validator  # noqa: E402


class DeepSeekContractTests(unittest.TestCase):
    def write_json(self, root: Path, name: str, value: dict) -> None:
        (root / name).write_text(json.dumps(value), encoding="utf-8")

    def base(self, root: Path, history: list[str] | None = None) -> None:
        history = history or ["INTAKE", "SPEC_LOCK", "BASELINE_LOCK", "PLAN_LOCK", "GENERATE"]
        self.write_json(root, ".deepseek_state.json", {"state": history[-1], "history": history})
        self.write_json(root, "spec.json", {
            "schema_version": 1, "state": "SPEC_LOCK", "route": "template",
            "units": "mm-ton-s", "task": "test", "deliverables": [], "assumptions": [],
        })
        self.write_json(root, "baseline.json", {
            "schema_version": 1, "state": "BASELINE_LOCK",
            "template_applicability": "drop", "errors_precheck": [],
        })
        self.write_json(root, "deck_plan.json", {
            "schema_version": 1, "state": "PLAN_LOCK", "main_deck": "main.k",
            "includes": [], "commands": {}, "gates": [],
        })
        (root / "main.k").write_text("*KEYWORD\n*END\n", encoding="ascii")

    def test_missing_required_phase_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            result = validator.validate("SPEC_LOCK", root)
            self.assertFalse(result["valid"])
            self.assertTrue(any("spec.json" in error for error in result["errors"]))

    def test_invalid_phase_transition_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.base(root, ["INTAKE", "L2"])
            self.write_json(root, ".deepseek_state.json", {"state": "L2", "history": ["INTAKE", "L2"]})
            self.write_json(root, "report.json", {"verdict": "PASS", "termination": "normal"})
            result = validator.validate("L2", root)
            self.assertFalse(result["valid"])
            self.assertTrue(any("invalid phase transition" in error for error in result["errors"]))

    def test_missing_report_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            history = ["INTAKE", "SPEC_LOCK", "BASELINE_LOCK", "PLAN_LOCK", "GENERATE", "L0", "L1", "L2", "REPORT"]
            self.base(root, history[:-1])
            self.write_json(root, ".deepseek_state.json", {"state": "REPORT", "history": history})
            result = validator.validate("REPORT", root)
            self.assertFalse(result["valid"])
            self.assertTrue(any("final_delivery_report" in error for error in result["errors"]))

    def test_valid_minimal_report_artifacts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            history = ["INTAKE", "SPEC_LOCK", "BASELINE_LOCK", "PLAN_LOCK", "GENERATE", "L0", "L1", "L2", "REPORT"]
            self.base(root, history[:-4])
            self.write_json(root, ".deepseek_state.json", {"state": "REPORT", "history": history})
            self.write_json(root, "l0.json", {"errors": [], "warnings": [], "verdict": "PASS"})
            self.write_json(root, "l1_report.json", {"verdict": "PASS", "termination": "normal"})
            self.write_json(root, "report.json", {"verdict": "PASS", "termination": "normal"})
            (root / "final_delivery_report.md").write_text("PASS evidence", encoding="utf-8")
            result = validator.validate("REPORT", root)
            self.assertTrue(result["valid"], result)

    def test_original_skill_hash_can_be_recorded(self):
        original = Path(__file__).resolve().parents[2] / "lsdyna-kfile" / "SKILL.md"
        digest = hashlib.sha256(original.read_bytes()).hexdigest()
        self.assertEqual(len(digest), 64)

    def test_skill_documents_executable_academic_search_setup(self):
        skill_text = (Path(__file__).resolve().parents[1] / "SKILL.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("setup_academic_mcp.py", skill_text)
        self.assertIn("academic-search", skill_text)
        self.assertIn("search_papers", skill_text)
        self.assertIn("vendor/academic-search-mcp", skill_text)


if __name__ == "__main__":
    unittest.main()

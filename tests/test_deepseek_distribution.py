import hashlib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DeepSeekDistributionTests(unittest.TestCase):
    def test_reasonix_distribution_assets_exist(self):
        required = [
            ROOT / "install-reasonix-deepseek.ps1",
            ROOT / "install-reasonix-deepseek.sh",
            ROOT / "docs" / "relation-to-k-agent.md",
            ROOT / "docs" / "deepseek-adaptation.md",
            ROOT / "docs" / "reasonix-deployment.md",
            ROOT / "config" / "deepseek.reasonix.example.toml",
            ROOT / "skills" / "lsdyna-kfile-deepseek" / "SKILL.md",
        ]
        for path in required:
            self.assertTrue(path.is_file(), str(path))

    def test_installers_register_reasonix_without_replacing_existing_mcp(self):
        powershell = (ROOT / "install-reasonix-deepseek.ps1").read_text(encoding="utf-8")
        shell = (ROOT / "install-reasonix-deepseek.sh").read_text(encoding="utf-8")
        for text in (powershell, shell):
            self.assertIn("setup_academic_mcp.py", text)
            self.assertIn("--client", text)
            self.assertIn("reasonix", text.lower())
            self.assertIn("academic-search", text)
        self.assertIn("DEEPSEEK_API_KEY", powershell)
        self.assertIn("DEEPSEEK_API_KEY", shell)

    def test_docs_explain_upstream_boundary_and_deepseek_contract(self):
        relation = (ROOT / "docs" / "relation-to-k-agent.md").read_text(encoding="utf-8")
        adaptation = (ROOT / "docs" / "deepseek-adaptation.md").read_text(encoding="utf-8")
        self.assertIn("独立发行版", relation)
        self.assertIn("lsdyna-kfile-deepseek", relation)
        self.assertIn("deepseek/deepseek-v4-pro", adaptation)
        self.assertIn("DEEPSEEK_API_KEY", adaptation)
        self.assertIn("稳定上下文前缀", adaptation)

    def test_no_real_api_key_is_present(self):
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            self.assertNotRegex(text, r"sk-[A-Za-z0-9]{20,}")

    def test_original_skill_is_present_for_compatibility(self):
        original = ROOT / "skills" / "lsdyna-kfile" / "SKILL.md"
        deepseek = ROOT / "skills" / "lsdyna-kfile-deepseek" / "SKILL.md"
        self.assertTrue(original.is_file())
        self.assertTrue(deepseek.is_file())
        self.assertNotEqual(
            hashlib.sha256(original.read_bytes()).hexdigest(),
            hashlib.sha256(deepseek.read_bytes()).hexdigest(),
        )


if __name__ == "__main__":
    unittest.main()

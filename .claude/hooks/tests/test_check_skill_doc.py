#!/usr/bin/env python3
"""Regression tests for check-skill-doc.py reference-path checks.

Run with: python3 .claude/hooks/tests/test_check_skill_doc.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "check-skill-doc.py"

SKILL_MD = """# demo

정상 참조: `references/guide.md`, 실행: `scripts/run.py --json`.
옮긴 참조: `references/old-guide.md`
다른 스킬: `other-skill` → `references/shared.md`
자리표시자: `references/{name}.md`, `scripts/*.py`, `scripts/old.py*`, 밖으로: `references/../../x.md`

```bash
python3 references/old-guide.md `scripts/gone.py`
```
"""


class SkillRefTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        skills = self.root / ".claude" / "skills"
        demo = skills / "demo"
        (demo / "references").mkdir(parents=True)
        (demo / "scripts").mkdir()
        (demo / "references" / "guide.md").write_text("# guide\n", encoding="utf-8")
        (demo / "scripts" / "run.py").write_text("print(1)\n", encoding="utf-8")
        (skills / "other-skill" / "references").mkdir(parents=True)
        (skills / "other-skill" / "references" / "shared.md").write_text("# s\n", encoding="utf-8")
        self.skill_md = demo / "SKILL.md"
        self.skill_md.write_text(SKILL_MD, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def sweep(self) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(HOOK), "--sweep", str(self.root)],
                              capture_output=True, text=True, encoding="utf-8")

    def test_sweep_reports_only_renamed_reference_with_line(self):
        before = self.skill_md.read_text(encoding="utf-8")
        result = self.sweep()
        self.assertEqual(result.returncode, 1, result.stdout)
        refs = [ln.strip() for ln in result.stdout.splitlines() if ln.strip().startswith("ref ")]
        self.assertEqual(len(refs), 1, result.stdout)
        self.assertTrue(refs[0].startswith("ref L4: → references/old-guide.md 없음"), refs[0])
        self.assertIn(".claude/skills/demo/SKILL.md", result.stdout)
        self.assertEqual(self.skill_md.read_text(encoding="utf-8"), before)

    def test_sweep_passes_after_path_is_fixed(self):
        self.skill_md.write_text(SKILL_MD.replace("old-guide.md`\n", "guide.md`\n", 1), encoding="utf-8")
        result = self.sweep()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_vault_relative_paths_use_the_named_skill(self):
        self.skill_md.write_text(
            "# demo\n"
            "`uv run .claude/skills/demo/scripts/run.py --json`\n"
            "`./.claude/skills/other-skill/references/shared.md`\n"
            "`.claude/skills/other-skill/references/guide.md`\n"
            "`.claude/skills/demo/references/does-not-exist.md`\n",
            encoding="utf-8",
        )
        result = self.sweep()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("ref L4: → .claude/skills/other-skill/references/guide.md 없음", result.stdout)
        self.assertIn("ref L5: → .claude/skills/demo/references/does-not-exist.md 없음", result.stdout)
        self.assertEqual(result.stdout.count("ref L"), 2, result.stdout)

    def test_path_components_must_match_in_case(self):
        self.skill_md.write_text(
            "`references/Guide.md`\n"
            "`.claude/skills/Other-skill/references/shared.md`\n",
            encoding="utf-8",
        )
        result = self.sweep()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("ref L1: → references/Guide.md 없음", result.stdout)
        self.assertIn("ref L2: → .claude/skills/Other-skill/references/shared.md 없음", result.stdout)

    def test_accepts_relative_paths_with_redundant_separators(self):
        self.skill_md.write_text(
            "`scripts/./run.py`\n"
            "`scripts//run.py`\n"
            "`.claude/skills/demo/scripts/./run.py`\n",
            encoding="utf-8",
        )
        result = self.sweep()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_tilde_fence_requires_a_matching_closer(self):
        self.skill_md.write_text(
            "~~~~md\n"
            "`references/fenced.md`\n"
            "```\n"
            "~~~\n"
            "~~~~ trailer\n"
            "`references/still-fenced.md`\n"
            "~~~~\n"
            "`references/missing.md`\n",
            encoding="utf-8",
        )
        result = self.sweep()
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("ref L8: → references/missing.md 없음", result.stdout)
        self.assertEqual(result.stdout.count("ref L"), 1, result.stdout)

    def test_hook_warns_on_missing_reference(self):
        payload = json.dumps({"tool_input": {"file_path": str(self.skill_md)}})
        result = subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True,
                                text=True, encoding="utf-8", check=True)
        context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("references/old-guide.md", context)
        self.assertNotIn("shared.md", context)


if __name__ == "__main__":
    unittest.main()

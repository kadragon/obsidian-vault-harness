#!/usr/bin/env python3
# PostToolUse check: 볼트 노트 Write/Edit 후 #업무/#부서 태그 검증 (구 validate-tags.sh).
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))
import tag_rules
from hook_io import run_standalone
from vault_path import HOOK_SKIP, VaultPath, filesystem_path, normalize_path

try:
    import validate_tag
except ModuleNotFoundError:
    validate_tag = None

VAULT_ROOT = pathlib.Path(__file__).resolve().parents[2]


def check(fp, tool_name=None):
    if not fp or not VaultPath(fp).is_markdown:
        return None
    if validate_tag is None:
        print("check-tags: validate_tag.py not found — tag validation skipped", file=sys.stderr)
        return None
    full = filesystem_path(fp).resolve()
    path = VaultPath(full)
    if not path.text.lower().startswith(normalize_path(VAULT_ROOT.resolve()).lower() + "/"):
        return None
    if path.matches_hook_exclusions(HOOK_SKIP):
        return None
    try:
        with open(full, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return None

    violations = tag_rules.check(path, text, validate_tag.validate)
    if not violations:
        return None
    return ("[태그 검증 경고] " + filesystem_path(fp).name + "\n"
            "위반 사항:" + "".join("\n" + v for v in violations) + "\n"
            "tag-validator 에이전트를 실행하여 태그를 정규화하세요.")


if __name__ == "__main__":
    sys.exit(run_standalone(check))

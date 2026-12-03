#!/usr/bin/env python3
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))
import due_date_rules
from hook_io import run_standalone
from vault_path import VaultPath, filesystem_path


def check(fp, tool_name=None):
    if not fp:
        return None

    path = VaultPath(fp)
    if not due_date_rules.in_scope(path):
        return None

    p = filesystem_path(fp)
    if not p.exists():
        return None

    try:
        text = p.read_text(encoding="utf-8-sig")
    except Exception:
        return None

    warnings = due_date_rules.check(path, text)
    if warnings:
        return "[WARNING] 할일 날짜 점검:\n" + "\n".join(detail for _, detail in warnings)
    return None


if __name__ == "__main__":
    sys.exit(run_standalone(check))

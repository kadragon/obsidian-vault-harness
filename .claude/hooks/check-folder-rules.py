#!/usr/bin/env python3
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))
import folder_rules
from hook_io import run_standalone
from vault_path import HARNESS_DIRS, HOOK_SKIP, VaultPath, filesystem_path

# 래퍼 폴더가 방금 생성됐으면(첨부 저장 전 과도기) 무첨부 경고를 스킵하는 유예 시간(초)
GRACE_SECONDS = 60


def check(fp, tool_name=None):
    if tool_name != "Write" or not fp:
        return None

    path = VaultPath(fp)
    in_archive = bool(path.parts_after("90_Archive"))
    exclusions = HARNESS_DIRS if in_archive else HOOK_SKIP
    if not path.is_markdown or path.matches_hook_exclusions(exclusions):
        return None

    unattached_wrapper = False
    if folder_rules.is_area_wrapper(path):
        wrapper = filesystem_path(fp).parent
        try:
            age = time.time() - wrapper.stat().st_ctime
        except OSError:
            age = GRACE_SECONDS + 1
        if age > GRACE_SECONDS:
            unattached_wrapper = folder_rules.wrapper_without_attachments(wrapper)

    violations = folder_rules.check(path, unattached_wrapper=unattached_wrapper)
    # Rule 2: 90_Archive/ — any write is a violation (no skip!)
    if in_archive:
        violations.append("90_Archive/ 에 직접 파일 생성 금지 — vault-clean 스킬로만 이동 (GP#4)")

    if violations:
        fname = filesystem_path(fp).name
        return ("[GP#4 폴더 규칙 경고] " + fname + "\n"
                + "\n".join("  - " + v for v in violations))
    return None


if __name__ == "__main__":
    sys.exit(run_standalone(check))

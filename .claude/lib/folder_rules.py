"""Persistent folder rules shared by the write hook and vault lint."""
from pathlib import Path

import change_naming
from vault_path import VaultPath


def is_area_wrapper(path: VaultPath) -> bool:
    return len(path.parts_after("10_Areas")) == 3


def wrapper_without_attachments(directory: Path) -> bool:
    """Inspect subfolders too, where attachments may be stored."""
    markdown_count = 0
    try:
        for sibling in directory.rglob("*"):
            if not sibling.is_file():
                continue
            if sibling.suffix.lower() != ".md":
                return False
            markdown_count += 1
            if markdown_count > 1:
                return False
    except OSError:
        return False
    return True


def check(path: VaultPath, *, unattached_wrapper: bool = False) -> list[str]:
    violations = []

    # Rule 1: 12_Projects/ — loose .md directly under root (no sub-folder)
    if len(path.parts_after("12_Projects")) == 1:
        violations.append("12_Projects/ 직접 하위에 .md 금지 — 프로젝트 폴더 안에 넣을 것 (GP#4)")

    parts = path.parts_after("10_Areas")
    if len(parts) > 3:
        violations.append("10_Areas/ 깊이 최대 2 레벨 초과 (GP#4)")
    elif unattached_wrapper and is_area_wrapper(path):
        violations.append(
            f"10_Areas/ 무첨부 래퍼 폴더 — 첨부 없으면 '{parts[1]}/' 폴더 없이 "
            "area 루트에 단일 .md로 둘 것. 첨부를 곧 추가할 거면 무시 (conventions.md)")

    # Rule 4: 14_Changes/{incident,improvement}/ filename rule (lib/change_naming.py)
    if path.change_kinds:
        stem = path.posix.stem
        parsed = change_naming.parse_name(stem)
        if parsed is None:
            violations.append(
                "14_Changes 파일명 규칙 위반 — '{YYYY-MM-DD} {system} {screen_id} {요약}.md' "
                f"(system: {'·'.join(change_naming.SYSTEMS)}, screen_id는 있을 때만). "
                "new_incident_path.py / new_improvement_path.py로 경로를 생성할 것")
        else:
            violations.extend(
                "14_Changes 파일명 " + problem
                for problem in change_naming.summary_problems(parsed["summary"]))

    return violations

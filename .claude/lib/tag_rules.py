"""Tag placement and validation rules shared by hooks and vault lint."""
import re

from vault_path import HOOK_SKIP, VaultPath

FENCE_RE = re.compile(r"^\s*```")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
TAG_RE = re.compile(r'#(업무|부서)/[^ \t"]*')


def _strip_code(text: str) -> list[str]:
    """Drop fenced blocks and inline code so query/example tags are not flagged."""
    kept = []
    in_fence = False
    for ln in text.split("\n"):
        if FENCE_RE.match(ln):
            in_fence = not in_fence
            continue
        if not in_fence:
            kept.append(INLINE_CODE_RE.sub("", ln))
    return kept


def _frontmatter_has_dept_tag(text: str) -> bool:
    count = 0
    for ln in text.split("\n"):
        if ln == "---":
            count += 1
            if count == 2:
                break
        if count == 1 and "#부서/" in ln:
            return True
    return False


def check(path: VaultPath, text: str, validate, *, skip=HOOK_SKIP) -> list[str]:
    if not path.is_markdown or path.matches_hook_exclusions(skip):
        return []

    # Placeholder tags in docs/templates ({area}, {부서명}) are markup — drop braces.
    tags = sorted({m.group(0).strip() for ln in _strip_code(text) for m in TAG_RE.finditer(ln)
                   if not re.search(r"[{}]", m.group(0))})
    violations = []
    for tag in tags:
        r = validate(tag).to_dict()
        if r.get("valid"):
            continue
        line = "  - " + r["original"]
        if r.get("normalized") and r["normalized"] != r["original"]:
            line += " → " + r["normalized"]
        issues = ["      · " + issue for issue in r.get("issues", [])]
        violations.append("\n".join([line, *issues]))

    if _frontmatter_has_dept_tag(text):
        violations.append("  - #부서 태그가 frontmatter에 있음 (본문으로 이동 필요)")

    return violations

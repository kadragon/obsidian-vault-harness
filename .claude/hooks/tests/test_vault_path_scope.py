"""Pin each note check's path scope through the actual PostToolUse runner."""

from test_post_write import BAD_TAGS, BAD_TODO, PostWriteTest, run_runner

TAG = "[태그 검증 경고]"
TODO = "[WARNING] 할일 날짜 점검"
TEMPLATE = "[GP#2 템플릿 경고]"
FOLDER = "[GP#4 폴더 규칙 경고]"
HUB = "[프로젝트 허브 길이]"

BODY = BAD_TAGS + "\n" + BAD_TODO + "\n![[unexpected embed]]\n" + "line\n" * 121

# Inject an actionable violation for each check. A missing warning therefore
# pins a scope decision rather than whether the fixture happened to be valid.
ROWS = {
    "note.md": {TAG, TODO, TEMPLATE},
    "10_Areas/학사/n.md": {TAG, TODO, TEMPLATE},
    "10_Areas/학사/wrapper/deep/n.md": {TAG, TODO, TEMPLATE, FOLDER},
    "11_Routines/n.md": {TAG, TODO, TEMPLATE},
    "12_Projects/n.md": {TAG, TODO, TEMPLATE, FOLDER},
    "12_Projects/사업/_사업.md": {TAG, TODO, TEMPLATE, HUB},
    "12_Projects/사업/단계/_단계.md": {TAG, TODO, TEMPLATE},
    "14_Changes/incident/n.md": {TAG, TODO, TEMPLATE, FOLDER},
    "14_Changes/improvement/n.md": {TAG, TODO, TEMPLATE, FOLDER},
    "20_Training/n.md": {TAG, TEMPLATE},
    "90_Archive/n.md": {TAG, FOLDER},
    "01_Inbox/n.md": {TAG, TODO},
    "_Wiki/n.md": {TAG, TODO},
    "_Sources/n.md": {TAG, TODO},
    "_workbench/n.md": {TAG, TODO},
    "99_Template/n.md": set(),
    ".claude/n.md": set(),
    "docs/n.md": set(),
    "backlog.md": {TAG},
    "tasks.md": {TAG},
    "AGENTS.md": {TAG, TODO},
    "CLAUDE.md": {TAG, TODO},
    "note.txt": set(),
}


def test_write_scope():
    fixture = PostWriteTest()
    fixture.setUp()
    try:
        for path, expected in ROWS.items():
            output = run_runner(fixture.vault, path, BODY, tool="Write")
            assert {kind for kind in (TAG, TODO, TEMPLATE, FOLDER, HUB) if kind in output} == expected, path
            assert "[훅 오류]" not in output, path
    finally:
        fixture.tearDown()

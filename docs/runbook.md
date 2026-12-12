# Runbook

Vault operational cheat sheet. No build/deploy — vault is notes-only.

## Vault Location

Syncthing으로 다중 기기 동기화. OS별 경로:
- **macOS**: `/Users/kadragon/ObsidianVault`
- **Windows**: `C:\dev\ObsidianVault`

## Environment

### Image-PDF OCR (scanned reference PDFs)

이미지(스캔) PDF는 Read/`pdftotext`로 텍스트가 안 나온다. OCR로 추출한다.

- **도구**: PyMuPDF(`fitz`) + Tesseract 5.x. `pdftoppm` 불필요.
- **스크립트**: `uv run .claude/skills/inbox-process/scripts/ocr_pdf.py "<pdf>" --pages 1-5` (페이지당 수 초; 대용량은 범위 샘플)
- **언어 데이터**: `kor`+`eng` → `%TESSDATA_PREFIX%` (`~/tessdata/`). 사용자 env에 영구 등록됨.
- **재구축** (새 머신): `winget install UB-Mannheim.TesseractOCR` → `kor.traineddata`(tessdata_best)를 쓰기 가능 디렉터리에 두고 `TESSDATA_PREFIX` 지정 + Tesseract를 PATH에. Program Files tessdata는 쓰기 권한 없음 — 홈에 둘 것.

## Common Operations

### Vault Lookup

Find candidates from metadata first, then read only the notes you pick.

1. **Catalog** — one TSV row per note (path · type · status · `#업무/` tags · one-line summary). The cache refreshes itself on each call (changed files only), so Claude Code and Codex share it.

   ```bash
   python3 .claude/lib/catalog.py search 수강신청 CSP              # terms are ANDed
   python3 .claude/lib/catalog.py search 졸업 --status open --type work
   python3 .claude/lib/catalog.py search 오류 --path 14_Changes/incident --archive
   ```

   `90_Archive/` is excluded unless `--archive` is given or `--path` starts with it. Exit 1 means no match.

2. **Open tasks** — `python3 .claude/lib/todo.py` lists active and overdue tasks, deadlines within seven weekdays and planned work within seven calendar days (📅 due, ⏳ scheduled, 🛫 start). Use `--days 0` for active and overdue tasks only. Use `--days N`, `--path <folder>`, `--undated` or `--all`. This replaces reading `_Wiki/대시보드.md`, which is dataviewjs and renders only in Obsidian.

3. **Body text** — use Grep/Glob (ripgrep) directly. `.ignore` re-includes notes that `.gitignore` hides and leaves out `90_Archive/`, `.obsidian/`, `.trash/` and `.stversions/`; pass `90_Archive` as the search path to include it. `--no-ignore` is no longer needed. The official [Obsidian CLI](https://obsidian.md/help/cli) (`obsidian:obsidian-cli` skill) adds backlinks, properties and `search:context` when the app and vault are open:

   ```bash
   obsidian vault="$vault" search:context query="$query" path="$folder"
   obsidian vault="$vault" backlinks path="$note"
   obsidian vault="$vault" properties path="$note"
   ```

   Check that the app and target vault are open first (a CLI call can launch the app), set a finite timeout, and check the returned text because the CLI can report errors with exit status 0.

4. **Topic context** — `_Wiki/index.md` and the domain MOC. `_Wiki/log.md` holds only the current month; earlier months are in `_Wiki/log/log-YYYY-MM.md`. Search the log with `rg '^## \[2026-11' _Wiki/log` instead of reading it whole.

Read a long note by section (`rg -n '^## ' <note>`, then the line range) instead of the whole file.

### Process Inbox

```text
Run: inbox-process skill
Input: 01_Inbox/ (action/ or reference/ subfolders)
Output: 10_Areas/{area}/ note or _Sources/ entry
```

### Handle Incident

```text
Run: incident-analyst agent  (reads .claude/agents/workflows/incident-analyze/WORKFLOW.md)
Input: PARAMETER_INFO, ERR_INFO, stack trace
Output: 14_Changes/incident/{year}/ note
```

### Create Improvement Plan

```text
Run: improvement-planner agent  (reads .claude/agents/workflows/improvement-plan/WORKFLOW.md)
Input: change description, related SQL/procedure
Output: 14_Changes/improvement/{year}/ note
```

### Review a 과업심의 Request

```text
Run: gwaeop-simui-review skill
Input: 심의자료 폴더 (01_Inbox/action/ 또는 10_Areas/과업심의/{회차}/{번호}/심의자료/)
Output: 지적사항 + 판정(안) → 10_Areas/과업심의/{회차}/..._심의의견.md (+ 요청 시 PDF)
Note: 회차 폴더 셋팅·서식 생성은 이 스킬이 아니라 gwaeop-round-manage
```

### Run a 과업심의 Round

```text
Run: gwaeop-round-manage skill
Input: 10_Areas/과업심의/{연월}_제{N}차과업심의/ (+ _round.json)
Output: 서약서·결과서·산정서, 위원별 전자서명 통합본, 결과 기입, 결재상신 붙임
Note: 절차 원본은 10_Areas/과업심의/과업심의_프로세스.md — 필요한 Step 구간만 읽는다
```

### Weekly Report

```text
Run: weekly-report-compile skill
Output: 주간업무회의 자료 draft
```

### System Change Log

```text
Run: change-log-compile skill
Output: 주간 기능 개선 내역 보고서
```

### Sync Note Statuses

```text
Run: status-sync skill
Scope: 10_Areas/ and 14_Changes/
Effect: open notes with all tasks done → status: closed
```

### Clean Syncthing Conflicts

```text
Run: syncthing-conflict-resolve skill
Scope: entire vault
Effect: identical conflict files purged; differing ones reviewed
```

### Archive Stale Notes

```text
Run: vault-clean skill
Scope: 10_Areas/ → 90_Archive/
```

### Query the 통합학사 Oracle DB from the vault

The vault has no DB tool of its own. Use the patis repo's query script — do not search
`workspace_knue/*/tools/db/` for it again (three past sessions spent up to 57 tool calls
rediscovering it).

```bash
cd /c/Dev/workspace_knue/patis && ./tools/db/db-query.sh --csv --out auto "SELECT ..."
./tools/db/db-query.sh --count "SELECT ..."      # row count only
./tools/db/db-query.sh --peek 5 "SELECT ..."     # first N rows
./tools/db/db-query.sh --source OBJ_NAME --outline   # view/procedure source (cached)
./tools/db/db-query.sh --help                    # all options
```

- `--out auto` keeps large results out of context: stdout shows only the dump path and a preview.
- The script also executes DDL/DML (`@file.sql`). Run only SELECTs yourself; DDL, DML,
  or production-only checks (execution plans) go to the user via the `db-handoff` skill.
- Credentials live in `tools/db/db-env.sh` — never print them.

## Skills Reference

| Skill | Trigger phrase | Entry point |
|-------|---------------|-------------|
| `inbox-process` | inbox 처리, 공문 처리 | `01_Inbox/` scan |
| `gwaeop-simui-review` | 과업심의 검토, 심의위원이라면 | 심의자료 폴더 → 지적사항·판정(안) |
| `gwaeop-round-manage` | 제N차 과업심의 준비, 위원별 통합본, 심의 결과 기입, 종합산정서 | 회차 폴더 + `_round.json` → 회차 서류 |
| `knue-gongmun-draft` | 공문 작성, 회신 문구, 안내문, 메일 초안, 보냈다고 기록 | 근거 노트 → 발신 본문 → 발송 후 노트 기록 |
| `deliverable-review` | 산출물 검토, 결과물 받았는데 검토, 보완요구 메일 | 산출물 5종 → 검토 노트 + 메일 초안 |
| `knue-report-draft` | 보고서 작성, 보고서 초안, 계획(안) 작성 | 근거 자료 → 개조식 보고서 hwpx (수정은 `_수정.hwpx`) |
| `weekly-report-compile` | 주간업무회의 자료 | Vault scan |
| `change-log-compile` | 기능 개선 내역 | Vault scan (past week) |
| `status-sync` | status 동기화 | Vault scan |
| `syncthing-conflict-resolve` | conflict 파일 정리 | Vault scan |
| `vault-clean` | 아카이브 정리 | Vault scan |
| `project-restructure` | 허브 노트 너무 길어, 단계별로 나눠줘, 프로젝트 폴더 정리 | 프로젝트 폴더 → 단계 폴더·단계 노트 + 허브 축약 |

> 복합 볼트 작업(여러 스킬/에이전트 연계)은 `docs/delegation.md` § Multi-step Chains 참조.

> 스킬이 아닌 상주 플러그인 — `Skill` 도구로 호출하지 않는다. `.claude/skills/`에 두지 않는다
> (2026-10-09 `prompt-cache-control`·`tool-timing-badge` 제거, skill-review-2026-10).
> 훅으로만 동작하며 설정은 `~/.claude/settings.json` 전역에 둔다.

## Agent Workflows — `.claude/agents/workflows/`

에이전트 한 곳만 읽는 절차서는 스킬이 아니다. 스킬로 등록하면 사용자용 스킬 목록에
"직접 호출하지 말 것" 항목이 상주하며 매 세션 description 토큰을 쓴다.

| 워크플로우 | 소유 에이전트 |
|-----------|-------------|
| `workflows/improvement-plan/WORKFLOW.md` | `improvement-planner` |
| `workflows/incident-analyze/WORKFLOW.md` | `incident-analyst` |
| `workflows/tag-normalize/WORKFLOW.md` | `tag-validator` |
| `workflows/training-manage/WORKFLOW.md` | `training-note-manager` |

각 폴더의 `references/`·`scripts/`는 해당 워크플로우 전용이다. 소비자가 둘 이상으로
늘어나면 스크립트는 `.claude/lib/`로 승격한다 (아래).

`check-nested-delegation.py`는 `/.claude/agents/` 경로 전체를 서브에이전트 대상 문서로
간주하므로, 이 폴더의 파일도 중첩 위임 린트를 그대로 받는다.

## Shared Scripts — `.claude/lib/`

### Harness test suite

Run every `.claude/**/tests/test_*.py` before closing a harness change:

```bash
python3 .claude/lib/run_tests.py            # full suite
python3 .claude/lib/run_tests.py .claude/skills/gwaeop-round-manage   # one asset
```

Up to four files run concurrently, each in its own subprocess under `uv run --with-requirements .claude/lib/requirements-test.txt`,
so third-party imports (`bs4`·`pypdf`·`openpyxl`·`xlrd`) resolve without touching the system
Python. Do not run pytest-style files with bare `python3 <file>`: a file without `__main__` runs
nothing and exits 0. The runner picks pytest for those. Exit 0 = all passed · 1 = a file failed ·
2 = nothing checked (no `uv`, no match). A new test dependency goes in `requirements-test.txt`.
CI (`.github/workflows/tests.yml`) runs the same command on push to `main` and on PRs.
New pushes to a PR cancel its superseded run. Notes are
not published, so a test must pass with tracked files only — `99_Template/` is tracked for
`status-sync/tests/test_contract.py`; a test that reads real notes belongs outside CI.

### Lint regression baseline

Capture a full report before changing the vault, then compare after the change:

```bash
python3 .claude/lib/vault_lint.py --format json --output .git/vault-lint-baseline.json
python3 .claude/lib/vault_lint.py --baseline .git/vault-lint-baseline.json --strict
```

Use `--output`, not a shell `>`: Windows PowerShell 5.1 re-decodes redirected stdout
with the console code page and saves Hangul paths garbled, so every finding would
compare as new.

Baseline mode reports only new findings. `--strict` exits 1 when new findings exist;
existing findings remain debt. Without `--baseline`, strict mode still fails on any
finding. JSON includes current, existing, resolved, and new counts in `baseline`.
Identity is check + NFC-normalized vault-relative path + detail; line shifts are
ignored, but an increased occurrence count fails. Moving a note or changing a
finding's detail makes it new.

The default checks include `tag`, `due-date`, and `folder` alongside the link and
template checks. Tag and due-date lint include `_Wiki/` and `_Sources/`.
Folder lint evaluates the current layout, including attachment folders, without
applying the write hook's archive creation rule or grace period.

Use the same vault and selected `--check` set for both commands. Reports record
the lint rule digest. Changed rules require reviewing a fresh full report
and capturing a new baseline. Missing, malformed, incompatible, and comparison-only
reports are rejected with exit 2. Keep snapshots outside scanned note folders;
the commands read notes without editing them.

`hwpx_text.py` looks for `scripts/text.py` under `~/.claude/skills/hwpx`, then
`~/.agents/skills/hwpx`. It falls back to the legacy Claude marketplace, Claude
cache and Codex cache locations, in that order. Each command selects an installation
that provides its required scripts. Synced Python tools also require the bundled
`_common.py` module. Legacy cache versions use natural ordering. Regression checks:

```bash
python3 .claude/lib/tests/test_hwpx_text.py
python3 .claude/lib/tests/test_vault_lint.py
```

소비자가 한 스킬을 넘어서는 결정론적 스크립트는 스킬 폴더가 아니라 `.claude/lib/`에 둔다.
스킬 안에 두면 그 스킬을 옮기거나 없앨 때 훅·에이전트·docs가 조용히 깨진다.

| 스크립트 | 호출처 |
|---------|-------|
| `.claude/lib/validate_tag.py` | `check-tags.py` 훅 검사 · `incident-analyst`·`improvement-planner`·`training-note-manager` 에이전트 · `inbox-process` 스킬 · `improvement-plan` 워크플로우 |
| `.claude/lib/moc_gate.py` | `inbox-process` 스킬 · `docs/workflows.md` sweep 헬스체크 |
| `.claude/lib/hwpx_text.py` | `gwaeop-simui-review` `extract_bundle.py` · `inbox-process` 스킬(0단계·reference 갈래) · `inbox-reference-worker` 에이전트 |
| `.claude/lib/run_tests.py` | 하네스 변경 마무리 시 전체 회귀 검사(`task-review` 등) |

소비자가 하나뿐인 스크립트는 그 자산의 `scripts/`에 남긴다 — 스킬이면 `{skill}/scripts/`
(`reorg_archive.py`, `ocr_pdf.py`), 워크플로우면 `workflows/{name}/scripts/`
(`new_improvement_path.py`, `new_incident_path.py`).

## Agent Reference

| Agent | Use when |
|-------|---------|
| `incident-analyst` | Error log diagnosis |
| `improvement-planner` | Improvement note authoring |
| `vault-navigator` | Past cases / vault search |
| `tag-validator` | 문맥 의존 태그 판정만 — 규칙 대조는 `validate_tag.py --json` 우선 (AGENTS.md 위임 비용 규칙 #2) |
| `obsidian-operator` | Create(템플릿)/open/프로퍼티/앱 내 JS — **기존 노트 소규모 수정은 직접 Edit** (규칙 #3) |
| `note-evaluator` | 생성 직후 원본 대조 사실검증 (조건부 — `inbox-process/SKILL.md` 5단계-3-b). 5축 채점은 `full-quality` 명시 시만 |
| `training-note-manager` | Training note cleanup |
| `inbox-action-worker` | Sub-agent of inbox-process (action branch) |
| `inbox-reference-worker` | Sub-agent of inbox-process (reference branch) |
| `status-judge` | Sub-agent of status-sync |

## Common Failures

### check-tags.py fires on every edit

**Symptom:** Hook warnings appear after every Write/Edit to `.md` files.  
**Cause:** Correct behavior — hook is warning-only, not blocking.  
**Fix:** Review warning. If false positive, note exception. Check lives at `.claude/hooks/check-tags.py` (run by `post-write.py`). A `[훅 오류] …` line in the hook output means a check raised and was skipped — fix that file; the other checks still ran.

### Syncthing conflict files appear

**Symptom:** Files named `*.sync-conflict-*.md` in vault.  
**Cause:** Edit collision during sync.  
**Fix:** Run `syncthing-conflict-resolve` skill.

### Note lands in wrong folder

**Symptom:** Agent created note at wrong path.  
**Cause:** Area mismatch or depth rule violation.  
**Fix:** Do not modify existing note (Golden Principle #1). Create correct note via skill; ask user to archive misplaced one manually.

### Grep tool returns no results for files under Korean-named folders

**Symptom:** `Grep` (ripgrep-backed) returns "No files found" even when a file with matching content demonstrably exists (confirmed via `Read`/`Glob`) under a Korean-named nested path, e.g. `14_Changes/incident/2024/상반기/*.md`.
**Cause:** Suspected Unicode normalization mismatch (NFC/NFD) on Korean directory/file names in this Syncthing-synced vault — same root class of issue as the conflict-file NFC normalization handled by `syncthing-conflict-resolve`.
**Fix:** Fall back to PowerShell: `Get-ChildItem -Path "<dir>" -Filter *.md -Recurse | Select-String -Pattern "<term>" -List | Select-Object -ExpandProperty Path`. Do NOT use a `**` glob string with `Select-String -Path` directly — PowerShell 5.1 does not expand `**`; use `Get-ChildItem -Recurse` instead.

### python invocation fails on Windows (hwpx skill scripts etc.)

**Symptom:** `python3`/`python` via Bash tool → `Permission denied` (resolves to WindowsApps stub). `py` launcher via PowerShell → garbled/failed on Korean (non-ASCII) filenames/args.
**Cause:** `C:\Users\<user>\AppData\Local\Microsoft\WindowsApps\python*.exe` are store-alias stubs, not a real interpreter. `py.exe` launcher mis-encodes non-ASCII argv in some environments.
**Fix:** Call the real interpreter directly via PowerShell (not Bash), e.g. `& "C:\Users\<user>\AppData\Local\Programs\Python\Python313\python.exe" script.py args...`. Locate installed versions with `py -0p`.

### `pip install <pkg>` succeeds but `python -c "import <pkg>"` fails <!-- bare-python-ok: 맨 `python`의 Windows 해석 자체가 이 항목의 주제다 -->

> 이 항목의 `python`은 **Windows PowerShell 문맥**이다. 이 저장소의 훅·스크립트를 실행할 때는 `python3`를 쓴다.

**Symptom:** Bare `pip install X` reports success (or `python -m pip show X` even lists it installed), but `python -c "import X"` raises `ModuleNotFoundError`.
**Cause:** Bare `pip` resolves to a different Python than bare `python` — e.g. `pip` → `C:\Users\<user>\AppData\Local\Microsoft\WindowsApps\pip.exe` (store-alias Python) while `python` → `C:\Users\<user>\AppData\Local\Programs\Python\Python313\python.exe`. Two separate site-packages trees.
**Fix:** Always install via the same interpreter you'll run: `python -m pip install X`, not bare `pip install X`. Verify with `(Get-Command python).Source` vs `(Get-Command pip).Source` if unsure they match.

### git status shows files as modified but git diff is empty

**Symptom:** `git status` lists many files as `modified`, but `git diff HEAD -- <file>` returns nothing for most of them (only a small subset actually has content changes).
**Cause:** `core.autocrlf=true` combined with `.gitattributes` forcing `eol=lf` on tracked files — a stat/mtime cache mismatch (racy git) flags files as possibly-modified without any real content difference. Confirm with `git update-index --refresh` (reports `needs update`) and `git ls-files --eol <file>` (shows `i/lf w/lf`, i.e. index and working tree already match).
**Fix:** Trust `git diff --stat HEAD` / `git diff HEAD --name-only` over the modified-file count in `git status` when scoping a commit — it reflects actual content changes. Do not assume every `git status` "modified" entry needs staging.

### Review preflight sees `main` as both base and feature branch

A PR requires a separate head branch. Start a harness change with `/task-next <request> --tree`
(Codex: `$task-next <request> --tree`). This pins the remote base and opens a
linked worktree. Harness PR verification runs the tests and skill documentation
checks in `.github/workflows/tests.yml`.

### review cycle on dirty `main` while an open PR already carries the same work

**Symptom:** `main` has a large uncommitted diff and looks like fresh work, but `gh pr list --state open` shows an open PR whose head branch does not exist locally. Committing to `main` here silently duplicates the PR and orphans it.
**Cause:** A previous session created the feature branch, pushed, opened the PR, then the local branch was deleted and `main` was left holding the same changes uncommitted. `git branch -a` shows only `main`, so nothing signals that the work is already published. Observed 2026-07-29 with PR #16 (`harness/delegation-cost-rules`, 2 commits) whose content was byte-identical to the uncommitted diff on `main`.
**Fix:** Before Step 0 of any review cycle started on a dirty base branch, run `gh pr list --state open --json number,headRefName,title`. If a PR exists, confirm it is the same work with a **content** diff, not history: `git fetch origin <headRef>` then `git diff origin/<headRef> --stat` from the dirty tree. Expect only known-benign deltas — untracked files (invisible to `git diff`), files committed to `main` after the branch forked (e.g. `.gitattributes`), and the `.agents/skills` mode artifact. If it matches, recreate the local branch **from `main` without touching the working tree** (`git checkout -b <headRef>`) and commit there, so the cycle updates the existing PR instead of forking a duplicate. Check `gh pr view <n> --json mergeable,mergeStateStatus` too — a `CONFLICTING` PR built on an older base is usually best replaced by the clean re-commit rather than merged as-is.

### `.agents/skills` shows git mode 100644 instead of 120000

**Symptom:** `git ls-files -s .agents/skills` reports mode `100644` (regular file) instead of `120000` (symlink); the file's content is the literal text `../.claude/skills` (17 bytes, no trailing newline).
**Cause:** This is a historical commit artifact, not a per-checkout side effect — confirmed empirically: a genuinely-committed symlink (mode `120000`) still reports `120000` via `git ls-files -s` even on a fresh `core.symlinks=false` clone (checkout capability does not downgrade the index mode). So the `100644` here means `.agents/skills` was `git add`ed from a working tree where it was *already* a plain text file (Windows, no symlink privilege, at commit time) — every clone (Windows or POSIX) inherits that same `100644` blob until someone with real symlink capability (Developer Mode) recreates the path and recommits it as a genuine `120000` object.
**Fix:** No action needed *for this repo's own code* — nothing here dereferences `.agents/skills` expecting real symlink semantics (`os.path.islink()` or similar); only `tasks.md`/`.gitignore` reference the path textually, and `symlink-guard.sh`'s Case 2 treats the current text-pointer form as valid, non-blocking state (exits 0). Caveat: this means `.agents/skills` does **not** function as a live directory symlink on *any* platform today, not just Windows — if Codex CLI or other external tooling ever needs to traverse `.agents/skills/` as a real directory (rather than just reading it as a static reference), this placeholder won't resolve anywhere, and the only real fix is recreating it as a genuine `120000` object on a machine with Developer Mode + real symlink support, then recommitting. Revisit if Codex reports actual skill-discovery failures (not just static mode-mismatch commentary) through this path.

### local branch diverged from `origin/main` after squash-merge PRs

**Symptom:** `git branch -vv` shows local `main` both ahead and behind `origin/main`; a local feature branch has commits with no matching hash upstream, even though the same work appears to already be merged.
**Cause:** This repo merges PRs via squash/rebase or a parallel session re-did equivalent work under different commit hashes. Commit-level diffing (`git log branch..origin/main`) looks scary but is misleading — it compares history shape, not content.
**Fix:** Diagnose with **working-tree-vs-origin content diff**, not commit history: `git diff origin/main --stat` (run from the branch with all commits + uncommitted changes applied). If it shows near-zero diff, local work is already reflected upstream under different commits — safe to `git reset --hard origin/main` on `main` and drop the stale branch. Before deleting any branch (local or remote), confirm with `gh pr list --state all --json headRefName,state,mergedAt` that its PR is `MERGED`, not just that the diff looks small. Preserve any local-only files (e.g. gitignored-but-force-added files like `.gitattributes`) by `git show <old-branch>:<path>` before resetting.

### session start reports `[git-sync]` diverged / behind `origin/main`

**Symptom:** SessionStart hook message `[git-sync] 로컬 main이 origin/main와 갈라짐`, or `git status -sb` shows `[ahead N, behind M]` while most uncommitted files already equal `origin/main`.
**Cause:** Syncthing syncs the working tree but `.stignore` excludes `.git/`, so commits pushed from another machine arrive as plain file edits. Committing on this machine before realigning forks history. Behind-only cases are auto-fixed by `git-sync-check.py` (`reset --mixed`); diverged cases are left for a human.
**Fix:** Do not use `reset --hard` (overwrites files Syncthing may still be delivering). (1) `git branch backup/local-main-<date> main`. (2) For each file in `git diff --name-only origin/main main`, check whether lines added by local-only commits exist in `origin/main` — normalize `**`, backticks, and `\uXXXX` escapes first, since remote rewrites often differ only in formatting. (3) Remaining lines: `git log -S '<text>' origin/main` to confirm the remote removed them deliberately. (4) If remote is a superset: `git reset --mixed origin/main`. Files still differing afterwards are genuine local edits. Details: `docs/enforcement.md` → 원격 동기화 훅.

### Agent tool spawn fails with `name` regex error on Korean folder/area names

**Symptom:** `Agent(name: "review-홈페이지")` (or similar Korean-labeled agent name) → `InputValidationError: name must start with a letter or digit and contain only letters, digits, underscores, or hyphens`.
**Cause:** Agent tool's `name` param is ASCII-only (`^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$`). This vault's areas/folders (`10_Areas/`, `90_Archive/areas/`) are Korean-named by convention, so any multi-agent fan-out keyed by area name hits this immediately.
**Fix:** Use a short ASCII slug for `name` (e.g. `review-homepage` for 홈페이지, `review-grades` for 수업성적) while keeping the Korean folder path in the `prompt`/`description`. Map slugs 1:1 to areas before spawning so results can be re-associated afterward.

### PostToolUse 훅 수동 테스트가 항상 "위반 없음"으로 나온다

**Symptom:** 위반이 명백한 샘플 파일을 만들어 훅에 먹였는데 출력이 비고 exit 0. 훅이 고장난 것처럼 보인다.
**Cause:** git-bash `$(pwd)`는 `/c/Dev/...` 형식을 준다. 훅은 Windows Python이라 `pathlib`이 이를 `C:\c\Dev\...`로 해석 → `path.is_file()` False → 조용히 exit 0. 실제 Claude Code는 `C:/...` 형식으로 넘기므로 런타임에는 정상.
**Fix:** 수동 테스트 시 `file_path`에 **Windows 경로**(`C:/Dev/ObsidianVault/...`)를 쓴다:

```bash
echo '{"tool_input":{"file_path":"C:/Dev/ObsidianVault/.claude/agents/incident-analyst.md"}}' \
  | python3 .claude/hooks/check-nested-delegation.py
```

무출력이 "위반 없음"인지 "경로 인식 실패"인지 구분하려면 위반 샘플로 true-positive를 먼저 확인할 것.

### 스킬 contract 테스트가 pytest로 수집되지 않는다

**Symptom:** `python3 -m pytest .claude/skills/status-sync/tests/test_contract.py` → `no tests ran`.
**Cause:** 테스트가 `.claude/`(dot-prefixed) 아래에 있고, pytest 형식(`test_*` 함수)이 아닌 **단독 실행 스크립트**다.
**Fix:** 직접 실행한다 — 성공 시 `OK — ...` 출력 + exit 0.

```bash
python3 .claude/skills/status-sync/tests/test_contract.py
```

### inbox-process skill cannot find template

**Symptom:** Skill fails with "template not found".  
**Cause:** `99_Template/` is missing the expected template file.  
**Fix:** Check `99_Template/` contents. Template name must match exactly what skill expects.

## Homepage project collection

`homepage-collect` uses `.claude/skills/homepage-collect/scripts/sync.py` for on-demand collection of the three authenticated newknue boards. Run with a real Python 3.11+ interpreter and `--vault <current-vault-root>` (for example `/Users/kadragon/ObsidianVault` on macOS or `C:/Dev/ObsidianVault` on Windows); dependencies are listed in its `scripts/requirements.txt`. Output lives under `12_Projects/2026/통합 홈페이지/10. 사업 진행 정보/`; start at `_사업 진행 종합.md`. Credentials remain in `.env`; cookies stay in memory. Site mappings and evidence-based overrides live in `references/sites.json`. Offline checks: `collect.py --verify --vault <vault>`, plus the tests in the skill's `tests/`. No scheduled jobs or external reports are created.

An observed login follows `login.do` → `index.do` → `sub.do` → `selectBbsNttList.do`. Unexpected endpoints fail closed; inspect redirects rather than allowing arbitrary `.do` actions. A failed collection retains the previous verified dataset. Generated note markers separate refreshable content from manual additions.

## Harness Asset Placement & Naming

새 하네스 자산(스킬·에이전트·워크플로우·스크립트)을 만들 때 적용한다. 기존 자산 개명은
호출 경로·문서 참조·트리거 정확도에 영향을 주므로, 개명 시에는 디렉토리·frontmatter·
상호참조·normative 문서(AGENTS.md·docs/runbook·delegation·workflows·architecture·
conventions·_Wiki/workflow·contracts·index)를 일괄 갱신하고 스킬·훅 테스트를 통과시킨다.
이력 문서(CHANGELOG·harness-log·design·_Wiki/log·_Sources)는 고치지 않는다.

**배치 — 소비자 수로 결정한다**

| 소비자 | 위치 |
|-------|-----|
| 사용자가 직접 호출 | `.claude/skills/{name}/SKILL.md` |
| 에이전트 1개만 읽는 절차서 | `.claude/agents/workflows/{name}/WORKFLOW.md` |
| 에이전트 여러 개가 읽는 절차서 | `.claude/agents/workflows/{name}.md` (예: `tag-writing.md`) |
| 스킬/에이전트 1개만 쓰는 스크립트 | 그 자산의 `scripts/` |
| 소비자가 둘 이상인 스크립트 | `.claude/lib/` |

"직접 호출하지 말 것"이라고 써야 하는 스킬은 스킬이 아니다 — 워크플로우로 만든다.

**스크립트 규칙 — 볼트 경로·링크 문자열 비교는 `unicodedata.normalize("NFC", ...)` 후에 한다.** macOS는 한글 파일명을 NFD로 저장하고(볼트 실측 10593/10605건) 노트 본문 링크는 NFC라, 정규화 없이 비교하면 한글 이름 전부가 조용히 불일치한다. 선례: `vault_lint.py`·`check-template.py`(`docs/enforcement.md`), `copy_verified.py` 삭제 게이트(2026-09-09, 리뷰에서 P0로 검출).

**이름 — `{도메인}-{동사}`, kebab-case. 로마자 한국어는 도메인 한정으로 허용**

`inbox-process` · `status-sync` · `change-log-compile` · `weekly-report-compile` ·
`vault-clean` · `syncthing-conflict-resolve` · `project-restructure` ·
`deliverable-review` · `gwaeop-simui-review` · `gwaeop-round-manage` · `knue-gongmun-draft` ·
`knue-report-draft` (2026-10-09 전수 개명으로 11개 전부 `{도메인}-{동사}` 일치.
워크플로우도 동일 규약: `incident-analyze` · `tag-normalize` · `training-manage`
· `improvement-plan`(여기서 `plan`은 동사).
`review`·`draft`·`plan`은 동사로 간주. 로마자 한국어(`gwaeop-simui`, `gongmun`)는
도메인 자리에서만 허용하고 동사 자리는 영문으로 둔다. `knue-` 접두어는 KNUE 전용
3종에만 둔다). 순서를 뒤집은 형태는 쓰지 않는다
(`draft-gongmun` → `gongmun-draft`로 정리 완료).

**`references/` 파일명**: 모드 분기는 `mode-{모드명}.md`. 모드가 아닌 분기는 예외이며
파일 상단에 이유를 적는다 (`inbox-process/references/{action,reference}-branch.md` —
action/reference는 실행 모드가 아니라 문서 분류 결과다).

에이전트 정의를 새로 만들 때는 `tools:` 화이트리스트 줄을 반드시 넣는다
(`docs/enforcement.md` § `tools:` 화이트리스트).

## Harness Maintenance

The KNUE drafting skills use the shared `gongmun-draft` and `report-draft` skills.
The inbox and committee workflows use the shared `hwpx` tools. Sync these skills
from agent-home when an installed copy is missing.

The `harness-init` skill owns `validate-harness.sh`, `symlink-guard.sh`, and
`reconcile-harness.py`. Use the `scripts/` directory next to its installed
`SKILL.md`. Run the harness tests and skill documentation checks from the vault
root using the commands in `.github/workflows/tests.yml`.

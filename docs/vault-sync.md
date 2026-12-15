# Private vault cutover

**Never merge this branch on GitHub.** The new ignore list makes work notes eligible
for staging. Use the private, tailnet-only Forgejo repository for both notes and harness.
Keep the actual DNS name and token out of this public guide. Replace
`https://k-server.<tailnet>.ts.net:10000/<owner>/<repo>.git` with the exact HTTPS clone
URL from Forgejo, including `.git`. Commands below use a POSIX shell or Git Bash.

## Freeze and prepare

1. Let Syncthing converge. Reconcile conflict copies, pause the folder on **all four**
   devices, close Obsidian and stop writers including unattended server agents.
   Back up each vault including hidden files, local settings, original Git metadata
   and submodule data outside the vault. Retain those backups until verified.
2. Use **k-server** (Ubuntu, `~/obsidian`) as baseline. Set up an empty private repo,
   LFS storage and upload limits for the largest attachment (over 3 GB).
   Install Git, Git LFS and Python 3 on every device. Configure Git identity and
   a persistent credential helper usable by the scheduler account (Keychain on macOS,
   Git Credential Manager on Windows, an unlocked secret service on Linux).
   Use the Forgejo username and a repository read/write token at the helper prompt.
   Never put the token in a URL, task, command or log.
3. The home session imports the harness history and reviewed head, including LFS
   objects, into Forgejo and merges **there only**. From an isolated harness clone
   with the reviewed branch fetched, run `git lfs fetch origin <reviewed-sha>` before
   switching origin, then `git lfs push --all origin <reviewed-sha>` to Forgejo
   before publishing that branch. Verify Forgejo main contains the reviewed changes.
   Never retain a GitHub push remote on a vault device.

## Attach in place

First on k-server, then on **k-mac** (`~/obsidian`), **k-work** and **k-dev**
(`C:\Dev\obsidian`) after the baseline push. Work from the vault root. If an old
checkout exists, finish its worktrees and move its `.git` to a separate backup first.
Preserve any submodule checkout whose gitfile points inside the old metadata.
Reattach it at the recorded gitlink before staging. Do not flatten it into the vault.
The timer excludes the policy submodule from automatic staging. Update it separately
with the timer paused and a clean submodule working tree.

```sh
git init -b main
# Windows only, before fetch or checkout
git config core.longpaths true
git lfs install --local
git remote add origin 'https://k-server.<tailnet>.ts.net:10000/<owner>/<repo>.git'
git remote -v
git lfs env
git fetch origin main
git reset --mixed origin/main
git branch --set-upstream-to=origin/main main
git status --short
```

Confirm **both** remote URLs and the LFS endpoint are private before authentication.
A mixed reset leaves old files in place. After checking backups, restore the reviewed
harness files (including new files, dotfiles, workflows and scripts) from HEAD with
`git restore --source=HEAD --worktree -- <reviewed-paths>`. Keep local-only settings.
Verify the new ignore rules and attributes on disk **before adding anything**.
Review changes to templates separately. Check `git submodule status`.

On **k-server only**, audit `git add -n -A` for credentials, local runtime data and
unexpected deletions. Check `git check-ignore .env .mcp.json .claude/settings.local.json`.
Plugin `data.json` settings are shared, so check them for tokens before the first push.
Plugin setting backups, agent state and workspace files stay local. Recheck the remote and LFS endpoint, then perform the first vault push.

```sh
git add -A
git diff --cached --stat
git lfs status
# Stop for unexpected paths, raw binary blobs or missing notes.
git commit -m "[DOCS] Import private vault baseline"
git push -u origin main
```

Verify note counts and LFS content from a separate fresh Forgejo clone with
`git lfs fsck` and sample attachment hashes. On the other three devices, never commit
the mixed-reset diff wholesale. Fetch LFS objects with `git lfs pull`, inspect
`git diff --name-status` and `git status`, restore missing baseline files explicitly,
and reconcile device-only edits from backup. Confirm a clean status, working links
and no unexpected deletes. Check noninteractive fetch and push access. Only then
pin the verified URL on each device and test once before scheduling.

```sh
git config --local vault.syncUrl "$(git remote get-url origin)"
python3 .claude/lib/vault_sync.py
```

Verify a round trip between devices before resuming writers. Retire Syncthing,
remove the transitional conflict skill and archive the GitHub harness only after
acceptance. Before acceptance, roll back by stopping timers and writers, preserving
new edits separately and restoring the frozen backups together before resuming Syncthing.

## Schedule every two minutes

Use the signed-in account and absolute paths. Check Git and git-lfs are on the
scheduler PATH. Pause the task before manual Git operations or multi-file reorganizations.

- **Ubuntu** — save the two units below under `~/.config/systemd/user/` and run
  `systemctl --user daemon-reload` and `systemctl --user enable --now vault-sync.timer`.
  For unattended runs, enable lingering for that user and verify credentials after logout.
- **macOS** — save the plist below as `~/Library/LaunchAgents/local.vault-sync.plist`.
  Substitute the full home and Python paths. Run
  `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.vault-sync.plist`.
- **Windows** — in Task Scheduler create a task as the credential owner.
  Trigger at logon, repeat every 2 minutes indefinitely. Use the real Python executable
  from `py -0p` and argument `"C:\Dev\obsidian\.claude\lib\vault_sync.py"`.
  Start in `C:\Dev\obsidian`. Select **Do not start a new instance**. Run once
  and check Last Run Result and the log on both PCs.

```ini
# vault-sync.service
[Unit]
Description=Sync private vault
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 %h/obsidian/.claude/lib/vault_sync.py
```

```ini
# vault-sync.timer
[Unit]
Description=Schedule private vault sync
[Timer]
OnStartupSec=1min
OnUnitInactiveSec=2min
[Install]
WantedBy=timers.target
```

```xml
<plist version="1.0"><dict>
  <key>Label</key><string>local.vault-sync</string>
  <key>ProgramArguments</key><array>
    <string>/opt/homebrew/bin/python3</string>
    <string>/Users/USER/obsidian/.claude/lib/vault_sync.py</string>
  </array>
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
  </dict>
  <key>StartInterval</key><integer>120</integer>
</dict></plist>
```

## Recovery

Exit 0 means success or a skipped overlap. Exit 1 means an operational error.
Check `.git/vault-sync.log`, the scheduler, credentials, LFS and connectivity.
Failed pushes leave local commits for the next run. Never force push.

Exit 2 stops the sync before any further staging while a Git operation is pending.
Pause the timer and local writers. Run `git status` and back up both versions.
Resolve conflicts (including binary choices), `git add -- <resolved-paths>`, then
`git merge --continue` for a merge. To abandon the merge instead, preserve all edits
first and use `git merge --abort`. For other operations follow `git status`.
Check the diff and run the script manually before restarting the timer.
Do not reset the live vault or use Syncthing cleanup on a Git conflict.

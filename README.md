# t3code-sync

**1.5.1 Windows preview: live sync starts and stops with the PC T3 window.** Run `Install.cmd`, fully close T3 once, then run `Enable-Live.cmd`. The server checks completed Codex replies on startup and every **5 minutes (300 seconds)**, and updates clients connected to the same PC through T3 Connect. Large histories need additional processing time. Live mode is pinned to Windows x64 T3 0.1.14. [Setup, upgrade and recovery](docs/LIVE-SYNC.md).

The instructions below describe the default **sync before launch** mode; `Install.cmd` alone does not enable live mode.

Open **T3 Code (Live Sync)** or a connected **Auto Sync** shortcut and keep the PC awake. Closing its last T3 window stops the server and remote connections once active T3 work finishes; minimizing keeps it running. Chats run directly in T3 use its normal live connection and do not wait for the 5-minute Codex check. The independent background mode remains available with `-Background`. Existing 1.5.0 live installations need the [live-mode upgrade steps](docs/LIVE-SYNC.md#install-and-connect); `Install.cmd` alone does not replace a running live host.

[한국어 안내](README.ko.md) · [Windows download](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.5.1-preview) · [Linux / macOS downloads](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.3.0-preview) · [Linux guide](docs/LINUX.md) · [macOS guide](docs/MACOS.md) · [Recovery](docs/RECOVERY.md)

**1.4.0 automatically archives imported chats and projects removed in Codex, and fixes newer replies waiting behind another chat’s backlog.** It accepts the verified schemas for **0.1.9 / migration 81** and **0.1.14 / migration 130**. Other schemas are rejected before writing. If an older updater stopped syncing after a T3 update, download the new Windows ZIP and rerun `Install.cmd` (reuse your custom install/data paths if applicable). Then wait for Codex's final reply, fully exit T3 and reopen it through **T3 Code (Auto Sync)**.

An existing title-only Codex import can now receive its completed local history when its source and active project match and it has no native T3 activity. Its title, provider link and approval settings are preserved. Initial history keeps the first message and recent history, up to 200 messages, with an omission notice for older messages. The Codex original remains unchanged.

The 500-message launch limit is shared across existing chats with pending replies, with unused shares reassigned. An older large backlog can no longer take the entire batch when other existing chats also need updates. Sync runs immediately before launching T3; finish the Codex reply, fully exit T3, then reopen through Auto Sync.

The published Linux and macOS packages remain at 1.3.0, validated with T3 0.1.9. Latest-T3 native validation in this release covers Windows only; see [verification scope](docs/VERIFICATION.md). This is an independent community tool, unaffiliated with T3 Tools or OpenAI.

## The problem

T3's imported copy can remain at its earlier state after you continue a chat in Codex. A chat moved to another Codex project can also retain its original folder in its transcript. This tool uses Codex's current project membership to import missing chats into existing T3 projects, correct eligible imported chats' project links, and append settled user/assistant messages before T3 starts.

History conversion runs locally and makes no model calls or AI-token charges. Optional remote clients use T3 Connect’s normal authenticated network connection.

## Removed Codex chats and projects

Older versions imported and appended history without mirroring removals, so deleted Codex items stayed visible in T3. Version 1.4.0 archives eligible imported chats when the readable source index confirms removal or archival. Removed Codex projects are archived after checking their remaining chats. Messages stay in T3; no source history is deleted.

Chats continued in T3, native T3 chats and ambiguous ownership are preserved, and their projects remain visible. A chat moved to a surviving Codex project is not treated as deleted. Missing transcripts or an unreadable/changed Codex database are not deletion evidence. The first run records a baseline if the original connection cannot be established. Previously imported, already-deleted chats can be recognized during upgrade when another matching import anchors the same source index.

In the default mode, archiving runs before launch, after T3 fully exits. Wait for Codex's final reply and use **T3 Code (Auto Sync)**. Optional [Live mode](docs/LIVE-SYNC.md) also applies archives while its background server is running.

To disable automatic archiving, add `"auto_archive": false` to the installed `config.json`. Installers preserve that setting on upgrade. Archived items are not automatically restored. See [recovery](docs/RECOVERY.md#automatic-archiving).

## Install on Windows

Requirements:

- Windows desktop session.
- T3 Code 0.1.9 or 0.1.14 with a matching verified database schema, and the target projects already added in T3.
- Local Codex history at `CODEX_HOME` or `%USERPROFILE%\.codex`.
- Python 3.9+ with `pythonw.exe`, and Node.js 22.13+ with modern SQLite/FTS5. Local validation used Python 3.9 and Node.js 24.15.

**Use Node.js 24.15 or newer for the tested runtime.** A version number alone is insufficient: stock Node 22.13 lacks FTS5 and is rejected by the installer's capability check.

1. Download **T3-Codex-AutoSync-Windows.zip** from the [preview release](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.5.1-preview).
2. Extract the archive, then run **Install.cmd**. Review the source before running it. Windows may display a warning because these scripts are unsigned.
3. The installer finds the local executables, checks the database schema, and **automatically creates a desktop shortcut named T3 Code (Auto Sync)**. You do not need to create it yourself. It does not download dependencies or modify the T3 database.
4. **Wait for Codex to finish its final reply**, fully exit T3, then reopen it using **T3 Code (Auto Sync)** from the desktop.

By default, existing desktop or app-folder shortcuts that directly target the detected T3 executable without extra arguments are also connected to auto-sync; their originals are backed up. Shortcuts with extra arguments are preserved. `-SkipExistingShortcuts` leaves existing icons alone while still creating the dedicated shortcut.

### Which shortcut should I use?

Use **T3 Code (Auto Sync)** for the clearest result: **Codex final reply finishes → fully exit T3 → reopen using the Auto Sync shortcut**.

1. Wait for Codex to finish its work and final reply.
2. Fully exit T3, including any background T3 server.
3. Open **T3 Code (Auto Sync)** from the desktop. Completed conversation history is refreshed before T3 starts.

The current Codex turn, including its user messages and interim assistant updates, is deferred until it ends. After the final reply finishes, fully close and reopen T3 using this shortcut to import that turn. If T3 is already running, the shortcut opens the existing app and defers the update until a later launch.

| Launch route | Runs auto-sync? |
| --- | --- |
| T3 Code (Auto Sync) desktop shortcut | Yes, when T3 is fully stopped |
| Existing icon connected by the installer | Yes, under the same condition |
| Original T3 executable, unchanged Start menu or taskbar entry | No |

The installer does not change Start menu or taskbar entries. When in doubt, use the dedicated desktop shortcut.

### Upgrade or repair an existing installation

Download and extract the current ZIP, then run `Install.cmd` again. This installs the current launcher and recreates the dedicated shortcut. **Downloading a ZIP or updating the GitHub checkout alone does not update an installed launcher.**

If a conversation still looks old, **first check that Codex has finished its final reply**, then fully close T3 and reopen it from **T3 Code (Auto Sync)**. Inspect `%USERPROFILE%\.t3\codex-autosync\last-sync.json` (or the corresponding custom data folder): `messages` shows additions, `deferred_t3_running` means T3 was still running, and `skipped` entries explain unavailable or divergent source history. Missing chats are imported automatically only when their current Codex project matches one existing active T3 project. Add entirely new projects in T3 first.

For custom paths, run from the extracted directory:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\install.ps1 -Preview
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\install.ps1 -T3Exe "D:\Apps\T3 Code (Beta).exe"
```

Optional installer arguments: `-PythonExe`, `-NodeExe`, `-T3Home`, `-CodexHome`, `-InstallDir`, `-ShortcutDir`, `-SkipExistingShortcuts` and `-Preview`. `T3CODE_HOME` and `CODEX_HOME` take precedence over their default user directories.

## Install on Linux

Download **T3-Codex-AutoSync-Linux.tar.gz** from the [1.3.0 preview release](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.3.0-preview). With Python 3.9+, Node.js 22.13+ and compatible T3/Codex data already available, extract it and run:

```sh
cd T3-Codex-AutoSync-Linux
sh Install.sh --t3-exe /absolute/path/to/T3.AppImage --preview
sh Install.sh --t3-exe /absolute/path/to/T3.AppImage
```

Use your actual AppImage, unpacked desktop executable or standalone `t3` binary. The installer creates **T3 Code (Auto Sync)** in your applications menu. Original launchers remain unchanged. Use `--desktop-dir /path/to/Desktop` for an additional desktop file. Wait for Codex's final reply, fully stop T3, then launch the new entry. Re-run the installer to upgrade.

Linux uses `/proc` process/server checks, a nonblocking file lock and case-sensitive project matching. The Linux and T3 processes must run as the same user in the same PID namespace. See the [Linux guide](docs/LINUX.md) for custom arguments/data paths, uninstall instructions and packaging limitations.

## Install on macOS

Download **T3-Codex-AutoSync-macOS.zip** from the [preview release](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.3.0-preview). Install Python 3.9+ and Node.js **24.15+**, initialize T3 and add your projects. After extracting the ZIP, run in Terminal (use your actual T3 app name):

```sh
cd /path/to/T3-Codex-AutoSync-macOS
sh Install.command --t3-app '/Applications/T3 Code (Beta).app' --preview
sh Install.command --t3-app '/Applications/T3 Code (Beta).app'
```

The installer automatically creates **T3 Code (Auto Sync).app** in `~/Applications` and a Desktop link. **Codex final reply finishes → quit T3 completely with ⌘Q, including its server → open the new Auto Sync app**. Original T3/Dock icons remain unchanged. Re-run the installer to upgrade; the extracted download can be deleted after installation.

Use `--install-dir /your/path` to choose the program location. See the [macOS guide](docs/MACOS.md) for runtime discovery, custom data paths, unsigned scripts, removal and a short check on your own Mac. The generated launcher is locally ad-hoc signed, not notarized.

## How it works

1. Check whether the T3 app or its recorded server is running.
2. Read Codex's current project index and stream the JSONL transcripts read-only, discarding image data and tool output.
3. Import missing user chats into matching existing projects, correct eligible project links, and align existing history. Defer unfinished turns and refuse changed or divergent history.
4. Prepare canonical T3 events and matching projections in a transaction using Node's SQLite runtime.
5. Create and integrity-check a pre-update SQLite backup. Recheck the source and running-app guard before committing.
6. Commit thread/provider initialization, project links, message/timeline projections, search updates and checkpoint together, then launch T3.

The tool does not patch T3's installed application files. It **does write T3's internal local database**, which is why this release is a preview with a strict schema gate. If an error occurs, the transaction is rolled back where possible, a status report is written, and the launcher still opens T3. Inspect `last-sync.json` to confirm whether sync succeeded.

## Scope and limitations

| Supported in this preview | Deferred or unsupported |
| --- | --- |
| Missing Codex chats in existing active T3 projects | Creating new T3 projects |
| Current Codex project membership and imported-history moves | Moving chats with native T3 runs or branch/worktree settings |
| Settled or interrupted turns | Currently active turns |
| New visible user/assistant text | Images, attachments and tool activity |
| Unchanged imported baseline | Conversations continued inside T3 or edited/divergent histories |
| Plain local JSONL transcripts | Missing/compressed source transcripts |
| Up to 500 new messages per launch | Cross-device or bidirectional sync |

The tool does not restore earlier history omitted by T3's original import. After reaching the batch limit, further messages can be added on a later launch. Some generated setup context is filtered from new additions. Existing records are preserved.

An initial import keeps the first visible message and the most recent history, up to **200 messages**, with a notice when earlier messages were omitted. The source transcript stays intact. Subsequent launches append newly settled messages. Archived/subagent/Guardian sources, deleted T3 chats, ambiguous project matches and chats already owned by another native T3 thread are not auto-imported.

### Large transcripts and incremental parsing

There is no 512 MiB raw-file cap. The reader consumes fixed-size chunks and projects only the fields needed for text/history alignment. Selected strings are limited to 16 MiB and selected history/structure to a 64 MiB budget; exceeding a budget skips the chat with a reason instead of silently truncating its text.

After a first scan, a compressed private cache stores selected records and a byte cursor. Later launches parse only newly completed JSONL records. SHA-256 verification still **reads the cached prefix** to detect rewrites; parsing and verification are separate costs. Truncation, replacement, changed prefixes and corrupt caches trigger a full rescan. Unfinished final lines are revisited on the next launch. `--preview` can read existing caches but does not create or change them.

## Status, backups and removal

Windows defaults (Linux and macOS use the corresponding `~/.t3/` paths):

- Program: `%USERPROFILE%\.t3\tools\codex-autosync`
- Status and backups: `%USERPROFILE%\.t3\codex-autosync`
- Latest status: `last-sync.json`
- Execution log: `sync.log` — counts, chat identifiers, titles and error/path details; no message bodies are intentionally logged.
- Database backups: `backups\statev2-before-sync-*.sqlite`
- Previous shortcuts: `shortcut-backups\`
- Disposable text cache: `source-cache\` — contains private conversation text, not a copy of the full transcript.

Backups and caches contain private conversation data. Do not upload them. The cache can be removed while the launcher is stopped; the next launch rebuilds it from Codex. See [recovery and uninstall instructions](docs/RECOVERY.md). Removing the launcher does not remove imported messages or your Codex/T3 history.

## Development

No third-party Python or npm packages are required.

Source code lives in `src/`, installation and packaging scripts in `scripts/`, synthetic tests in `tests/`, and supporting documentation in `docs/`. From a source checkout, run `scripts\Install.cmd` on Windows, `sh scripts/Install.sh` on Linux or `sh scripts/Install.command` on macOS. Release archives keep their installer at the top.

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
python -m compileall -q src scripts tests
node --check src/writer.cjs
node --check scripts/check-runtime.cjs
python scripts/build_package.py --platform all
```

The database tests use a schema-only T3 fixture and synthetic messages. Installer tests use isolated temporary directories; Linux launch tests use disposable helper executables. Windows, Linux and native Intel/Apple Silicon macOS CI run the applicable platform tests. Distribution builders package only the public allowlists.

The generated `config.json` is local and ignored by Git. After installation:

```powershell
python "$env:USERPROFILE\.t3\tools\codex-autosync\autosync.py" --preview
python "$env:USERPROFILE\.t3\tools\codex-autosync\autosync.py" --apply
```

`--preview` is read-only; `--apply` only writes when T3 is closed. `--launch` syncs and starts T3. Use `--config PATH` for a custom generated config.

## Compatibility reports

When reporting a problem, include OS, T3 version, Node/Python versions and the short error reason. Review logs and remove titles, identifiers and personal paths before sharing. Do not attach conversation databases, transcripts, credentials or backup files. See [CONTRIBUTING.md](docs/CONTRIBUTING.md).

## License and provenance

MIT. The schema fixture and T3-specific event/projection compatibility work reference T3 Code's MIT-licensed implementation. Upstream copyright and license text are retained in [THIRD_PARTY_NOTICES.md](docs/THIRD_PARTY_NOTICES.md) and [licenses/T3-CODE-MIT.txt](licenses/T3-CODE-MIT.txt).

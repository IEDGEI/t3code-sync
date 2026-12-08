# t3code-sync

**v1.6.0 Windows preview: continue the same Codex conversation alternately in Codex and T3.** The Windows installer now enables Live mode automatically, checks completed replies on startup and every **5 minutes (300 seconds)**, and resets older 30/60-second live installations to 300 seconds during upgrade.

[한국어](README.ko.md) · [Windows download](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.6.0-preview) · [Detailed setup and handoff steps](docs/LIVE-SYNC.md) · [Verification](docs/VERIFICATION.md)

## Install or upgrade on Windows

Requirements: **Windows x64 T3 0.1.14**, Python 3.9+ with `pythonw.exe`, Node.js **24.15+ recommended**, and existing local Codex history. Open T3 once and add your projects first. The installer checks the exact supported server and database; other versions are refused before installation. It does not download these dependencies.

1. Finish T3 work and **fully close the PC T3 windows**.
2. Download and extract **T3-Codex-AutoSync-Windows.zip**, then run **Install.cmd**.
3. Live mode and the **300-second interval** are applied automatically. Desktop **T3 Code (Live Sync)** and **T3 Code (Auto Sync)** shortcuts are created. There is no separate `Enable-Live.cmd` step for the default installation.
4. Complete the official local pairing screen on a new installation. For remote clients, enable **Settings → Sharing & access → T3 Connect**, sign in, and select the **same PC environment** on each device.

Existing live installations use the same steps. The installer stops only its recognized idle background host, replaces its code, preserves the pairing port and data paths, applies 300 seconds, and starts the new host. An active T3 run or open PC T3 window prevents installation. Reuse any custom installation/data paths. Downloading a ZIP without running it does not upgrade the installed host.

```powershell
.\Install.cmd -InstallDir 'D:\Tools\t3-sync' -T3Exe 'D:\Apps\T3 Code (Beta).exe'
```

The PC must stay awake with its T3 window open or minimized. Closing its last T3 window stops the host after a short grace period and once T3 work finishes; remote clients disconnect. Open it again through the generated shortcut. Existing desktop/app-folder icons that target T3 directly are also connected and backed up; custom arguments, taskbar and Start menu entries are preserved. Use `-SkipExistingShortcuts` to leave existing icons alone.

You can remove the extracted ZIP folder after successful installation; keep the installed program folder. The default location is `%USERPROFILE%\.t3\tools\codex-autosync`. Unsigned scripts may trigger Windows prompts; review the source before running them.

## Keep switching between Codex and T3

Use one PC environment, the same native Codex conversation and the same Codex home. Remote T3 controls that PC's provider; independent laptop and PC data stores are not merged.

- **Codex → T3:** finish the Codex reply, quit Codex, open the PC T3 shortcut, and wait for its latest messages to appear in the same chat before continuing.
- **T3 → Codex:** finish the T3 reply, close the PC T3 window so its host releases the conversation, then reopen Codex and the original chat. Closing only a remote T3 client does not release the host's writer lock.

Repeat these steps as needed. Native T3 replies use its normal live connection immediately; they do not wait for the 5-minute importer. The importer itself makes no model API calls. Large histories and backups add processing time; the first upgrade can rebuild its local history cache.

Earlier versions stopped importing as soon as a chat had native T3 activity. Version 1.6.0 verifies original thread, turn and message identities and matching text, preserves T3 runs/tools/messages, and adds only missing Codex messages. T3's native Codex provider saves its own turns in the shared Codex history; the updater never writes directly to Codex storage. See [handoff details and limits](docs/LIVE-SYNC.md#continue-in-codex).

## Scope and safeguards

- Import missing Codex chats into matching existing T3 projects. Initial history keeps the first message and recent history, up to 200 messages; subsequent checks share a 500-message budget fairly.
- Reconcile verifiable completed native T3 chats, including T3-created Codex chats with a matching native identity. Assigning a T3-created chat to a particular Codex desktop sidebar project is separate and is not automated here.
- Preserve and defer busy, failed/interrupted, forked, divergent or ambiguous native histories. Do not merge simultaneous edits. A failed check leaves existing records intact.
- Archive removed Codex chats/projects when ownership is proven. Chats with native T3 activity remain protected from automatic archiving. Text is retained rather than permanently deleted.
- Import visible user/assistant text, not image bytes, attachments or tool activity. Preserve native T3 tool output already present. Missing/compressed source transcripts and unsupported schemas are deferred.
- Back up before writes and commit events, projections, search and timeline order together. Live writes use the pinned server's own transaction and publication path. The original T3 installation is unchanged; Live mode uses a private server copy.

## Optional offline mode and other platforms

For sync only before launch, use `Install.cmd -Offline`. With live mode already enabled, first close T3 and run `Disable-Live.cmd`, then install with `-Offline`. This mode accepts the verified T3 0.1.9 / migration 81 and 0.1.14 / migration 130 schemas. Finish the Codex reply, fully stop T3, then reopen through Auto Sync. Running T3 is never modified by the offline writer.

`Enable-Live.cmd` remains available for switching an offline install to Live mode. [Advanced setup](docs/LIVE-SYNC.md) includes custom paths, background lifetime and `-NoLaunch` for unattended installation without opening the GUI. `-Preview` performs a read-only installation check.

Published [Linux and macOS packages](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.3.0-preview) remain at **1.3.0**, validated against T3 0.1.9. They do not include this Windows Live release. See the [Linux](docs/LINUX.md) and [macOS](docs/MACOS.md) guides.

## Status, backups and removal

State defaults to `%USERPROFILE%\.t3\codex-autosync`:

- `last-live-sync.json`: live status, message/event counts and backup path.
- `live-host.json` / `live-host-error.json`: owned-host status and startup errors.
- `last-sync.json` / `sync.log`: offline results and per-chat skip reasons; no message bodies in logs.
- `backups/`: verified SQLite backups. Live mode retains its latest 20; offline/manual backups are retained.
- `source-cache/`: bounded selected-text cache, including private conversation text; do not publish it.
- `shortcut-backups/`: original desktop shortcuts.

The parser streams large JSONL files, skips image/tool data, and validates source prefixes with SHA-256. Selected strings are limited to 16 MiB and retained history/structure to 64 MiB; exceeding these bounds defers that chat. See [verification](docs/VERIFICATION.md) and [recovery/removal](docs/RECOVERY.md). Disable Live mode before restoring data, and never replace a running database.

## Development

Source is in `src/`, installers and packaging in `scripts/`, tests in `tests/`, and documentation in `docs/`.

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
python scripts/build_package.py
python scripts/verify_live_t3.py 'C:\path\T3 Code (Beta).exe'
python scripts/verify_codex_handoff.py 'C:\path\T3 Code (Beta).exe' 'C:\path\codex.exe'
```

The handoff test uses isolated stores and canned localhost responses, with no external model API. It verifies repeated continuation, duplicate prevention, T3-created chats and two live clients. It does not certify a physical remote device or Codex desktop GUI behavior.

Report the OS, T3 version, database migration and redacted status/error; never upload conversation databases, transcripts or credentials. This independent community project is unaffiliated with T3 Tools or OpenAI. MIT licensed; see [LICENSE](LICENSE), [third-party notices](docs/THIRD_PARTY_NOTICES.md) and [contributing](docs/CONTRIBUTING.md).

# Release verification

## 1.6.0 Windows repeated handoffs (2026-12-08)

`scripts/verify_codex_handoff.py` passed with actual Windows x64 T3 0.1.14, stable Codex 0.174.0 as its provider, desktop-bundled Codex 0.174.0-alpha.17, and isolated data. It repeated Codex → T3 → Codex three times, verified the same native ID and previous answers in the next turn's request context, checked idempotent updates, and published another Codex turn to two authenticated WebSocket clients without restarting them. It then created a new chat in T3, resumed its native Codex ID, and refreshed that same T3 chat without a duplicate import. The final databases contained two chats and 20 messages. All 10 replies were canned loopback Responses API events; no external model API was called.

Regression coverage includes native identity/content divergence, busy/failed/interrupted runs, missing turn/item IDs, forks, workspace changes, pending projections, duplicate short replies in different turns, unfinished external tails, one-message batches, gap insertion and matching receipt-time differences. Snapshot guards now include native run state and timeline positions. The live test caught and verifies the fix for EventSink placing run-less imports in the pre-run range. Launchers pass the configured Codex home to the default provider.

The local suite discovered 152 tests: 127 passed and 25 platform-specific tests were skipped. The separate original live acceptance also passed again with two clients, 12 imported messages, two archived chats, one archived project, database integrity and owned-host start/reuse/stop.

The Windows release does not certify Mac/Linux live operation. It verifies provider/runtime persistence and actual T3 subscriptions, not Codex desktop GUI refresh, automatic Codex sidebar project assignment for T3-created chats, or a second physical device. Failed/interrupted or ambiguous native histories remain protected; this is sequential continuation with writer-lock release, not concurrent merging.

The distributed Windows ZIP was additionally installed into isolated folders using `Install.cmd -NoLaunch` without opting into Live mode: setup automatically started a 300-second desktop-lifetime host. The test restarted that installation at 60 seconds, reran the same installer while its idle host was running, and verified a new host PID, the same pairing port, 300 seconds, retained messages, database integrity, and matching installed program files. `-NoLaunch` suppresses GUI/pairing only for the headless test. The normal installer opens the desktop/pairing screen. The legacy offline installer remains covered explicitly with `-Offline`; the default rejects the old schema before writing.

## 1.5.1 Windows desktop lifetime and five-minute checks

Local validation on 2026-12-08 (KST), Windows Python 3.9 / Node 24.15: **136 discovered tests, 111 passed, 25 other-platform skips**. New coverage verifies native visible/minimized windows, a hidden process being excluded, multiple windows, last-window shutdown, reopening during a deferred stop, active T3 runs delaying shutdown, unavailable window inventory, startup grace, transient runtime-file sharing locks, and preparation preserving the existing pairing port while selecting a 300-second desktop lifetime configuration without activation.

The official Windows x64 T3 0.1.14 server passed the isolated two-client acceptance again: live delivery without reconnecting or restarting the server, duplicate prevention, another chat import, two chat archives and one project archive, retained messages, database integrity and owned-host stop. The acceptance test deliberately uses a short 5-second interval; released setup defaults to 300 seconds. No model turn is started by these checks.

An actual PC T3 window was closed through its normal Close control; the supervisor recorded `desktop_closed` and its server stopped. Reopening the existing desktop shortcut started a new server and one T3 window on the same port. The installed PC configuration was changed to 300 seconds and the idle server restarted to load it. Windows CI repeats the automated checks on Python 3.9 and 3.12; shared Linux/macOS regression checks do not certify Live mode on those platforms. A second physical device's network/account setup remains outside this verification.

## 1.5.0 Windows live mode

Local validation on 2026-12-08 (KST) uses the official Windows x64 T3 0.1.14 Electron server, a private pinned server copy and disposable data. `scripts/verify_live_t3.py` starts the hidden background host, reuses it on a second start, connects two authenticated WebSocket clients, appends a completed Codex reply and observes both clients receive it without reconnecting. It then verifies no duplicates, imports another chat, archives two removed chats and their project, preserves all twelve messages, checks database integrity, and stops only the test host. No model turn is started.

Local synthetic validation covers 129 discovered tests (104 applicable on Windows, 25 other-platform skips). Shared synthetic tests cover large Windows file IDs across the Python/JavaScript boundary, bounded live backup retention, read-only planning, verified backups, concurrent T3 changes, incomplete replies, millisecond timestamp reconciliation and unknown server rejection. Windows CI repeats the native two-client acceptance with Python 3.9 and 3.12 against the SHA-256-pinned official desktop installer. The test does not certify a second physical device, the user’s T3 Connect login, or their network. Live-mode macOS/Linux/Windows ARM acceptance is not claimed.

## 1.4.0 Windows automatic archive

Validation date: 2026-12-07 (KST). Local Windows Python 3.9 / Node 24.15 passed **96 applicable tests** (121 discovered, 25 platform skips). Twenty new migration-130 archive scenarios and one migration-81 regression cover removed chats/projects, Codex archival, project deletion with projectless source chats, moves to surviving projects, preserved native T3 activity, missing transcripts, changed source databases, invalid baselines, opt-out, source-change rollback, stopped-app guards, repeated sync and message/search preservation. Installer upgrade tests also verify that `auto_archive: false` remains disabled.

The official Windows T3 0.1.14 binary passed `verify_macos_t3.py --empty-import --archive` using disposable data: hydrate two messages, restart/read, append two messages, delete synthetic Codex records, archive, restart, verify exclusion from the normal CLI chat list and persisted project archive state. All four messages remain, transcript SHA-256 is unchanged, and both the database and pre-archive backup pass integrity checks. Repeated apply is idempotent. No provider/model turn is started.

Native acceptance caught a distinction that fixture tests alone missed: project events are applied by ProjectStore in their commit transaction and do not advance the separate thread checkpoint. The writer retains the thread-only pending-event guard. Archive events and projections are written in the same transaction and backed up before commit.

Windows CI repeats native archive acceptance on Python 3.9 and 3.12. Linux and Intel/Apple Silicon macOS CI exercise shared regressions, while their published packages remain 1.3.0. This release does not claim latest-version Mac/Linux GUI acceptance or a local Windows GUI archive check.

## 1.3.3 Windows batch allocation fix

Validation date: 2026-12-07 (KST). Local Windows Python 3.9 / Node 24.15 passed **75 applicable tests** (100 discovered, 25 skips). Regression scenarios include 600 pending messages in an earlier chat and 18 in a later chat: the 500-message batch selects 482 + 18, then imports the remaining 118 on the next run without duplication. Two large backlogs receive 250 messages each. These tests use a rollback-journal fixture and cover the parent backup handshake; the writer connection disables cache spilling so the prepared transaction does not block that backup. See the [SQLite cache-spill documentation](https://www.sqlite.org/pragma.html#pragma_cache_spill).

The normal 500-message limit remains. Sync still runs before launch, and incomplete Codex turns remain deferred. This release does not add live sync while T3 is running.

## 1.3.2 Windows title-only import repair

Validation date: 2026-12-07 (KST). Windows Python 3.9 / Node 24.15 passed **73 applicable tests** (98 discovered, 25 skips). Seven new regressions cover empty native Codex links, provider/project/fork/activity guards, preservation of approval settings, repeated sync and later append, rollback, and the 200-message initial-history cap.

Official Windows T3 0.1.14 acceptance with `--empty-import` starts from a synthetic title-only native link with no history origin and a not-loaded provider. It fills two messages, restarts the official server, reads the answer through T3, appends a second completed turn and reads that answer after another restart. Duplicate prevention, source preservation, backup/database integrity and running-server deferral pass. Windows CI runs both normal and empty-import acceptance on Python 3.9 and 3.12. Native latest-version GUI validation is not claimed.

## 1.3.1 Windows compatibility update

Validation date: 2026-12-07 (KST). Target: official T3 Code **0.1.14**, migration **130**. The older migration-81 profile remains supported separately.

- Windows Python 3.9 / Node 24.15: **66 applicable tests passed** (91 discovered, 25 platform skips), including installation and five new migration-130 tests.
- The latest profile pins the affected tables, derived timeline counts, and all 13 count/search triggers. Missing or changed definitions and unknown migrations fail closed in Python and inside the Node transaction.
- A schema-only fixture extracted from the official server covers importing missing chats, appending completed turns, search results, item counts, duplicate prevention, rollback, backup integrity and unchanged source transcripts. It contains no user data.
- The official `t3-0.1.14-win32-x64.zip` was checked against SHA-256 `75b0a2e92c6b999c4daa55fc18e9d9291a6aff66d43dcedf99d3c0dab9ffc923`. With disposable data, the native server created the expected schema, imported two messages, read them through its own CLI after restart, avoided duplicates, preserved the source, verified backup/database integrity and deferred sync while T3 ran.
- Windows CI repeats native acceptance on Python 3.9 and 3.12, including a second completed turn and another server restart. `scripts/verify_macos_t3.py` now accepts a native Windows binary too; `--gui` remains macOS-only.

Migration-130 fingerprint: `5305e6de353d3559c09770d725a75ab0af696bd03d8308ae98c25920b1a33818`.

This update publishes a Windows package. Native T3 0.1.14 Mac/Linux application or desktop-window acceptance is not claimed; their published 1.3.0 packages and earlier verification below still target T3 0.1.9. No model/provider turn is started by acceptance tests.

## 1.3.0 macOS preview

Release target: `v1.3.0-preview`. Validation date: 2026-12-01 (KST).

Native Intel and Apple Silicon macOS 15 CI with Python 3.12.10 and Node 24.15.0 each passed all 68 applicable tests (86 discovered, 18 platform-specific skips). The suite exercises executable/helper identity, open database handles, stale/malformed/ambiguous server PIDs, restricted process inspection, cross-process locks, renamed app bundles, Unicode/space/shell-special-character paths, extracted-ZIP permissions, preview/schema refusal without writes, installation/reinstallation/removal, unrelated-item preservation, local code-signature verification and actual Launch Services (`open`) activation of the generated AppleScript app. That app imported two messages before launching a disposable executable with the intended `T3CODE_HOME`; a second apply added no duplicates.

The first native run exposed that Apple's older `lsof -Fp` also emits descriptor records. The parser now accepts those records while rejecting malformed inventories; running-database checks and actual launcher tests pass after this correction.

Windows CI (Python 3.9/3.12) and Ubuntu Linux CI passed their applicable regression suites. Local Windows with Python 3.9 / Node 24.15 also passed 61 applicable tests (25 skips). Compilation, JavaScript syntax, public archive contents, executable ZIP permissions and internal/external checksums were checked.

### Actual T3 on Intel and Apple Silicon macOS

The official desktop distributions were verified against their official GitHub release asset SHA-256 values:

- Intel `T3-Code-0.1.9-x64.zip`: `6585ed6ececd9ca9312798a1e3a6fc6d7e087be4535bad6f478c4cb7f472c69b`.
- Apple Silicon `T3-Code-0.1.9-arm64.zip`: `03ef426e66ac5b16700188596c1394f448586b8ab7cc379e1e321b29f2c4597e`.

Their bundled executables and CLIs ran natively using upstream's `ELECTRON_RUN_AS_NODE` entry point, with isolated data and synthetic Codex transcripts. The official Darwin ARM64 standalone server was also tested. No user conversation database or provider/model turn was used.

- The database created by the actual Mac server matched migration 81 and the unchanged schema fingerprint `0adb585032548396648a76542b93c8415ce075fbe9063be34948ffe4f04f5c50`.
- Preview planned two messages; apply imported them; the next apply returned `up_to_date`.
- The source transcript SHA-256 remained unchanged. Both the database and pre-update backup passed `PRAGMA integrity_check`.
- After restarting the actual server, official `thread list --json` and `thread show --json` returned the imported conversation and its answer.
- With the server running, the updater returned `deferred_t3_running`.

Reproduction: `scripts/verify_macos_t3.py` (opt-in; accepts an official standalone binary or a desktop executable with `--entry`). The Mac workflow downloads official T3 into disposable runner storage; no T3 binary is redistributed in our packages.

### Actual desktop window and review fixes

On both Intel and ARM64, acceptance installed the actual Mac launcher against the database created by the official desktop app, appended a second completed synthetic Codex turn, and ran the generated compiled AppleScript launcher. It synchronized the two new messages before opening the real T3 app. A loopback-only debugging probe expanded the Settled group, selected the imported chat and confirmed that **Mac GUI answer** appeared in the actual window. The transcript stayed unchanged, the database and new backup passed integrity checks, and another apply while the GUI ran was deferred. The debugging flags exist only in disposable CI test configuration and are not added by the installer.

The first GUI probe failed because the Settled group was collapsed and its click targeted the container instead of the clickable row. The probe now follows the actual UI without modifying application state directly. Both architectures passed after that correction. [Native macOS run with official CLI and GUI acceptance](https://github.com/IEDGEI/t3code-sync/actions/runs/46573105886).

Review also found and fixed installer edge cases: unrelated program files or symlinked destinations are refused, installation inside the original T3 app is refused, installation/removal shares the sync lock, and a failed app replacement restores the prior launcher. Regression tests cover these behaviors, including preservation of external files and existing launcher state.

### Remaining limits

Finder/Launch Services activation of the generated app is covered with a disposable target, and the compiled launcher is covered with real T3 window rendering on disposable CI runners. Gatekeeper/quarantine prompts and Dock behavior on a user's Mac, physical hardware, Rosetta, all macOS versions, sandboxed distributions and real launchd-service deployments are not certified by these checks. The generated app is ad-hoc signed, not notarized. No claim is made about other T3 schemas. Follow [the Mac guide](MACOS.md) to check a real user installation.

## 1.2.0 Linux preview

Release target: `v1.2.0-preview`. Validation date: 2026-12-01 (KST).

Local environments: Windows with Python 3.13.14 / Node 26.13.1; Ubuntu 24.04.1 x86_64 under WSL2 (kernel 6.6.87.2) with Python 3.12.3 / native Node 24.15.0. Linux CI exercises Python 3.9 with Node 24.15.0 and Python 3.12 with Node 24; Windows CI covers Python 3.9 and 3.12.

An initial CI run exposed that stock Node 22.13.0 lacks SQLite FTS5. The existing runtime check correctly rejects it; this was reproduced locally and CI now explicitly checks that rejection before switching to the tested runtime. Node 24.15+ is recommended in the installation guide.

The suite discovers 72 tests: Linux passed 68 with four Windows-only skips. Windows passed the 58 applicable tests (Linux-only checks are skipped). Python compilation, JavaScript syntax and archive checks also passed.

The synthetic suite covers Linux process/AppImage identity, background open-database handles, stale/ambiguous server PIDs, permission errors, two-process locks and lock release, case-sensitive project matching, native Node selection, extracted archive install/upgrade/uninstall, unchanged databases during installation, conflicting data-path arguments, unrelated launcher preservation, and actual detached helper launch with arguments and `T3CODE_HOME`. GLib's `gio launch` also executed the generated desktop entry with Korean text, spaces, percent signs, dollars, quotes, backticks and backslashes in its path. Existing transaction, source-change, rollback, cache and Windows installer checks remain in the suite.

### Actual T3 Linux validation

The official `t3-0.1.9-linux-x64.tar.gz` standalone server ran with fresh isolated data and synthetic Codex transcripts. No user conversation database or model/provider turn was used.

- The actual Linux-created database matched migration 81 and the existing schema fingerprint `0adb585032548396648a76542b93c8415ce075fbe9063be34948ffe4f04f5c50`; no compatibility guard was relaxed.
- The Linux installer passed against that database. Preview planned two messages; apply imported both. A second apply returned `up_to_date`.
- Codex transcript SHA-256 remained unchanged. Database and pre-update backup integrity both returned `ok`.
- After restarting the real server, official `t3 thread list --json` and `t3 thread show --json` returned the imported conversation and its synthetic answer.
- With that server running, the installed launcher returned `deferred_t3_running` without syncing.

### Limits

WSL2 Linux userspace and the official standalone x64 server were tested. A physical Linux laptop, AppImage graphical window, desktop trust prompts, ARM64, Nix, sandboxed Flatpak/Snap, and an actual systemd-installed T3 service were not validated. The guard checks the service process rather than its service unit; background-handle tests and real foreground server checks do not certify every service configuration. At the 1.2.0 release macOS was unsupported; see the 1.3.0 results above. No claim is made about other T3 schemas. Automated CI does not replace real application validation.

## Historical Windows 1.1.0 validation

Release target: `v1.1.0-windows-preview`.

## Local checks

- 30 synthetic sync tests passed, including deterministic SQLite handle closure and rollback.
- 11 project/import tests passed: current membership, initial thread/provider/runtime mapping, duplicate prevention, project moves, source/index changes, ambiguity, archived/subagent filtering and deleted/native-owned chat guards.
- 8 streaming/cache tests passed: large ignored strings with bounded allocations, Unicode chunk boundaries, incremental parsing, rewrite detection, partial tails, corrupted caches, invalid UTF-8 and selected-container budgets.
- 4 Windows installer tests passed under Windows PowerShell 5.1.
- 1 distribution test passed: the ZIP contains exactly the public allowlist, includes both MIT notices, normalizes CMD line endings, excludes local config/database files, and has valid internal/external checksums.
- Python compilation and JavaScript/PowerShell syntax checks passed.
- Public source was scanned for the originating user's private paths, email address, credential patterns and private-key headers; no matches were found.

The installer tests use a schema-only database and synthetic Codex records. They cover preview without mutation, Unicode/space-containing paths, app discovery, installation/reinstallation from the extracted release ZIP, automatic dedicated shortcut creation, existing desktop/app-folder shortcut redirection and backups (including same-named icons with identical backup timestamps), preservation of custom arguments and unrelated shortcuts, and rejection of unsupported T3 versions before installation.

## Actual T3 validation

The Windows sync core was exercised against T3 Code 0.1.9, migration 81. It was first checked on an isolated copy, then through the installed T3 CLI after applying an update with a verified backup. The latest message matched, database integrity returned `ok`, and the next sync plan contained zero additions.

The 1.1.0 path was checked with a local transcript larger than 2 GiB and an isolated T3 database. Selected records were under 1 MiB; compressed caches for the tested projects occupied about 0.5 MiB. Initial import produced a third chat in its current project, and a subsequent plan contained zero additions/events. This is one measured local workload, not a general storage or performance guarantee.

After backup and installation, the real T3 0.1.9 server's official `thread list` returned all three chats in the target project and `thread show` decoded the imported chat as idle/settled with 200 messages plus an omission notice. Live database and backup integrity checks returned `ok`. A later read parsed only the newly appended portion while verifying the large cached prefix. No new provider/model turn was started during validation.

This documents a limited tested environment, not compatibility with every Windows/T3 installation. At the 1.1.0 release, Linux and macOS were not supported; the 1.2.0 Linux results are recorded above. The GitHub workflow provides additional synthetic Windows test coverage; a green run does not substitute for actual T3 compatibility validation.

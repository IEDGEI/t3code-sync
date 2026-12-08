# Changelog

## 1.6.0 — Repeated native Codex handoffs

- Make Windows `Install.cmd` enable Live mode by default, replace older intervals with 300 seconds, preserve pairing ports and restart the recognized idle host. Keep `-Offline` as an explicit option; verify the actual ZIP installer and a live 60-second upgrade.

- Reconcile completed native T3 conversations with their shared Codex source using strong thread/turn/item identities and matching text. Preserve native messages, runs and tool output; append only missing messages, including verified gaps between turns.
- Keep streaming, unfinished/failed/interrupted, forked, divergent, ambiguous and workspace-mismatched histories protected. Extend snapshot guards to run state and timeline positions.
- Reserve verified item positions in the server transaction so live EventSink normalization does not place new Codex replies before native T3 runs.
- Pass the configured Codex home to the default T3 provider on launch. Preserve the existing 300-second interval and desktop/server lifetime.
- Add a no-model-API test with actual T3 and Codex runtimes, repeated handoffs, two live clients and a T3-created conversation; add identity, divergence, incomplete-tail, partial-batch and ordering regressions.

## 1.5.1 — Desktop-coupled live host

- Start live sync through the PC desktop shortcut and stop after its last T3 window closes. Minimized windows keep the host alive; active T3 runs defer shutdown until completion. Keep the independent background mode as an explicit option.
- Check completed Codex replies on startup and every 5 minutes (300 seconds) by default. All clients still connect to the same host; processing large histories can take longer. Native T3 conversations use their normal live connection without waiting for this check.
- Remove only the updater-owned login startup shortcut in desktop mode, preserve the existing localhost port on preparation, and document the difference from the published 1.5.0 ZIP.
- Retry transient Windows runtime-file locks during startup and clean up the owned child on failed startup.

## 1.5.0 — Optional Windows live host

- Add a private pinned T3 0.1.14 server copy and an opt-in Windows background host. Preserve the original T3 installation and offline launch mode.
- Apply completed Codex messages, eligible new imports, project moves and archive events inside T3’s own transaction and publication path. Connected clients receive updates without restarting.
- Add login startup, desktop pairing, existing-shortcut delegation and reversible setup. Use authenticated T3 Connect for other devices; do not open firewall ports.
- Verify two simultaneous WebSocket clients, background start/reuse/stop, read-only planning, snapshot races, source completion, backups and idempotence. Normalize timestamp precision to T3’s millisecond storage.
- Retain the latest 20 live backups by default; leave offline/manual backups unchanged.

## 1.4.0 — Archive removed Codex imports

- Mirror verified Codex chat removal/archival and removed projects using T3 archive events and projections. Keep messages and pre-sync backups; never delete source history.
- Persist a local source-index identity and project-membership baseline. Bootstrap older imports only with a matching live source anchor; refuse deletion inference for unreadable sources, changed indexes or invalid baselines.
- Preserve chats continued in T3, native chats, ambiguous provider ownership and their projects. Move chats reassigned to a surviving Codex project instead of archiving them. Do not resurrect archived imports.
- Add `auto_archive: false` as an optional setting and preserve it during reinstall. Report chat/project archive and preservation decisions.
- Test archive semantics on migrations 81/130 and with the official Windows T3 0.1.14 server after restart. Project events are applied in their commit transaction independently of the thread projection checkpoint.
- Include the 1.3.3 fair-batch and backup-lock fixes in this Windows release; document why deletion and newer replies previously appeared unchanged.

## 1.3.3 — Share existing-chat updates across the batch

- Allocate the 500-message batch across existing chats with pending additions, then reuse unused shares. A large early backlog no longer consumes the entire batch ahead of a later chat. Report remainingMessages per existing chat.
- Keep source order and exact message identities, completed-turn filtering, native-activity refusal, backups and schema checks unchanged.
- Prevent prepared writes from taking an exclusive rollback-journal lock before the parent backup by disabling cache spilling on the writer connection. Full-batch regression tests cover backup completion, fair allocation and duplicate prevention.

## 1.3.2 — Fill title-only Codex imports

- Seed completed history into an existing empty Codex link only when source/project ownership matches and no native messages, runs, runtime, forks or activity events exist.
- Preserve thread identity, title, approval mode and provider connection; mark the history as imported so T3 displays runless items. Prioritize empty links before existing-chat catch-up within the 500-message batch limit.
- Add seven regressions covering safe fill, append/idempotence, activity and ownership refusal, rollback, and the 200-message cap. Extend official Windows T3 acceptance with the empty-import case.

## 1.3.1 — Windows T3 0.1.14 compatibility

- Add a separately pinned migration-130 profile while retaining migration-81 support. Validate derived timeline count tables and count/search triggers before writing and again inside the transaction.
- Test new imports, appended turns, search indexing, item counts, duplicate prevention, verified backups, rollback and missing-trigger/future-migration refusal against the official 0.1.14 schema.
- Run the official Windows 0.1.14 server in isolated native acceptance locally and in Windows CI. Read imported and appended answers through T3's own CLI after restart.
- Publish an updated Windows ZIP. Linux and macOS published packages retain their 1.3.0 / T3 0.1.9 verification scope.

## 1.3.0 — macOS preview added

- Add a macOS installer with app-bundle discovery, explicit custom paths, read-only preview, upgrades and owned-file uninstall.
- Generate a locally ad-hoc-signed AppleScript application in `~/Applications` and a Desktop link automatically. Preserve original T3 apps and Dock entries.
- Check native executable identities, selected app/helper bundles, recorded runtime PIDs and open database handles; refuse writes on ambiguous or restricted inspection.
- Package a Mac ZIP with executable `Install.command`, LF line endings and public allowlists/checksums.
- Add native Intel/Apple Silicon macOS CI, real Launch Services activation tests and opt-in acceptance with the official T3 0.1.9 Apple Silicon server. Keep the pinned migration/schema unchanged.
- Document Mac installation, custom locations, complete app/server exit and checks on a user's own Mac. See VERIFICATION.md for actual results and GUI limitations.
- Protect unrelated files and symlinked destinations, reject installation inside the original T3 app, serialize installation/removal with sync, and restore the old launcher if app replacement fails.
- Extend acceptance tests to native Intel and ARM64 official desktop apps, opening the settled chat and checking the newly synchronized answer in the actual window.

## 1.2.0 — Windows and Linux preview

- Add a Linux installer/uninstaller, application-menu entry and optional desktop entry, with explicit executable arguments and custom data paths.
- Detect Linux desktop/AppImage processes, visible background services, open database handles and recorded server PIDs; refuse writes when ownership is ambiguous or inspection is restricted.
- Test Linux cross-process locking, case-sensitive project selection, Unicode/space/special-character paths, extracted-package upgrades and preservation of user data on uninstall.
- Select the native Node executable on Linux instead of accidentally using Windows Node through WSL interop.
- Publish a Linux tar.gz alongside the Windows ZIP, checksums and Linux CI. Keep the T3 0.1.9 / migration-81 schema gate unchanged.
- See VERIFICATION.md for actual checks and outstanding desktop/packaging coverage.

## 1.1.0 — Windows preview

- Import missing Codex user chats into existing active T3 projects using current Codex membership, including moved chats whose original transcript names an older folder.
- Correct eligible imported chats' project links and resume directories without creating duplicate native-thread owners.
- Stream large JSONL files with bounded field selection; cache compressed text and parser cursors, parse appended records incrementally, and verify source prefixes with SHA-256.
- Preserve partial tails, rescan changed/replaced/truncated sources and damaged caches, and keep preview read-only.
- Initialize canonical thread/provider events, runtime resume data and matching projections atomically with verified backups.
- Keep initial history to the first message and recent history, up to 200 messages, with an explicit notice for omitted earlier messages.
- Exclude archived/subagent sources, deleted T3 chats and ambiguous/native-owned matches; pause project moves for native T3 activity or branch/worktree settings.

## 1.0.3 — Windows preview

- Explain automatic desktop shortcut creation, which icons run sync, and the requirement to fully close T3 before launching.
- Document reinstalling the current ZIP to upgrade or repair an installed launcher, and checking sync status.
- Show the dedicated shortcut path in installer output and clarify the CMD completion message.
- Cover automatic redirection and backup of existing desktop/app-folder shortcuts while preserving custom arguments and unrelated shortcuts.
- Give shortcut backups unique filenames so same-named icons from different folders cannot overwrite one another within one clock tick.

## 1.0.2 — Windows preview

- Organize runtime code, scripts, tests and supporting documentation into folders.
- Keep a top-level installer in the release ZIP and verify installation from the extracted package.
- Fix CMD handling of parentheses in the success message and preserve installer failure exit codes.
- Remove the personal laptop installation guide from public source and packages.

## 1.0.1 — Windows preview

- Update existing imported Codex conversations before launching T3 Code.
- Keep Codex sources read-only and append newly settled visible text only.
- Guard against running T3 instances, source changes and unsupported database schemas.
- Back up and integrity-check the database before committing events and matching projections atomically.
- Provide a Windows installer with runtime/app discovery, custom data paths and shortcut backups.
- Use Unicode Shell links and explicitly closed SQLite connections across Windows locales and Python versions.
- Include a read-only preview command, a public-file-only ZIP builder and synthetic regression tests.
- Publish English/Korean documentation, recovery instructions and upstream MIT notices.

Compatibility: T3 Code 0.1.9, migration 81, pinned schema fingerprint. Windows only. Linux validation is planned on a laptop; macOS support is planned. Neither platform is currently supported.

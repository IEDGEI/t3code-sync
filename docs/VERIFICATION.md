# Release verification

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

WSL2 Linux userspace and the official standalone x64 server were tested. A physical Linux laptop, AppImage graphical window, desktop trust prompts, ARM64, Nix, sandboxed Flatpak/Snap, and an actual systemd-installed T3 service were not validated. The guard checks the service process rather than its service unit; background-handle tests and real foreground server checks do not certify every service configuration. macOS remains unsupported. No claim is made about other T3 schemas. Automated CI does not replace real application validation.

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

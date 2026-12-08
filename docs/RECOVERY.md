# Recovery and removing auto-sync

**Live mode:** first finish active T3 work, close its desktop window, and run `Disable-Live.cmd`. In 1.5.1 desktop mode, closing the last host-PC T3 window stops the server once T3 work finishes. Closing only a remote client does not stop it; 1.5.0 and explicit background mode also keep running independently. Follow [Live sync recovery](LIVE-SYNC.md#status-and-recovery) before restoring a database. Live backups are named `statev2-before-live-*.sqlite`; the restore steps below also apply to them. Live settings, including `auto_archive`, are in the installed `live-mode/config.json`.

## Automatic archiving

Version 1.4.0 archives eligible imported chats/projects removed in Codex. This hides them from normal lists without deleting their messages. To retain a T3 copy after removing its Codex original, add `"auto_archive": false` to the installed `config.json` before restoring the item. Keep valid JSON and use the boolean `false`, not a quoted string. Reinstallation preserves this setting. Starting T3 from its original executable also bypasses sync.

Use T3's archived-items view to restore a chat or project if that T3 version provides the control. Otherwise use the pre-sync database backup procedure below; it restores the entire database, not one item. Restoring a Codex original alone does not automatically unarchive its T3 copy.

`codex-autosync/archive-state.json` stores the local source identity and project bindings used to recognize removals. Keep it private with the reports and backups. A missing transcript is not removal evidence. A changed source index or invalid baseline prevents deletion inference for that run and establishes a fresh baseline after a successful sync.

## Restore a pre-sync database

1. Fully exit the T3 desktop app and stop any T3 background server or service using the same data directory. Do not replace a live SQLite database.
2. Make a separate recovery copy of the entire T3 `userdata` directory, including any `statev2.sqlite-wal` and `statev2.sqlite-shm` files. Keep it private.
3. Select a `statev2-before-sync-*.sqlite` backup from the auto-sync `backups` directory. Restoring it returns the entire T3 database to that time, including other chats changed since then.
4. Move the current `statev2.sqlite` and any associated `-wal`/`-shm` files into the recovery directory. Copy the selected backup into `userdata` as `statev2.sqlite`. Do not combine the restored database with the old WAL/SHM files.
5. Start T3 from its original executable to inspect the restored state without auto-sync. Keep both recovery copies until you have checked the result.

Default T3 data directory: `%USERPROFILE%\.t3\userdata`.

Default auto-sync backup directory: `%USERPROFILE%\.t3\codex-autosync\backups`.

On Linux and macOS these defaults are `~/.t3/userdata` and `~/.t3/codex-autosync/backups`. The same stopped-app and WAL/SHM precautions apply.

Custom `T3CODE_HOME` installations use the corresponding `userdata` and `codex-autosync` subdirectories.

## Remove the launcher

On macOS, run `sh Install.command --uninstall` from the extracted Mac package, including `--install-dir /custom/path` if customized. Only owned generated apps/links and known program files are removed; conversation data, caches, logs and backups are retained. See [macOS guide](MACOS.md).

On Linux, run `sh Install.sh --uninstall` from the extracted package (`sh scripts/Install.sh --uninstall` from a source checkout). Include `--install-dir /custom/path` for a custom installation. Use `--preview` to inspect first. Only known program files and this installation's generated `.desktop` entries are removed; history, backups, logs and caches are preserved. Unrelated launchers remain untouched. The following shortcut restoration steps apply to Windows.

1. Start T3 using its original executable whenever you want to bypass auto-sync.
2. Restore any previous shortcuts from `codex-autosync\shortcut-backups`, or create a new shortcut to the original T3 executable.
3. Remove the **T3 Code (Auto Sync)** desktop shortcut if it is no longer needed.
4. The `tools\codex-autosync` program directory can then be removed. Keep `codex-autosync\backups` if you might need a database recovery later.

These steps remove the launcher only. They do not delete Codex conversations or undo messages already appended to T3. Use database recovery only when you explicitly intend to restore an earlier database state.

## Rebuild a transcript cache

With the auto-sync launcher stopped, remove its `codex-autosync\source-cache` directory if needed. The next launch reads Codex again and rebuilds the cache. This does not remove T3 messages or Codex history. Caches contain conversation text and should remain private alongside backups.

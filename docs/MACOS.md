# macOS preview

Requires macOS, Python 3.9+, Node.js **24.15+ recommended** (SQLite FTS5 is required), local Codex history and T3 Code 0.1.9 / migration 81 with the pinned database schema. Initialize T3 once and add your projects there first. No runtimes or T3 binaries are downloaded by the installer.

Download `T3-Codex-AutoSync-macOS.zip`, extract it, then run in Terminal:

```sh
cd /path/to/T3-Codex-AutoSync-macOS
sh Install.command --t3-app '/Applications/T3 Code (Beta).app' --preview
sh Install.command --t3-app '/Applications/T3 Code (Beta).app'
```

Use the actual name/path of your T3 application. With exactly one T3 app in `/Applications` or `~/Applications`, the installer can discover it; you can then double-click `Install.command`. If macOS blocks an unsigned downloaded script, review it and use Terminal as shown above; no global security setting needs changing. The locally generated launcher has an ad-hoc signature, not an Apple Developer ID or notarization.

Installation creates **T3 Code (Auto Sync).app** in `~/Applications` and a link on the Desktop. Original T3 apps and Dock icons remain unchanged. You can drag the new launcher to the Dock. Wait for Codex's final reply, quit T3 completely with **⌘Q** (including its background server), then open **T3 Code (Auto Sync)**. Closing a window alone may leave T3 running. This is pre-launch history synchronization, not live refresh or T3 application updates. It makes no AI/model calls and uses no AI tokens.

Program files default to `~/.t3/tools/codex-autosync`. You can delete the extracted download after successful installation; keep the installed program folder. Re-run the latest installer to upgrade. For a custom location, keep using the same `--install-dir` when upgrading; an unrelated launcher with the same name is preserved and causes an error.

Choose a dedicated installation folder outside the original T3 application. The installer rejects conflicting existing program files and symlinked destinations. Installation/removal pauses with an error if Auto Sync is busy; let it finish and rerun the installer. If replacing the generated app fails, the previous launcher is restored.

```sh
sh Install.command --t3-app '/Applications/Your T3.app' \
  --install-dir "$HOME/Tools/t3code-sync" --node-exe /opt/homebrew/bin/node
```

Options: `--t3-app`, `--node-exe`, `--install-dir`, `--t3-home`, `--codex-home`, `--applications-dir`, `--desktop-dir`, `--no-desktop`, `--preview`, `--uninstall`. `T3CODE_HOME` and `CODEX_HOME` override default data locations. Set `PYTHON=/full/path/to/python3` when invoking the shell installer to choose Python explicitly. T3's executable is read from its bundle's `CFBundleExecutable`, so renamed bundles work. Application installation does not write either conversation database.

The guard uses native process identity and `lsof` database handles. It detects the selected app/helpers and open background servers, defers sync while running, and refuses writes if inspection or recorded runtime ownership is ambiguous. Run everything as the same user in the same macOS login session. A launchd service that automatically restarts T3 must be stopped before synchronization. No process/service is terminated by the updater.

Inspect `~/.t3/codex-autosync/last-sync.json`: `synced` / `up_to_date` mean success, `deferred_t3_running` means T3 still runs, and `error` gives the refusal reason. Custom `--t3-home` changes this location. To inspect a plan without writing:

```sh
python3 "$HOME/.t3/tools/codex-autosync/autosync.py" --preview
```

To remove the launcher and installed program, extract the package again and run:

```sh
sh Install.command --uninstall
# Include --install-dir /your/custom/path if you customized it.
```

Codex/T3 data, sync backups, caches and logs are retained. See [recovery](RECOVERY.md). Read [verification](VERIFICATION.md) for the exact checks and outstanding limitations. Intel and Apple Silicon require native Python/Node installations; Rosetta and every macOS release are not assumed compatible.

## Check on your own Mac

1. Finish a harmless Codex chat in an existing matching T3 project. Quit T3 and its server.
2. Run the installed `autosync.py --preview`; confirm the planned additions. Check `last-sync.json` after launching the new app.
3. Confirm the chat appears in T3, including the completed answer. Quit/reopen through the same launcher; it should report `up_to_date` without duplicates.
4. With T3 still running, open the launcher again; expect `deferred_t3_running` and no sync writes. Quit T3 fully for the next update.

Do not share databases, transcripts, caches or backups in bug reports. Review logs for private paths/titles before sharing.

# Linux preview (1.2.0)

Linux support is available for local Codex history and T3 Code 0.1.9 / migration 81 with the pinned schema. The launcher uses Python 3.9+ and Node.js 22.13+ with modern SQLite/FTS5. No additional Python/npm packages, model calls or cloud services are involved.

Use the tested **Node.js 24.15 or newer** runtime. Stock Node 22.13 has no SQLite FTS5 module and is rejected before installation; checking only its version would be insufficient.

## Install

1. Start T3 once and add your project folders. Local Codex history must already exist at `~/.codex` (or `CODEX_HOME`).
2. Download and extract `T3-Codex-AutoSync-Linux.tar.gz` from the [1.2.0 preview release](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.2.0-preview).
3. Run the installer as your normal user, without sudo:

```sh
cd T3-Codex-AutoSync-Linux
sh Install.sh --t3-exe "$HOME/Applications/T3-Code-0.1.9-x86_64.AppImage" --preview
sh Install.sh --t3-exe "$HOME/Applications/T3-Code-0.1.9-x86_64.AppImage"
```

Use your actual executable path. An AppImage must already be executable and usable on your distribution; the installer does not install FUSE or repair the app. A standalone `t3` binary or unpacked desktop executable can also be selected. If omitted, the installer looks for `t3code`, `t3-code`, then `t3` on PATH. Specify the path when several installations exist. Python and Node are recorded as absolute paths so the menu launcher does not depend on your interactive shell PATH.

The installer creates **T3 Code (Auto Sync)** in your applications menu using `$XDG_DATA_HOME/applications` (default `~/.local/share/applications`). Add `--desktop-dir "$HOME/Desktop"` for an additional desktop file; use the actual localized desktop directory. Your desktop may require you to mark it trusted/allow launching. Original launchers are unchanged.

Wait for Codex's final reply, fully close T3 and its background server, then use **T3 Code (Auto Sync)**. The standalone server variant starts the configured binary; its browser-opening behavior is controlled by T3. No background watcher or system service is installed.

Other options: `--node-exe`, `--t3-home`, `--codex-home`, `--install-dir`, `--applications-dir`, `--desktop-dir`, `--preview`. To choose Python, invoke `python3 /path/to/scripts/install_linux.py ...` or set `PYTHON=/path/to/python3` when running `Install.sh`. `T3CODE_HOME` and `CODEX_HOME` override default data folders. Repeat `--t3-arg=VALUE` for executable arguments; arguments are passed directly, without a shell.

```sh
sh Install.sh --t3-exe /opt/t3/t3 --t3-arg=--no-browser
python3 "$HOME/.t3/tools/codex-autosync/autosync.py" --preview
```

The installer checks the database read-only. It does not import conversations or start T3. Updating the repository alone does not update an installed launcher: rerun `Install.sh` with the same options to upgrade.

## Running processes and permissions

The guard checks `/proc` for the selected executable, AppImage identity, T3 processes, open handles to the selected SQLite database and its recorded server PID. It covers visible same-user background services as well as desktop processes. A stale PID belonging to an unrelated non-runtime process is ignored; ambiguous Node/Bun/Electron ownership or unreadable process information blocks writes. A T3 process using another data directory may conservatively defer sync too. Nothing is killed automatically.

Run the launcher as the same user and in the same Linux PID namespace as T3. Container/Flatpak/Snap sandboxes, hidden `/proc` processes, root-owned services, Nix wrappers and other packaging have not been certified. Do not share the live database across containers or machines. The Linux build does not sync Windows T3 data across WSL.

Linux project matching preserves case: `/work/App` and `/work/app` are different projects. Paths containing spaces and Korean text are tested. Existing Windows drive and UNC normalization is retained.

## Status and removal

Default program path: `~/.t3/tools/codex-autosync`. Reports, private caches and verified backups: `~/.t3/codex-autosync`. Inspect `last-sync.json` for `synced`, `up_to_date`, `deferred_t3_running` or `error`.

From an extracted package or source checkout:

```sh
sh Install.sh --uninstall --preview
sh Install.sh --uninstall
# Use --install-dir /custom/program/path if you customized the installation.
```

Uninstall removes only known program files and launchers carrying this installation's ownership marker. Unrelated launchers, Codex/T3 history, sync backups, logs and caches remain. For database restoration, follow [RECOVERY.md](RECOVERY.md).

## Validation scope

See [VERIFICATION.md](VERIFICATION.md) for the tested environments and results. The preview is not a claim that every Linux desktop or packaging format has been validated. macOS remains unsupported.

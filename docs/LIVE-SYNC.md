# Live sync on Windows (preview)

Live mode keeps a T3 server running on the computer that has the local Codex chats. Multiple T3 clients connect to that same server. A completed Codex reply then appears on connected clients without restarting their windows. It does not copy Codex account data to other computers.

## 한국어 빠른 적용

1. **Codex 기록이 있는 Windows PC**에서 1.5.0 Windows ZIP의 `Install.cmd`를 실행합니다.
2. T3를 **한 번 완전히 종료**하고 `Enable-Live.cmd`를 실행합니다. 현재 지원 대상은 **Windows x64용 T3 0.1.14**입니다. 다른 서버 파일에서는 설치를 중단합니다.
3. 바탕화면의 **T3 Code (Live Sync)**와 Windows 로그인 시 자동 실행 항목이 만들어집니다. 처음 열리는 T3에서 이 PC의 백그라운드 서버 연결을 완료합니다. 기존 Auto Sync 바로가기도 백그라운드 서버를 열도록 연결됩니다.
4. PC의 T3에서 **Settings → Sharing & access → T3 Connect**를 켜고 로그인합니다. 다른 기기의 T3에서도 **같은 T3 Connect 계정**으로 로그인하고 **이 PC의 환경**을 선택합니다. 이미 같은 환경에 연결돼 있다면 다시 가져올 필요가 없습니다.
5. Codex에서 답변을 완료하면 보통 다음 확인 주기에 두 화면이 갱신됩니다. **기본 확인 간격은 30초**이며, 큰 기록을 처음 처리하거나 백업하는 동안 더 걸릴 수 있습니다. PC T3 창과 다른 기기의 T3를 매번 재시작할 필요가 없습니다.

PC는 켜져 있고 절전 상태가 아니어야 합니다. T3 창을 닫아도 서버는 유지되지만 Windows 로그아웃·종료 시에는 중단됩니다. 자동 시작은 Windows 로그인 시에 실행됩니다. 동기화 자체는 모델을 호출하지 않아 AI 토큰을 사용하지 않습니다.

원격 기기의 별도 로컬 프로젝트를 선택하면 해당 기기의 이전 복사본이 보입니다. 두 기기 모두 **같은 PC 환경**을 선택해야 합니다. 이 기능은 독립된 두 T3 DB를 복제하거나 합치는 기능이 아닙니다. T3 Connect 계정 연결은 T3의 공식 인증 화면에서 진행합니다.

`Install.cmd`만 실행하면 기존의 **실행 전 갱신** 방식입니다. Live mode는 `Enable-Live.cmd`로 별도 활성화해야 합니다. 기존 방식에서는 여전히 **Codex 답변 완료 → T3 완전 종료 → Auto Sync 실행**이 필요합니다.

## Install and connect

Run `Install.cmd`, fully exit T3 once, then run `Enable-Live.cmd` on the Windows computer containing Codex's local history. Setup makes a private copy of the verified server, disables the desktop app's local server, starts the background host, and opens an official one-time localhost pairing link. The desktop becomes a client of that host. A sign-in startup shortcut keeps the host independent of the desktop window.

Enable **Settings → Sharing & access → T3 Connect** on the host and sign in. On other devices, use the same T3 Connect account and select this host environment. The installer does not sign in for you, open firewall ports, or enable an unauthenticated listener. The official [remote access guide](https://github.com/pingdotgg/t3code/blob/v0.1.14/docs/user/remote-access.md) describes pairing and account setup.

For a custom existing installation:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\live.ps1 -ConfigPath 'D:\Tools\t3-sync\config.json'
```

Use `-PrepareOnly` to build the server copy without changing desktop settings or starting it. `-PythonExe` selects Python explicitly. Setup copies the running code into `<existing install>\live-mode`; keep that installed folder. The extracted ZIP may be removed after activation, but retain/download a ZIP to run `Disable-Live.cmd` later.

If localhost pairing was dismissed, run:

```powershell
python "$env:USERPROFILE\.t3\tools\codex-autosync\live-mode\live_host.py" --pair-desktop
```

To upgrade an already enabled live host, finish T3 work, close the desktop window, run `Disable-Live.cmd`, then run the new `Install.cmd` and `Enable-Live.cmd`. `Install.cmd` alone preserves the existing live configuration and does not replace a running server.

## What is synchronized

- Completed messages in unchanged imported chats; unfinished replies wait for completion.
- Missing chats in already registered matching T3 projects, and eligible title-only imports.
- Codex chat/project removal through T3 archive events; message text is retained.
- Project moves when the original reconciliation rules permit them.
- Fair batches of up to 500 messages, with later cycles processing remaining messages.

Chats continued inside T3 or otherwise changed there are preserved and skipped. This is Codex → T3 synchronization. New T3 messages are not written back into Codex.

The bridge uses T3's own server transaction, event writer and live event publication. It takes thread locks, verifies the database snapshot again inside the transaction and backs up before writes. It never relaxes the offline updater's running-server guard. The original installed T3 archive is unchanged.

The compatibility pin currently accepts only the verified Windows x64 T3 0.1.14 server module and matching database schema. A changed T3 executable stops a new background-host launch until a compatible live runtime is prepared. Live mode has not been verified on ARM Windows, macOS or Linux; those releases retain their existing behavior. The server copy and native dependencies require additional disk space; backups also grow with database size. Live mode keeps its latest 20 verified backups (`live_backup_count`, minimum 2); offline and manual backups are retained.

## Status and recovery

The existing state folder contains `last-live-sync.json` (latest counts/status), `live-host.json` (host process status), and `live-host-error.json` (launcher failures). They contain no message bodies or pairing credentials. A bounded transcript-tail check avoids rescanning multi-GB histories for every unfinished tool output; a full reconciliation is also retried periodically.

`status: error` or `retry_t3_changed` means the next cycle will retry. `up_to_date` can include a `skipped` count for histories protected by the reconciliation rules. The offline preview command can show detailed skip reasons without changing data.

To return to the original launch-before-sync mode, finish any T3 run, close the T3 window, and run `Disable-Live.cmd`. The updater stops only its own background host, restores the former local-environment preference and original launcher configuration, and removes its live startup/desktop shortcuts. Chats, Codex history, server copy and backups are retained. An active T3 run prevents stopping the host.

Acceptance testing uses an isolated official server and two simultaneous authenticated WebSocket clients. It verifies new messages without reconnection, duplicate prevention, new imports, automatic archiving, backup integrity, and the background host start/reuse/stop lifecycle. This does not certify an individual user's network or their second physical device; verify that both clients select the same host after setup.

# Live sync on Windows (preview)

Live mode keeps a T3 server running on the computer that has the local Codex chats. Multiple T3 clients connect to that same server. A completed Codex reply then appears on connected clients without restarting their windows. It does not copy Codex account data to other computers.

Version **1.5.1** defaults to a desktop-coupled host with a **5-minute (300-second)** check interval. Version 1.5.0 used sign-in startup/background lifetime and a 30-second interval. Existing installations retain their settings until explicitly upgraded using the steps below.

## 한국어 빠른 적용

1. **Codex 기록이 있는 Windows PC**에서 1.5.1 Windows ZIP의 `Install.cmd`를 실행합니다. 기존 Live mode 설치는 아래 업데이트 순서를 먼저 확인하세요.
2. T3를 **한 번 완전히 종료**하고 `Enable-Live.cmd`를 실행합니다. 현재 지원 대상은 **Windows x64용 T3 0.1.14**입니다. 다른 서버 파일에서는 설치를 중단합니다.
3. 바탕화면의 **T3 Code (Live Sync)**가 만들어집니다. 처음 열리는 T3에서 이 PC의 서버 연결을 완료합니다. 기존 Auto Sync 바로가기도 같은 서버를 열도록 연결됩니다. 기본 설정에서는 PC T3 창과 서버가 함께 실행되며, 이 도구가 만들었던 로그인 시 서버 자동 실행 항목은 제거됩니다.
4. PC의 T3에서 **Settings → Sharing & access → T3 Connect**를 켜고 로그인합니다. 다른 기기의 T3에서도 **같은 T3 Connect 계정**으로 로그인하고 **이 PC의 환경**을 선택합니다. 이미 같은 환경에 연결돼 있다면 다시 가져올 필요가 없습니다.
5. PC T3를 켜 둔 상태에서 Codex 답변이 완료되면 두 화면이 자동 갱신됩니다. **서버 시작 시 한 번 확인하고 이후 기본 5분(300초) 간격**으로 확인합니다. 큰 기록을 처리하거나 백업하는 동안 더 걸릴 수 있습니다. 작성 중인 Codex 답변을 한 글자씩 전송하는 기능은 아닙니다. PC·노트북의 T3에서 직접 진행하는 대화는 T3 연결을 통해 바로 표시되며 이 확인 간격을 기다리지 않습니다. 두 기기의 T3를 매번 재시작할 필요가 없습니다.

PC는 켜져 있고 절전 상태가 아니어야 합니다. **마지막 PC T3 창을 닫으면 약 3초 뒤 서버도 종료되고 다른 기기의 연결도 끊깁니다.** T3 자체에서 진행 중인 작업이 있으면 끝날 때까지 기다립니다. 최소화한 창은 열린 것으로 취급합니다. Codex만 켜 둔 상태에서는 서버가 켜지지 않습니다. 다시 PC T3 바로가기를 열면 서버가 시작되고 완료된 기록을 확인합니다. 동기화 자체는 모델을 호출하지 않아 AI 토큰을 사용하지 않습니다.

원격 기기의 별도 로컬 프로젝트를 선택하면 해당 기기의 이전 복사본이 보입니다. 두 기기 모두 **같은 PC 환경**을 선택해야 합니다. 이 기능은 독립된 두 T3 DB를 복제하거나 합치는 기능이 아닙니다. T3 Connect 계정 연결은 T3의 공식 인증 화면에서 진행합니다.

`Install.cmd`만 실행하면 기존의 **실행 전 갱신** 방식입니다. Live mode는 `Enable-Live.cmd`로 별도 활성화해야 합니다. 기존 방식에서는 여전히 **Codex 답변 완료 → T3 완전 종료 → Auto Sync 실행**이 필요합니다.

## Install and connect

Run `Install.cmd`, fully exit T3 once, then run `Enable-Live.cmd` on the Windows computer containing Codex's local history. Setup makes a private copy of the verified server, disables the desktop app's local server, starts the host, and opens an official one-time localhost pairing link. The desktop becomes a client of that host. The default lifetime is tied to visible T3 windows, including minimized windows; the updater removes only its own old sign-in startup shortcut. Closing the last window stops its own server after a short grace period and once active T3 runs finish. Window inventory failures keep the server running rather than guessing that the app closed.

Always open the PC through **T3 Code (Live Sync)** or a connected **Auto Sync** shortcut. Launching the original executable directly cannot start a stopped live host. Both PC and remote clients must select the same PC environment.

Enable **Settings → Sharing & access → T3 Connect** on the host and sign in. On other devices, use the same T3 Connect account and select this host environment. The installer does not sign in for you, open firewall ports, or enable an unauthenticated listener. The official [remote access guide](https://github.com/pingdotgg/t3code/blob/v0.1.14/docs/user/remote-access.md) describes pairing and account setup.

For a custom existing installation:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\live.ps1 -ConfigPath 'D:\Tools\t3-sync\config.json'
```

Use `-PrepareOnly` to build the server copy without changing desktop settings or starting it. `-PythonExe` selects Python explicitly. Setup copies the running code into `<existing install>\live-mode`; keep that installed folder. The extracted ZIP may be removed after activation, but retain/download a ZIP to run `Disable-Live.cmd` later.

To retain the independent background server and sign-in startup instead, add `-Background` to `scripts/live.ps1`. This sets `live_host_lifetime` to `background`; the default is `desktop`. Older configurations without this key retain their background behavior. Changing an existing host's lifetime or polling interval requires restarting that host. A desktop-mode host with no window ever opened stops after a 90-second startup allowance. The manual `live_host.py --stop` command remains available and refuses to interrupt an active T3 run.

If localhost pairing was dismissed, run:

```powershell
python "$env:USERPROFILE\.t3\tools\codex-autosync\live-mode\live_host.py" --pair-desktop
```

To upgrade an already enabled live host, finish T3 work, close the desktop window, run `Disable-Live.cmd`, then run the new `Install.cmd` and `Enable-Live.cmd`. `Install.cmd` alone preserves the existing live configuration and does not replace a running server.

**기존 1.5.0 Live mode 업데이트:** 진행 중인 T3 작업 완료 → PC T3 완전 종료 → 새 ZIP의 `Disable-Live.cmd` → `Install.cmd` → `Enable-Live.cmd` 순서로 실행하세요. 사용자 지정 설치 폴더는 `scripts/live.ps1 -ConfigPath ... -Disable`, 설치기의 기존 경로 옵션, `scripts/live.ps1 -ConfigPath ...` 순서로 지정합니다. 새 설정은 창 연동과 5분 확인이며, 기존 연결 포트와 대화는 유지됩니다.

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

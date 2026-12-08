# Live sync on Windows (preview)

Version **1.6.0** enables a desktop-coupled Live host through **Install.cmd** by default. New and upgraded installations check on startup and every **5 minutes (300 seconds)**. Older 30/60-second settings are replaced by 300 seconds during this installation. Original T3 files are unchanged.

## 한국어 빠른 적용

1. Codex 기록이 있는 **Windows x64 T3 0.1.14 PC**에서 진행 중인 T3 작업을 끝내고 T3 창을 완전히 닫습니다.
2. 1.6.0 Windows ZIP을 풀고 **Install.cmd**를 실행합니다. 새 설치와 업그레이드 모두 Live mode와 300초 설정이 자동 적용됩니다. 별도 `Enable-Live.cmd` 실행은 필요하지 않습니다.
3. 새 설치의 공식 로컬 연결 화면을 완료합니다. 바탕화면의 **T3 Code (Live Sync)** 또는 연결된 **Auto Sync**로 PC T3를 사용하세요.
4. T3의 **Settings → Sharing & access → T3 Connect**에서 로그인하고, 다른 기기에서도 같은 계정과 **같은 PC 환경**을 선택합니다.
5. PC T3를 켜 두면 완료된 Codex 답변을 시작 시와 5분 간격으로 확인해 여러 화면에 반영합니다. 큰 기록·백업은 시간이 더 걸립니다. T3 자체 답변은 기본 실시간 연결로 표시됩니다.

마지막 PC T3 창을 닫으면 약 3초의 대기와 T3 작업 완료 후 서버·원격 연결이 종료됩니다. 최소화하면 유지됩니다. PC 절전을 해제하세요. 독립된 기기의 로컬 프로젝트를 선택하면 다른 기록이며, 두 DB를 합치지는 않습니다. 동기화 자체는 모델 API를 호출하지 않습니다.

기존 설치의 연결 포트와 데이터 경로는 유지합니다. 설치기는 자신이 관리하는 대기 중 서버만 종료하고 새 코드로 다시 시작합니다. 열린 PC 창이나 진행 중 작업은 먼저 끝내야 합니다. 사용자 지정 경로는 같은 옵션으로 다시 지정하세요. 실행 전 갱신만 원하면 Live mode를 끈 뒤 `Install.cmd -Offline`을 사용합니다.

## Install and connect

Finish T3 work, fully close the PC T3 windows, then run the new ZIP's `Install.cmd`. It checks the exact T3 0.1.14 server and database, installs the private live server, configures **300 seconds**, creates the shortcuts and starts the host. A fresh install opens an official local pairing link. An upgrade keeps the existing port and data paths and restarts only its recognized idle host. An active run or visible PC T3 window stops installation before file changes.

Always open the PC through **T3 Code (Live Sync)** or a connected **Auto Sync** shortcut. Directly launching the original executable cannot start a stopped live host. Every remote client must select the same PC environment. Enable **Settings → Sharing & access → T3 Connect** and sign in; setup does not sign in, open firewall ports or enable an unauthenticated listener. See the official [remote access guide](https://github.com/pingdotgg/t3code/blob/v0.1.14/docs/user/remote-access.md).

For a custom installation or upgrade:

```powershell
.\Install.cmd -InstallDir 'D:\Tools\t3-sync' -T3Exe 'D:\Apps\T3 Code (Beta).exe'
```

`-T3Home`, `-CodexHome`, `-PythonExe`, `-NodeExe`, and `-ShortcutDir` select custom paths. Reuse previous values on upgrades. `-Preview` checks without changing files or stopping the host. `-NoLaunch` installs/starts it without opening the desktop or pairing UI; a desktop-mode host without a window stops after its 90-second startup allowance. Keep the installed folder; the extracted ZIP may be removed after installation.

The default lifetime is `desktop`: minimized windows count as open, and its last window closing stops the host once active T3 work finishes. To choose the independent background/sign-in mode, close T3 and run `scripts/live.ps1 -ConfigPath 'D:\Tools\t3-sync\config.json' -Background`. Advanced `-PrepareOnly` creates the server copy without activation. `Enable-Live.cmd` remains available for enabling an existing offline install. `Disable-Live.cmd` reverts to the offline launcher; it does not remove history or backups.

If initial pairing was dismissed, run:

```powershell
python "$env:USERPROFILE\.t3\tools\codex-autosync\live-mode\live_host.py" --pair-desktop
```

## Continue in Codex

### Codex와 T3를 계속 번갈아 이어가기 (1.6.0)

이미 가져온 Codex 대화를 T3에서 **Codex 제공자**로 이어 쓰면, T3는 원래 Codex 대화 ID를 재개합니다. 같은 PC와 같은 Codex 저장 폴더를 사용하면 T3에서 추가한 사용자 메시지와 답변도 그 원본에 저장됩니다. 자동 갱신 도구가 T3 DB를 Codex DB에 역방향 복사하는 것은 아닙니다.

1. 원격 T3에서 **Codex가 있는 PC 환경**과 **기존에 가져온 대화**를 선택합니다. 원격 기기의 독립된 로컬 환경이나 새 대화를 선택하면 다른 기록입니다.
2. T3의 Codex 제공자와 PC Codex가 같은 저장 폴더를 사용해야 합니다. 기본값은 `%USERPROFILE%\.codex`입니다. 별도 `Home path`, `CODEX_HOME`, 계정·저장소를 지정했다면 실제 저장 위치를 확인하세요.
3. 같은 대화를 Codex에서 사용 중이라면 답변이 끝난 뒤 Codex를 종료하고 T3에서 이어갑니다. 한 대화를 두 앱에서 동시에 실행하지 않습니다.
4. 다시 Codex로 돌아갈 때는 **T3 답변 완료 → 마지막 PC T3 창 닫기 → 서버 종료 → Codex 재실행 → 원래 대화 열기** 순서로 사용합니다. 기본 창 연동 모드에서는 약 3초 후 서버가 종료됩니다. 원격 T3 창만 닫아서는 PC 서버가 종료되지 않습니다. `-Background` 모드는 별도로 `live_host.py --stop`을 실행해야 합니다.
5. 다시 T3로 돌아갈 때는 **Codex 답변 완료 → Codex 종료 → PC T3 전용 바로가기 실행 → 같은 PC 환경의 같은 대화 열기** 순서로 사용합니다. 서버 시작 시 새 Codex 기록을 반영합니다. 이후에는 기존의 5분 주기로 확인합니다. 이 순서를 반복할 수 있습니다. T3 서버가 이미 켜져 있었다면 그 주기 또는 PC T3 재시작을 기다려 새 답변이 표시된 뒤 이어가세요.

Codex를 다시 열기만 하면 T3가 보유한 쓰기 잠금까지 해제되는 것은 아닙니다. 다른 클라이언트에서 열려 있다는 오류가 나오면 T3 작업이 완료됐고 PC 서버도 종료됐는지 확인하세요. 기록 파일이나 잠금 파일을 직접 삭제하지 마세요. 이 이어받기는 5분 갱신 주기를 기다리는 방식이 아닙니다.

**변경점:** 이전 버전은 T3에서 한 번이라도 작업한 대화를 이후 갱신에서 무조건 제외했습니다. 1.6.0은 원본 대화 ID, 완료된 턴 ID, 답변 메시지 ID와 본문을 확인하고 이미 있는 메시지를 제외한 나머지만 추가합니다. T3 수신 시각과 Codex 기록 시각이 달라도 같은 원본 메시지면 중복 생성하지 않습니다. Live 서버가 메시지 순서를 다시 매기면서 새 답변을 예전 기록 사이에 넣던 문제도 함께 보완했습니다.

**보호 조건:** 진행 중·실패·중단된 T3 실행, 바뀐 원본이나 본문, 다른 제공자·작업 폴더, 분기·인계된 대화, 불명확한 메시지 연결은 추측해 병합하지 않고 보류합니다. T3의 메시지·도구 결과·실행 기록은 덮어쓰지 않으며 Codex DB에 직접 쓰지 않습니다. T3에서 처음 만든 Codex 대화도 같은 원본 ID가 연결되면 갱신할 수 있지만, Codex 사이드바의 특정 프로젝트에 자동 등록하는 기능은 별개입니다. 두 앱의 동시 실행을 병합하는 기능은 아닙니다.

### Requirements and validation

T3's Codex provider resumes the imported native thread ID. When both clients use the same PC and `CODEX_HOME`, native T3 turns are persisted in that Codex session. Finish work and release the current client's writer lock before resuming in the other client. In the default desktop lifetime mode, closing the last PC T3 window stops its host; closing only a remote client does not. Background mode requires stopping the host explicitly. Restart Codex and open the original chat after the host stops.

Version 1.6.0 reconciles completed native T3 turns by strong thread/turn/item references and matching text, rather than matching T3 receipt timestamps. It adds only missing source messages, preserves native runs and tool output, fills verifiable gaps, and reserves timeline positions inside the live transaction before EventSink publishes them. Busy, failed/interrupted, forked, divergent or ambiguous histories remain deferred. The default provider inherits the updater's configured `CODEX_HOME`; explicit T3 provider home overrides must still match it.

Actual Windows T3 0.1.14 and Codex 0.174.0 / desktop 0.174.0-alpha.17 are exercised by `scripts/verify_codex_handoff.py`, with repeated restarts, context checks, duplicate checks and two authenticated live subscribers. Canned responses come only from localhost; no external model API is called. See [verification scope](VERIFICATION.md). This checks the provider and desktop-bundled runtime, not a physical remote device or the Codex GUI. T3-created chats are not automatically assigned to a Codex desktop project by this tool. [T3 Codex provider documentation](https://github.com/pingdotgg/t3code/blob/v0.1.14/docs/user/providers-codex.md) and [Codex thread resumption](https://learn.chatgpt.com/docs/app-server#start-or-resume-a-thread) describe the native storage/resume mechanisms.

## What is synchronized

- Completed messages in unchanged imported chats; unfinished replies wait for completion.
- Missing chats in already registered matching T3 projects, and eligible title-only imports.
- Codex chat/project removal through T3 archive events; message text is retained.
- Project moves when the original reconciliation rules permit them.
- Fair batches of up to 500 messages, with later cycles processing remaining messages.

The updater imports missing Codex messages into T3 and never writes T3 messages back into Codex storage itself. T3's native Codex provider persists its turns in the shared original Codex session. Together these support repeated sequential handoffs. Completed native T3 chats are eligible only when their original identities and content can be proved; other changes remain protected. Automatic archiving still preserves chats with native T3 activity. See [Continue in Codex](#continue-in-codex).

The bridge uses T3's own server transaction, event writer and live event publication. It takes thread locks, verifies the database snapshot again inside the transaction and backs up before writes. It never relaxes the offline updater's running-server guard. The original installed T3 archive is unchanged.

The compatibility pin currently accepts only the verified Windows x64 T3 0.1.14 server module and matching database schema. A changed T3 executable stops a new background-host launch until a compatible live runtime is prepared. Live mode has not been verified on ARM Windows, macOS or Linux; those releases retain their existing behavior. The server copy and native dependencies require additional disk space; backups also grow with database size. Live mode keeps its latest 20 verified backups (`live_backup_count`, minimum 2); offline and manual backups are retained.

## Status and recovery

The existing state folder contains `last-live-sync.json` (latest counts/status), `live-host.json` (host process status), and `live-host-error.json` (launcher failures). They contain no message bodies or pairing credentials. A bounded transcript-tail check avoids rescanning multi-GB histories for every unfinished tool output; a full reconciliation is also retried periodically.

`status: error` or `retry_t3_changed` means the next cycle will retry. `up_to_date` can include a `skipped` count for histories protected by the reconciliation rules. The offline preview command can show detailed skip reasons without changing data.

To return to the original launch-before-sync mode, finish any T3 run, close the T3 window, and run `Disable-Live.cmd`. The updater stops only its own background host, restores the former local-environment preference and original launcher configuration, and removes its live startup/desktop shortcuts. Chats, Codex history, server copy and backups are retained. An active T3 run prevents stopping the host.

Acceptance testing uses an isolated official server and two simultaneous authenticated WebSocket clients. It verifies new messages without reconnection, duplicate prevention, new imports, automatic archiving, backup integrity, and the background host start/reuse/stop lifecycle. This does not certify an individual user's network or their second physical device; verify that both clients select the same host after setup.

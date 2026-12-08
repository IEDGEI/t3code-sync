# v1.6.0 preview — Codex ↔ T3 continuation with automatic 5-minute Live setup

Codex와 T3에서 같은 대화를 반복해서 이어갈 수 있도록 갱신을 보완했습니다. **이번 Windows ZIP은 `Install.cmd` 실행만으로 Live mode와 5분(300초) 간격을 적용합니다.** 새 설치뿐 아니라 이전 30초·1분 Live 설치도 300초로 변경합니다.

## 설치·업데이트

1. 진행 중인 T3 작업을 끝내고 **PC T3 창을 완전히 닫습니다.**
2. **T3-Codex-AutoSync-Windows.zip**을 풀고 **Install.cmd**를 실행합니다.
3. 새 설치는 공식 로컬 연결 화면을 완료합니다. 바탕화면 **T3 Code (Live Sync)** 또는 **Auto Sync**를 사용하세요.
4. 원격 T3에서는 같은 T3 Connect 계정과 **같은 PC 환경**을 선택합니다.

별도의 `Enable-Live.cmd` 단계는 기본 설치에 필요하지 않습니다. 기존 설치는 연결 포트와 데이터 경로를 유지하며 이 도구 소유의 대기 중 서버를 교체·재시작합니다. 사용자 지정 경로를 썼다면 같은 설치 옵션을 다시 지정하세요. [설치 상세](https://github.com/IEDGEI/t3code-sync/blob/main/docs/LIVE-SYNC.md#install-and-connect).

PC T3를 켜거나 최소화해 두면 서버가 유지됩니다. 마지막 창을 닫으면 작업 완료 후 서버·원격 연결도 종료됩니다. 서버 시작 시 한 번 확인하고 이후 **300초 간격**으로 완료된 Codex 기록을 확인합니다. 큰 기록의 처리 시간은 추가됩니다. T3 자체 대화는 기본 실시간 연결로 표시됩니다.

## 번갈아 이어쓰기

- **Codex → T3:** 답변 완료 → Codex 종료 → PC T3 바로가기 실행 → 같은 대화의 최신 답변을 확인하고 이어갑니다.
- **T3 → Codex:** 답변 완료 → PC T3 창 닫기 → 서버 종료 후 Codex 재실행 → 원래 대화를 엽니다.

같은 PC와 Codex 저장 폴더를 사용해야 합니다. 원격 T3 창만 닫으면 PC 서버의 쓰기 잠금이 남을 수 있습니다. 동시에 수정한 대화를 추측해서 합치지는 않습니다.

## 수정 사항

- T3에서 한 번 진행하면 이후 Codex 갱신을 중단하던 조건을 보완했습니다. 완료된 원본 대화·턴·메시지 ID와 본문을 검증해 새 기록만 추가합니다.
- 수신 시각 차이로 인한 중복과, Live 서버가 새 답변을 옛 기록 사이에 배치하던 문제를 보완했습니다.
- 기존 T3 작업·도구 결과를 보존합니다. 진행 중·실패·중단·분기·불명확한 기록은 보류합니다. Codex DB에는 직접 쓰지 않습니다.
- `-Offline`은 실행 전 갱신 전용 설치입니다. Live가 켜져 있으면 먼저 `Disable-Live.cmd`로 끄세요.

## 검증 범위

Windows x64 T3 **0.1.14**, Codex **0.174.0**, 데스크톱용 **0.174.0-alpha.17**에서 격리된 저장소로 확인했습니다. 기존 대화 왕복 3회, T3에서 새로 만든 대화, 총 10턴·20메시지, 두 인증 클라이언트 갱신을 검사했습니다. 실제 모델 API 대신 로컬 모의 응답을 사용했습니다.

배포 ZIP의 새 설치와 실행 중인 60초 Live 서버 업그레이드를 실행해 **300초 적용·포트 보존·서버 교체**도 확인했습니다. 다른 OS 공개 자산은 기존 1.3.0을 유지합니다. Codex GUI, 실제 두 번째 기기의 네트워크, 새 T3 대화의 Codex 프로젝트 자동 분류는 이 검사에 포함되지 않습니다. [검증 상세](https://github.com/IEDGEI/t3code-sync/blob/main/docs/VERIFICATION.md).

---

Windows x64 preview pinned to T3 0.1.14. `Install.cmd` now enables Live mode automatically with a **300-second interval**, including upgrades from older intervals. Close the PC T3 windows first; the installer preserves the pairing port and replaces only its own idle host. Repeated native Codex/T3 handoffs now reconcile verified identities and text without replacing native history. Use `-Offline` for launch-only sync. macOS/Linux assets remain at 1.3.0.

# 1.5.1 preview — Windows desktop lifetime and 5-minute Codex sync

PC T3를 켜면 서버도 시작되고, 마지막 PC T3 창을 닫으면 서버도 종료됩니다. 완료된 Codex 답변 확인 간격은 **5분(300초)**입니다. 서버 시작 시에도 한 번 확인합니다. T3에서 직접 진행하는 대화는 이 간격과 관계없이 연결된 화면에 바로 표시됩니다.

## 새로 적용하기

1. **T3-Codex-AutoSync-Windows.zip**을 내려받아 압축을 풀고 `Install.cmd`를 실행합니다.
2. PC T3를 완전히 종료한 뒤 `Enable-Live.cmd`를 실행합니다.
3. 바탕화면의 **T3 Code (Live Sync)** 또는 연결된 **Auto Sync**로 PC T3를 켭니다.
4. 다른 기기에서는 같은 T3 Connect 계정으로 로그인하고 **이 PC의 환경**을 선택합니다.

PC와 T3를 켜 두어야 합니다. 최소화하면 계속 동작하고, 마지막 PC T3 창을 닫으면 원격 연결도 끊깁니다. T3 자체 작업이 진행 중이면 완료 후 서버를 종료합니다. 큰 Codex 기록은 5분 확인 주기 외에 처리·백업 시간이 추가될 수 있습니다. 동기화 자체는 모델을 호출하지 않아 AI 토큰을 사용하지 않습니다.

## 기존 Live mode 업데이트

진행 중인 T3 작업 완료 → PC T3 완전 종료 → 새 ZIP의 **Disable-Live.cmd → Install.cmd → Enable-Live.cmd** 순서로 실행합니다. `Install.cmd`만 실행하면 기존 Live 서버가 교체되지 않습니다. 사용자 지정 설치 경로는 [상세 안내](https://github.com/IEDGEI/t3code-sync/blob/main/docs/LIVE-SYNC.md#install-and-connect)를 따르세요.

기존 연결 포트와 대화·백업은 유지합니다. 이전 버전의 이 도구가 만든 로그인 시 서버 자동 실행 항목을 제거하고, 창과 서버가 함께 실행되도록 전환합니다. 창과 무관하게 서버를 유지하려면 `scripts/live.ps1 -Background`를 사용합니다.

## 변경점

- 실제 T3 창을 확인해 최소화·여러 창·기존 창 재사용을 처리합니다.
- 마지막 창을 닫은 뒤 약 3초의 대기 후 이 도구가 시작한 서버만 종료합니다. 창 상태를 확인할 수 없으면 서버를 유지합니다.
- Codex 확인 기본 간격을 5분으로 변경합니다. 직접 진행하는 T3 대화에는 이 지연을 적용하지 않습니다.
- 업그레이드 시 기존 로컬 연결 포트를 유지합니다.
- Windows 시작 순간의 runtime 파일 잠금은 잠시 재시도하고, 시작 실패 시 자신이 실행한 서버를 정리합니다.
- 기존 대화 반영·누락 대화 가져오기·삭제 항목 자동 보관·백업 동작을 유지합니다. T3에서 이어서 작업한 대화는 충돌 방지를 위해 보존합니다.

## 검증 범위

이번 패키지는 **Windows x64 T3 0.1.14** 전용 Live mode 미리보기입니다. 변경된 서버 파일은 호환성 검사를 통과해야 합니다. Mac/Linux 공개 설치본은 기존 1.3.0을 유지하며, 이번 Windows Live mode의 다른 OS 검증을 주장하지 않습니다.

Windows 로컬 회귀 검사, 최소화·마지막 창 닫기·작업 완료 후 종료·설치 준비 검사, 공식 T3 서버와 두 인증된 WebSocket 클라이언트의 자동 반영 검증을 수행했습니다. 실제 PC T3 창 종료에 따른 서버 종료와 기존 바탕화면 아이콘을 통한 재시작도 확인했습니다. 두 번째 물리 기기의 계정·네트워크 연결은 별도 확인이 필요합니다. [검증 상세](https://github.com/IEDGEI/t3code-sync/blob/main/docs/VERIFICATION.md).

---

Windows x64 preview for the pinned T3 0.1.14 server. Live mode now starts through the PC T3 shortcut and stops after its last window closes, once active T3 work finishes. Minimized windows keep it running. Completed Codex replies are checked on startup and every **5 minutes (300 seconds)**; native T3 conversations use their normal live connection immediately. Existing live users should finish T3 work, close the PC window, then run **Disable-Live.cmd → Install.cmd → Enable-Live.cmd** from the new ZIP. Pairing ports and conversation data are retained. `-Background` preserves the independent host option. Mac/Linux release assets remain at 1.3.0.

# 1.5.0 preview — Windows live Codex sync

Codex 답변이 완료되면 T3를 매번 재시작하지 않아도 연결된 화면이 갱신됩니다. Codex 기록이 있는 Windows PC에 백그라운드 T3 서버를 두고, 다른 T3 클라이언트가 같은 서버를 보도록 하는 선택 기능입니다.

## 적용 방법

1. **T3-Codex-AutoSync-Windows.zip**을 내려받아 압축을 풀고 `Install.cmd`를 실행합니다.
2. PC의 T3를 한 번 완전히 종료한 뒤 **Enable-Live.cmd**를 실행합니다.
3. 생성된 **T3 Code (Live Sync)**에서 처음 연결을 완료합니다. Windows 로그인 시 서버가 자동 시작되고, T3 창을 닫아도 유지됩니다.
4. PC와 다른 기기의 T3에서 같은 **T3 Connect 계정**으로 로그인하고 **Codex가 있는 PC 환경**을 선택합니다.

PC는 켜져 있어야 합니다. 완료된 답변을 기본 30초 간격으로 확인하며, 큰 기록 처리와 백업에는 추가 시간이 걸릴 수 있습니다. 원본 PC의 T3 창이나 원격 T3를 매번 재시작하지 않아도 됩니다. `Install.cmd`만 실행하면 종전 실행 전 갱신 방식이 유지됩니다. [상세 설정·복구 안내](https://github.com/IEDGEI/t3code-sync/blob/main/docs/LIVE-SYNC.md).

## 변경점과 원인

기존 방식은 T3 실행 전에만 로컬 DB를 갱신했습니다. 따라서 원격 기기에서 T3를 다시 열어도 원본 PC의 서버가 계속 실행 중이면 새 Codex 대화가 반영되지 않았습니다. 이번 선택 기능은 T3 서버 내부의 트랜잭션과 이벤트 알림을 사용해 실행 중에도 반영합니다.

- 완료된 답변, 누락 대화, 허용된 프로젝트 이동, 삭제된 항목의 자동 보관을 반영합니다.
- T3에서 이어서 작업한 대화는 보존하며 Codex 원본은 수정하지 않습니다.
- 실제 T3 설치 파일은 변경하지 않고 별도의 검증된 서버 사본을 사용합니다.
- 이전 Auto Sync 바로가기도 활성화된 백그라운드 서버로 연결됩니다.
- `Disable-Live.cmd`로 기존 실행 전 갱신 방식에 돌아갈 수 있습니다. 대화는 삭제하지 않습니다.
- 최근 Live mode 백업 20개를 유지합니다. 기존 일반 동기화·수동 백업은 유지합니다.
- 동기화 작업은 모델을 호출하지 않아 AI 토큰이 들지 않습니다.

## 검증 범위

Live mode는 **Windows x64 T3 0.1.14** 전용 미리보기입니다. 알 수 없는 서버 파일에서는 활성화를 거부합니다. Mac/Linux/Windows ARM의 Live mode 검증을 주장하지 않습니다. Mac/Linux 공개 설치본은 기존 1.3.0을 유지합니다.

로컬 Windows에서 128개 검사 중 103개 통과, 다른 OS 전용 25개 제외. 공식 T3 서버와 두 개의 인증된 WebSocket 클라이언트를 사용해 재접속 없는 새 메시지 수신, 중복 방지, 새 채팅 가져오기, 두 채팅·프로젝트 보관, 메시지 보존, 백업·DB 무결성 및 백그라운드 서버 시작·재사용·종료를 확인했습니다. 실제 두 번째 기기의 계정·네트워크 연결은 사용 환경에서 확인해야 합니다. [검증 상세](https://github.com/IEDGEI/t3code-sync/blob/main/docs/VERIFICATION.md).

---

Optional Windows x64 live mode for the pinned T3 0.1.14 desktop server. Run `Install.cmd`, close T3 once, then run `Enable-Live.cmd`. Keep the Codex host PC awake and connect every T3 client to that same host through T3 Connect. Completed replies are committed through T3's own transaction and publication path, without restarting clients. The original T3 installation remains unchanged; `Disable-Live.cmd` restores launch-time syncing. Default installation and existing Mac/Linux packages retain their previous behavior.

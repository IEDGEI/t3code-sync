# 1.4.0 preview — Archive removed Codex projects and chats

Codex에서 삭제한 프로젝트·대화를 T3에서도 자동 보관합니다. 일반 목록에서 숨기고 본문은 보존합니다. T3에서 이어서 작업한 대화와 그 프로젝트는 보존하며, 다른 프로젝트로 이동한 대화는 삭제로 처리하지 않습니다.

## 이전에 남아 있거나 갱신되지 않았던 원인

- **삭제 미연동:** 기존 도구는 대화 추가·본문 갱신만 처리해 Codex에서 삭제한 항목의 T3 복사본이 남았습니다. 이번 버전은 정상적으로 읽힌 원본 DB와 연결 관계를 확인한 뒤 보관합니다.
- **갱신 순서:** 먼저 처리하던 대화의 밀린 기록이 실행당 500개 한도를 독점할 수 있었습니다. 처리량을 나눠, 예를 들어 밀린 600개와 다른 대화의 새 18개 중 482개 + 18개를 함께 반영합니다.
- **실행 시점:** T3가 열린 동안에는 DB를 갱신하지 않습니다. Codex 답변이 끝나도 T3를 계속 열어 두면 다음 실행까지 반영이 미뤄집니다.
- 이전 수정인 T3 0.1.14 호환성, 제목만 있던 빈 가져오기 항목의 본문 채우기, 대량 쓰기 시 백업 잠금 문제 보완도 포함합니다.

## 적용 방법

1. 아래 **T3-Codex-AutoSync-Windows.zip**을 내려받아 압축을 풉니다.
2. **Install.cmd**를 다시 실행합니다. 직접 지정한 설치·데이터 경로가 있다면 같은 경로를 사용하세요.
3. **Codex 최종 답변 완료 → T3 완전 종료 → T3 Code (Auto Sync) 실행** 순서로 사용합니다. 바탕화면 바로가기는 설치 시 자동 생성됩니다.

보관 전 백업을 만들며, Codex 원본이나 T3 메시지를 영구 삭제하지 않습니다. 원본 파일을 읽을 수 없거나 다른 Codex DB로 변경된 경우에는 삭제로 추정하지 않습니다. 자동 보관을 끄려면 설치 폴더의 `config.json`에 `"auto_archive": false`를 추가하세요. 이미 보관된 항목은 자동 복원하지 않습니다. [복구 안내](https://github.com/IEDGEI/t3code-sync/blob/main/docs/RECOVERY.md#automatic-archiving).

Windows에서 96개 검사 통과(121개 중 다른 OS 전용 25개 제외). 공식 T3 0.1.14 서버에서 가져오기·추가 갱신·자동 보관 후 재시작, 일반 대화 목록 제외, 메시지 보존, 백업 무결성을 확인했습니다. [전체 검증 범위](https://github.com/IEDGEI/t3code-sync/blob/main/docs/VERIFICATION.md).

이번 배포는 **Windows용**입니다. 검증된 T3 0.1.9 / 0.1.14 DB 구조를 지원하며, Mac·Linux 공개 패키지는 [기존 1.3.0 릴리스](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.3.0-preview)를 유지합니다. 동기화는 로컬에서 수행하며 AI 토큰을 사용하지 않습니다.

---

Archives verified removed/archived Codex imports and removed projects without deleting messages. Preserves T3-native activity and unrelated chats. Includes the fair 500-message batch allocation, title-only import repair, pinned T3 0.1.14 compatibility and backup-lock fix. Finish the Codex reply, fully exit T3, then use Auto Sync. This Windows release does not add live syncing while T3 is open.

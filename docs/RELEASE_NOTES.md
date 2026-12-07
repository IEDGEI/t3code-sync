# 1.3.3 preview — Keep newer replies from waiting behind a large backlog

가져온 뒤 새 답변이 갱신되지 않는 원인 하나를 수정했습니다. 기존에는 먼저 처리하는 대화의 밀린 기록이 실행당 500개 한도를 모두 차지할 수 있었습니다.

- 갱신할 기존 대화들에 처리량을 나누고, 남는 몫은 다시 배정합니다.
- 밀린 기록 600개와 다른 대화의 새 기록 18개가 있으면, 한 번에 482개 + 18개를 반영합니다.
- 대화별 남은 추가 기록을 remainingMessages로 보고합니다.
- 백업을 준비하는 동안 대량 쓰기가 멈추는 롤백 저널 잠금 문제도 보완했습니다.

**갱신 시점은 T3 실행 직전입니다.** Codex의 최종 답변이 끝나면 T3를 완전히 종료하고 **T3 Code (Auto Sync)**로 다시 실행하세요. T3가 열려 있으면 갱신은 다음 실행으로 미룹니다. 진행 중인 답변도 완료 뒤 반영합니다.

Windows ZIP을 풀고 **Install.cmd**를 다시 실행하세요. 직접 지정한 설치·데이터 경로가 있다면 기존 경로를 사용하세요. T3 0.1.14 및 0.1.9의 검증된 DB 구조를 지원합니다. [검증 범위](https://github.com/IEDGEI/t3code-sync/blob/main/docs/VERIFICATION.md)를 참고하세요. Mac·Linux 배포본은 [기존 1.3.0 릴리스](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.3.0-preview)를 유지합니다.

---

Shares the 500-message launch budget across existing chats with pending replies and reassigns unused shares. A large earlier backlog no longer takes the whole batch ahead of a later chat. Preserves source order, duplicate prevention, completed-turn filtering and verified backups. Also avoids a rollback-journal backup deadlock during prepared full-batch writes. Fully exit T3 and use Auto Sync after Codex finishes replying; this does not add live sync while T3 is open.

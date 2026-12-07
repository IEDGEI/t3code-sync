# 1.3.2 preview — Fix title-only Codex imports on Windows

T3에서 Codex 대화 제목은 보이지만 본문이 비어 있는 경우를 보완했습니다. 기존 자동 갱신기는 이미 등록된 빈 대화에 초기 기록이 없으면 건너뛰었습니다.

- 원본·프로젝트가 일치하고 T3에서 새로 진행한 내용이 없는 빈 대화에 완료된 본문을 가져옵니다.
- 기존 대화 ID·제목·Codex 연결·승인 설정을 유지합니다. 원본 기록은 변경하지 않습니다.
- 처음 가져올 때는 첫 메시지와 최근 기록을 합쳐 최대 200개를 표시하고 이전 메시지 생략 안내를 넣습니다.
- Windows T3 0.1.14 지원 및 기존 0.1.9 호환성을 유지합니다.

Windows ZIP을 풀고 **Install.cmd**를 다시 실행하세요. Codex의 최종 답변이 끝나면 T3를 완전히 종료한 뒤 **T3 Code (Auto Sync)**로 실행합니다. 직접 지정한 설치·데이터 경로가 있다면 기존 경로를 사용하세요.

Windows 적용 대상 테스트 73개와 공식 T3의 빈 대화 채우기·재시작 후 조회·추가 답변 동기화를 검증했습니다. [검증 범위](https://github.com/IEDGEI/t3code-sync/blob/main/docs/VERIFICATION.md)를 참고하세요. 이번 배포는 Windows용이며, Mac·Linux는 [기존 1.3.0 릴리스](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.3.0-preview)를 유지합니다.

---

Fills completed history into an existing title-only Codex import after strict source/project ownership and no-native-activity checks. Preserves the thread identity, title, provider connection and approval settings. Keeps the existing 200-message initial-history cap and omission notice, with unchanged Codex source data. Run the Windows installer again, then fully quit T3 and reopen it through Auto Sync after Codex finishes replying.

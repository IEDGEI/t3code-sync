# 1.3.0 preview — macOS support added / Mac 버전 추가

Windows·Linux에 이어 **macOS 미리보기 버전**을 추가했습니다. **Intel·M 계열(macOS 15) 각각 68개 검사와 공식 T3 0.1.9 앱의 실제 화면 표시 검사를 통과했습니다.**

- Mac: `T3-Codex-AutoSync-macOS.zip` 압축 해제 후 `sh Install.command --t3-app '/Applications/실제 T3 앱.app'` 실행. `--preview`로 먼저 확인할 수 있습니다. `~/Applications`에 **T3 Code (Auto Sync).app**과 바탕화면 링크가 자동 생성됩니다.
- Windows: 새 ZIP의 `Install.cmd`를 실행합니다. Linux: 새 tar.gz의 `sh Install.sh --t3-exe /실제/T3/경로`를 실행합니다. 기존 설치도 설치기를 다시 실행해야 업데이트됩니다.
- Python 3.9+, **Node.js 24.15+ 권장**(SQLite FTS5 필수), T3 Code 0.1.9 / DB 마이그레이션 81 및 고정된 스키마가 필요합니다. 설치기가 앱·런타임을 다운로드하지 않습니다.
- **Codex 최종 답변 완료 → T3와 백그라운드 서버까지 완전 종료 → 새 Auto Sync 아이콘 실행** 순서로 사용합니다. Mac은 창 닫기 대신 **⌘Q**로 종료하세요. 원래 T3 앱과 Dock 아이콘은 변경하지 않습니다.
- 사용자 지정 설치·데이터 경로, 프로세스/DB 핸들 검사, 중복 실행 잠금, 자동 백업을 지원합니다. 설치·제거는 대화 DB를 수정하지 않습니다. 동기화에 모델 호출·AI 토큰 사용은 없습니다.

재검토에서 설치 경로·심볼릭 링크 보호, 동기화 중 설치/제거 차단, 앱 교체 실패 시 이전 실행기 복원을 보완했습니다. 실제 T3 앱에서 새 답변 표시, 중복 방지, 원본 보존, DB·백업 무결성과 실행 중 동기화 보류를 확인했습니다.

Mac 앱은 로컬 임시 서명이며 Apple 공증은 받지 않았습니다. 사용자 Mac의 Gatekeeper·Dock 및 다른 OS/T3 버전 등 검증 한계는 [검증 문서](https://github.com/IEDGEI/t3code-sync/blob/main/docs/VERIFICATION.md)에 구분해 기록합니다. 모든 T3/macOS 버전의 호환성을 보장하는 정식 버전은 아닙니다.

## English

Adds a macOS preview with a per-user installer, automatic Applications/Desktop launchers, native process and open-file guards, custom paths, upgrade/uninstall and an executable-command ZIP. Existing Windows and Linux installers remain available. The locally generated AppleScript launcher is ad-hoc signed, not notarized.

Intel and Apple Silicon macOS 15 each passed 68 applicable tests plus official T3 0.1.9 backend/CLI and real GUI acceptance. The installed launcher synchronized a new completed turn before opening T3; the imported answer rendered in the chat window. Review fixes protect unrelated files and symlinked destinations, lock installation/removal against active sync, and restore the previous launcher if app replacement fails.

Use Python 3.9+ and the tested Node.js 24.15+ runtime with SQLite FTS5. Compatibility remains gated to T3 Code 0.1.9 / migration 81 and the pinned schema. Wait for Codex's final reply, fully quit T3 and its background server, then use the new Auto Sync launcher. Rerun your platform installer to upgrade.

See [macOS installation](https://github.com/IEDGEI/t3code-sync/blob/main/docs/MACOS.md), [verification results and limits](https://github.com/IEDGEI/t3code-sync/blob/main/docs/VERIFICATION.md) and [recovery](https://github.com/IEDGEI/t3code-sync/blob/main/docs/RECOVERY.md). Runtime sync makes no model calls. Packages contain no private conversation data. `SHA256SUMS.txt` covers all three archives.

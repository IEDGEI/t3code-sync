# 1.2.0 preview — Linux support added / Linux 버전 업데이트

**Linux 미리보기 버전이 추가되었습니다.** 기존 Windows 설치 파일과 함께 Linux용 설치·제거 스크립트와 실행 항목을 제공합니다.

## 다운로드 및 설치

- Linux: `T3-Codex-AutoSync-Linux.tar.gz`를 압축 해제하고 `sh Install.sh --t3-exe /실제/T3/실행파일`을 실행하세요. 앱 메뉴에 **T3 Code (Auto Sync)**가 생성됩니다. `--preview`로 먼저 확인할 수 있습니다.
- Windows: `T3-Codex-AutoSync-Windows.zip`을 압축 해제하고 `Install.cmd`를 실행하세요. 기존 설치도 설치기를 다시 실행해야 업데이트됩니다.
- 두 운영체제 모두 Python 3.9+, Node.js 22.13+, T3 Code 0.1.9 / DB 마이그레이션 81 및 고정된 스키마가 필요합니다.
- Node에는 SQLite FTS5도 필요하므로 **검증한 Node.js 24.15 이상을 권장**합니다. FTS5가 없는 기본 Node 22.13은 설치기가 차단합니다.
- Codex의 최종 답변 완료 → T3와 백그라운드 서버 종료 → **T3 Code (Auto Sync)** 실행 순서로 사용합니다.

Linux에서는 대소문자 구분, 실행 중인 프로세스·서버 감지, 중복 실행 잠금, 사용자 지정 실행 인자와 데이터 폴더를 지원합니다. 설치·제거는 대화 DB를 수정하지 않으며, 동기화 시 검증된 백업을 생성합니다. 로컬 동기화에 모델 호출이나 AI 토큰 사용은 없습니다.

Ubuntu 24.04 WSL2에서 공식 T3 0.1.9 Linux x64 서버의 가져오기·공식 CLI 조회·중복 방지·백업/DB 무결성·실행 중 쓰기 보류를 확인했습니다. 실제 Linux 노트북의 AppImage GUI와 모든 배포판·서비스 구성까지 검증한 정식 지원은 아니므로 **preview**로 배포합니다. macOS는 아직 지원하지 않습니다.

## English

Linux preview support is now available alongside Windows. This release adds a per-user installer/uninstaller, applications-menu launcher, optional desktop entry, native process and file-lock guards, case-sensitive project matching, explicit executable arguments and a public-file-only tar.gz. WSL now chooses native Linux Node instead of Windows `node.exe`.

Download the archive for your OS and rerun its installer to upgrade. Linux: `sh Install.sh --t3-exe /absolute/path/to/T3`. Windows: `Install.cmd`. Requirements remain Python 3.9+, Node.js 22.13+ and T3 Code 0.1.9 / migration 81 with the pinned schema.

Use the tested Node.js 24.15+ runtime. SQLite FTS5 is required in addition to the version floor; stock Node 22.13 lacks it and is rejected by the installer.

Real application validation used the official Linux x64 standalone server on Ubuntu 24.04 WSL2 with isolated synthetic conversations: import, duplicate prevention, official CLI readback, source preservation, backup/database integrity and running-server deferral passed. Physical desktop/AppImage GUI, ARM64, sandboxed packages and actual systemd service deployments remain unverified. macOS is not supported.

See [Linux guide](https://github.com/IEDGEI/t3code-sync/blob/main/docs/LINUX.md), [verification](https://github.com/IEDGEI/t3code-sync/blob/main/docs/VERIFICATION.md) and [recovery](https://github.com/IEDGEI/t3code-sync/blob/main/docs/RECOVERY.md). Keep conversation databases, private caches and backups out of bug reports. `SHA256SUMS.txt` covers both attached archives.

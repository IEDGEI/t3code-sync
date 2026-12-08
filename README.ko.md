# t3code-sync — T3 Codex 자동 갱신

**1.5.1 Windows 미리보기에서는 PC T3 창과 자동 갱신 서버가 함께 시작·종료됩니다.** `Install.cmd` 설치 후 T3를 한 번 완전히 종료하고 `Enable-Live.cmd`를 실행하세요. 서버 시작 시와 이후 **5분(300초) 간격**으로 완료된 Codex 답변을 확인해, 같은 PC 환경에 연결된 여러 T3에 반영합니다. 큰 기록은 처리 시간이 추가됩니다. 각 기기에서 같은 T3 Connect 계정과 PC 환경을 선택하세요. **Live mode는 Windows x64 T3 0.1.14만 지원합니다.** [설정·업데이트·복구 안내](docs/LIVE-SYNC.md).

아래 설명은 기본 **실행 전 갱신** 방식입니다. `Install.cmd`만 실행하면 Live mode는 켜지지 않습니다.

바탕화면의 **T3 Code (Live Sync)** 또는 연결된 **Auto Sync**로 PC T3를 켜 두고 절전을 해제하세요. 마지막 PC T3 창을 닫으면 서버와 원격 연결도 종료됩니다. T3 자체 작업이 진행 중이면 완료 후 종료하며, 최소화하면 계속 동작합니다. **T3에서 직접 진행하는 대화는 5분을 기다리지 않고 바로 표시됩니다.** 창과 무관하게 유지되는 서버는 `-Background` 옵션으로 선택할 수 있습니다. 기존 1.5.0 Live mode 사용자는 [업데이트 순서](docs/LIVE-SYNC.md#install-and-connect)를 따라야 하며, `Install.cmd`만으로 실행 중인 Live 서버가 교체되지는 않습니다.

**1.4.0은 Codex에서 삭제한 프로젝트·대화를 T3에서도 자동 보관하고, 다른 대화의 밀린 기록 때문에 새 답변 갱신이 뒤로 밀리는 문제를 보완합니다.** 검증된 **0.1.9 / 마이그레이션 81**, **0.1.14 / 마이그레이션 130** DB 구조를 지원하며, 다른 구조에서는 쓰기를 차단합니다. T3 업데이트 후 갱신이 멈췄다면 새 Windows ZIP을 내려받아 `Install.cmd`를 다시 실행하세요. 설치·데이터 경로를 직접 지정했다면 기존 경로를 다시 지정하세요. 이후 Codex의 최종 답변이 끝나면 T3를 완전히 종료하고 **T3 Code (Auto Sync)**로 실행합니다.

T3에서 새로 진행한 활동이 없고 Codex 원본·프로젝트가 일치하는 빈 대화는 완료된 본문을 가져옵니다. 기존 제목·연결·승인 설정을 유지합니다. 처음 가져올 때는 첫 메시지와 최근 기록을 합쳐 최대 200개를 표시하고, 이전 메시지가 더 있으면 생략 안내를 넣습니다. Codex 원본은 변경하지 않습니다.

한 번 실행할 때의 500개 한도를 갱신할 기존 대화들에 나누고, 남는 몫은 다시 배정합니다. 대량 기록 하나가 다른 기존 대화의 새 답변을 계속 밀어내지 않도록 했습니다. **갱신 시점은 T3 실행 직전**입니다. Codex 답변이 끝나면 T3를 완전히 종료하고 Auto Sync로 재실행하세요.

공개된 Linux·macOS 패키지는 1.3.0이며 T3 0.1.9에서 검증되었습니다. 이번 최신 T3 실환경 검증은 Windows 대상입니다. [검증 범위](docs/VERIFICATION.md)를 확인하세요. T3 Tools 및 OpenAI와 무관한 독립 커뮤니티 도구입니다.

[Windows 다운로드](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.5.1-preview) · [Linux / macOS 다운로드](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.3.0-preview) · [Linux 상세 안내](docs/LINUX.md) · [macOS 상세 안내](docs/MACOS.md) · [English](README.md) · [복구 및 제거](docs/RECOVERY.md)

## Windows 설치

### 삭제한 항목이 T3에 남았던 이유와 변경점

기존 버전은 대화 추가·본문 갱신만 처리해 Codex에서 삭제해도 T3의 복사본이 남았습니다. 1.4.0부터 원본 DB와 연결 관계를 확인한 뒤 삭제·보관된 Codex 대화를 T3에서도 보관합니다. 삭제한 Codex 프로젝트는 남은 대화를 먼저 확인한 뒤 보관합니다. 일반 목록에서 숨기며, 본문이나 Codex 원본을 영구 삭제하지 않습니다.

T3에서 이어서 작업한 대화는 보존합니다. 이런 대화나 T3 자체 대화가 남아 있으면 프로젝트도 보존합니다. 다른 Codex 프로젝트로 옮긴 대화는 삭제로 보지 않습니다. 원본 파일을 읽을 수 없거나 다른 Codex DB로 바뀐 경우에는 삭제로 추정하지 않습니다. 첫 실행에서 원본 연결을 확인할 수 없으면 기준 상태만 저장합니다.

기본 방식의 자동 보관은 **T3 실행 직전**에 반영합니다. Codex 답변이 완료되면 **T3 완전 종료 → T3 Code (Auto Sync) 실행** 순서로 사용하세요. 선택 기능인 [Live mode](docs/LIVE-SYNC.md)를 활성화하면 백그라운드 서버 실행 중에도 반영됩니다. 한 대화의 밀린 기록이 500개 처리 한도를 독점하던 문제도 함께 수정했습니다.

자동 보관을 끄려면 설치 폴더의 `config.json`에 `"auto_archive": false`를 추가합니다. 재설치 시 이 설정을 유지합니다. 이미 보관된 항목은 자동으로 다시 표시하지 않습니다. [보관 복구 방법](docs/RECOVERY.md#automatic-archiving)을 참고하세요.

### 설치 순서

1. Python 3.9 이상과 Node.js 22.13 이상을 설치하고, T3와 Codex를 한 번 실행합니다.
2. T3에 대상 프로젝트를 추가합니다. 같은 프로젝트에 속한 누락 대화는 자동으로 가져옵니다.
3. [설치 ZIP](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.5.1-preview)의 압축을 풀고 `Install.cmd`를 실행합니다. **바탕화면에 T3 Code (Auto Sync) 바로가기가 자동 생성됩니다. 직접 만들 필요가 없습니다.**
4. **Codex의 최종 답변이 완료된 뒤**, T3를 완전히 종료하고 바탕화면의 **T3 Code (Auto Sync)**로 다시 실행합니다.

설치 프로그램은 T3·Python·Node.js 위치와 T3 데이터 호환성을 확인합니다. 런타임을 자동으로 다운로드하지 않습니다.
**검증한 Node.js 24.15 이상을 사용하세요.** 버전 번호뿐 아니라 SQLite FTS5 기능도 필요합니다. 기본 Node 22.13 배포본은 FTS5가 없어 설치 시 차단됩니다.
설치 패키지는 프로그램만 포함하며, 컴퓨터 사이의 대화나 파일을 전송하지 않습니다.

## Linux 설치

Python 3.9 이상, Node.js 22.13 이상을 준비하고 T3에서 대상 프로젝트를 추가합니다. 로컬 Codex 기록도 있어야 합니다. 릴리스에서 **T3-Codex-AutoSync-Linux.tar.gz**를 내려받아 압축을 푼 뒤 실행하세요.

```sh
cd T3-Codex-AutoSync-Linux
sh Install.sh --t3-exe /실제/경로/T3.AppImage --preview
sh Install.sh --t3-exe /실제/경로/T3.AppImage
```

실제 AppImage, 압축 해제한 앱 실행 파일 또는 독립 `t3` 바이너리 경로를 지정합니다. `sudo` 없이 일반 사용자로 설치하세요. 앱 메뉴에 **T3 Code (Auto Sync)** 항목이 생성됩니다. `--desktop-dir "$HOME/Desktop"`을 추가하면 지정한 바탕화면 폴더에도 실행 파일을 만듭니다. 원래 아이콘은 변경하지 않습니다.

Codex의 최종 답변이 끝나면 T3와 백그라운드 서버를 종료하고 새 실행 항목을 사용합니다. 기본 설치 폴더는 `~/.t3/tools/codex-autosync`, 결과·백업은 `~/.t3/codex-autosync`입니다. Linux에서는 `/work/App`과 `/work/app`을 서로 다른 프로젝트로 구분합니다.

업데이트는 같은 옵션으로 `Install.sh`를 다시 실행합니다. 제거는 압축을 푼 폴더에서 `sh Install.sh --uninstall`로 진행하며, 사용자 지정 설치에는 `--install-dir`도 지정합니다. 대화와 백업은 유지됩니다. 세부 옵션과 검증 한계는 [Linux 안내](docs/LINUX.md)에 있습니다.

## macOS 설치

Python 3.9 이상과 **Node.js 24.15 이상**을 준비하고 T3를 한 번 실행해 대상 프로젝트를 추가합니다. **T3-Codex-AutoSync-macOS.zip**의 압축을 풀고 터미널에서 실행하세요. 앱 이름은 실제 설치된 이름으로 바꿉니다.

```sh
cd /압축을/푼/T3-Codex-AutoSync-macOS
sh Install.command --t3-app '/Applications/T3 Code (Beta).app' --preview
sh Install.command --t3-app '/Applications/T3 Code (Beta).app'
```

`~/Applications`에 **T3 Code (Auto Sync).app**과 바탕화면 링크가 자동 생성됩니다. **Codex 최종 답변 완료 → T3와 백그라운드 서버까지 완전히 종료(⌘Q) → 새 Auto Sync 앱 실행** 순서로 사용하세요. 창만 닫으면 T3가 남아 있을 수 있습니다. 기존 T3 앱과 Dock 아이콘은 변경하지 않습니다.

원하는 위치에 설치하려면 `--install-dir "$HOME/Tools/t3code-sync"`를 추가합니다. 업데이트할 때도 같은 옵션으로 설치기를 다시 실행하세요. 설치 후 압축을 푼 폴더는 삭제해도 되며 설치된 프로그램 폴더는 유지해야 합니다. [macOS 상세 안내](docs/MACOS.md)에 사용자 지정 경로·제거·직접 확인 절차를 정리했습니다. 생성한 앱은 로컬 임시 서명이며 Apple 공증은 받지 않았습니다.

## 사용

**Codex 최종 답변 완료 → T3 완전 종료 → T3 Code (Auto Sync)로 재실행** 순서로 사용하세요.

1. Codex에서 작업과 최종 답변이 끝날 때까지 기다립니다.
2. T3 앱과 백그라운드 T3 서버를 완전히 종료합니다.
3. 바탕화면의 **T3 Code (Auto Sync)**로 다시 실행합니다. 앱을 열기 직전에 완료된 대화 기록을 반영합니다.

아직 진행 중인 턴의 사용자 메시지와 중간 진행 답변은 완료될 때까지 보류합니다. Codex 답변이 끝난 뒤 T3를 종료하고 다시 여는 시점에 반영됩니다.
T3가 실행 중이면 기존 창을 열고 갱신을 다음 실행으로 미룹니다. 백그라운드 T3 서버도 종료되어 있어야 합니다.

| 실행 방법 | 자동 갱신 |
| --- | --- |
| 전용 T3 Code (Auto Sync) 바로가기 | T3가 완전히 종료돼 있을 때 실행 |
| 설치 프로그램이 연결한 기존 바탕화면·앱 폴더 아이콘 | 같은 조건에서 실행 |
| 원래 T3 실행 파일, 변경되지 않은 시작 메뉴·작업표시줄 아이콘 | 갱신기를 거치지 않음 |

Windows 설치 프로그램은 기본적으로 감지한 T3 실행 파일을 직접 가리키고 추가 인자가 없는 기존 바탕화면·앱 폴더 바로가기도 자동 갱신에 연결합니다. 원래 바로가기는 백업합니다.
추가 인자가 있는 바로가기는 유지하며, 시작 메뉴·작업표시줄 아이콘은 변경하지 않습니다. **어떤 아이콘인지 확실하지 않으면 전용 바로가기를 사용하세요.**
`-SkipExistingShortcuts` 옵션을 쓰면 기존 아이콘은 유지하고 전용 바로가기만 생성합니다.

기존 설치된 Python 3.9 이상과 Node.js 22.13 이상의 기본 SQLite 기능을 사용합니다. 네트워크 요청이나 추가 패키지 설치는 없습니다.

## 기존 설치 업데이트·복구

Windows는 새 ZIP의 **Install.cmd를 다시 실행**, Linux는 새 tar.gz의 **Install.sh**, macOS는 새 ZIP의 **Install.command를 같은 옵션으로 다시 실행**하면 설치된 갱신기와 실행 항목을 갱신합니다.
**ZIP 다운로드나 GitHub 소스 갱신만으로 이미 설치한 프로그램이 바뀌지는 않습니다.**

대화가 갱신되지 않으면 **먼저 Codex의 최종 답변이 완료됐는지 확인**하고, T3를 완전히 종료한 뒤 전용 바로가기로 다시 실행하세요. 이후 `%USERPROFILE%\.t3\codex-autosync\last-sync.json`을 확인합니다. 사용자 지정 데이터 폴더를 쓴다면 해당 폴더의 상태 파일을 확인합니다.

- `messages`: 이번에 추가한 메시지 수
- 대화별 `remainingMessages`: 실행 한도 때문에 다음 동기화로 남은 추가 메시지 수
- `deferred_t3_running`: T3가 실행 중이어서 갱신을 미룬 상태
- 대화별 `skipped`: 원본 기록 없음, 기록 불일치 등 건너뛴 이유

새 대화는 Codex의 현재 소속 폴더가 기존 T3 프로젝트 하나와 일치하면 자동으로 가져옵니다. 완전히 새로운 프로젝트는 먼저 T3에 추가하세요.

## 갱신 범위

- 기존 T3 프로젝트에 빠진 Codex 대화를 가져오고, 완료되거나 중단된 턴의 사용자·답변 메시지를 추가합니다.
- Codex의 현재 프로젝트 정보를 사용합니다. 원본에 옛 폴더가 남아 있어도 현재 소속으로 연결하며, 조건을 만족하는 기존 가져오기 대화의 프로젝트 연결도 수정합니다.
- Codex의 원본 데이터는 읽기 전용으로 접근합니다.
- Codex 내부 설정, AGENTS 지침, 도구 출력 등은 새 메시지로 추가하지 않습니다.
- 새로운 T3 프로젝트 생성은 Welcome 화면에서 수동으로 진행합니다. 보관된 Codex 대화, 하위 에이전트·Guardian 대화, 삭제한 T3 대화는 자동으로 추가하지 않습니다.
- T3에서 이어 쓴 대화, 원본이 달라진 대화, 원본이 없거나 압축된 대화는 건너뛰고 이유를 로그에 기록합니다.
- 기존 가져오기에서 빠진 과거 메시지를 복구하거나 이미지·도구 실행 내역을 복제하는 도구는 아닙니다.
- 한 번에 최대 500개 메시지를 추가합니다. 남은 메시지는 다음 실행 시 처리합니다.
- T3의 버전/DB 구조가 지원 범위를 벗어나면 기록을 수정하지 않습니다.

처음 가져올 때는 **첫 메시지와 최근 기록을 합쳐 최대 200개**를 보관합니다. 생략한 과거 메시지가 있으면 대화 안에 안내를 표시하며, 원본은 그대로 유지합니다. 이후의 새 메시지는 다음 실행부터 이어서 반영합니다.
T3에서 실행한 작업이 있거나 브랜치·worktree 설정을 붙인 대화는 자동으로 프로젝트를 옮기지 않습니다. 프로젝트가 여러 개 일치하거나 다른 T3 대화가 이미 같은 원본을 소유한 경우도 건너뜁니다.

## 대용량 기록 처리

원본 파일의 512MiB 제한을 없애고 작은 조각으로 읽으면서 필요한 텍스트만 추출합니다. 이미지 데이터와 도구 출력은 저장하지 않습니다.
선택한 문자열은 16MiB, 선택 기록·구조는 64MiB 예산으로 제한하며, 초과하면 해당 대화를 건너뛰고 이유를 기록합니다.

첫 처리 후 압축 캐시에 필요한 기록과 읽은 위치를 저장합니다. 다음 실행에서는 새로 완성된 기록만 해석합니다. **기존 부분이 수정되지 않았는지 SHA-256으로 검증할 때는 앞부분의 바이트를 다시 읽습니다.**
파일 교체·축소·과거 내용 변경 또는 캐시 손상을 발견하면 처음부터 다시 처리합니다. 아직 작성 중인 마지막 줄은 다음 실행에서 다시 읽습니다. `--preview`는 기존 캐시를 읽을 수 있지만 변경하거나 새로 만들지 않습니다.

## 저장과 복구

설치 경로: `%USERPROFILE%\.t3\tools\codex-autosync`

실행 기록과 백업: `%USERPROFILE%\.t3\codex-autosync`

- `last-sync.json`: 최근 결과, 대화별 추가 메시지 수, 건너뛴 이유
- `sync.log`: 실행 결과 기록. 대화 본문은 기록하지 않습니다.
- `backups\statev2-before-sync-*.sqlite`: 매 변경 전 무결성을 확인한 전체 DB 백업
- `shortcut-backups`: 변경 전 바로가기
- `source-cache`: 선택한 대화 텍스트와 읽기 위치를 보관하는 압축 캐시. 원본 전체를 복사하지 않습니다.

프로그램은 정규 이벤트, 화면용 projection, 검색 인덱스, 타임라인 순서와 체크포인트를 하나의 트랜잭션으로 반영합니다.
트랜잭션 중 T3가 켜지거나 원본 기록이 변경되면 쓰기를 취소합니다.

복구가 필요하면 T3를 완전히 종료한 뒤 현재 `userdata` 폴더를 별도로 보관하고,
백업 DB를 `%USERPROFILE%\.t3\userdata\statev2.sqlite`로 복원합니다.
기존 WAL/SHM이 있다면 함께 별도 보관해야 합니다. 실행 중인 DB에 백업을 덮어쓰지 마세요.

자동 갱신을 끄려면 원래 T3 실행 파일로 실행하거나 `shortcut-backups`의 기존 바로가기를 복원하세요.

## 개발과 진단

```powershell
python "$env:USERPROFILE\.t3\tools\codex-autosync\autosync.py" --preview
python "$env:USERPROFILE\.t3\tools\codex-autosync\autosync.py" --apply
python "$env:USERPROFILE\.t3\tools\codex-autosync\autosync.py" --launch
```

저장소 루트에서 개발 검증 및 설치:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
python scripts/build_package.py --platform all
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\install.ps1 -Preview
.\scripts\Install.cmd
```

실행 코드는 `src/`, 설치·패키징 스크립트는 `scripts/`, 테스트는 `tests/`, 보조 문서는 `docs/`에 있습니다.

`config.json`에는 T3 실행 파일, T3/Codex 데이터 폴더와 결과 저장 폴더를 지정합니다.
설치 프로그램은 `T3CODE_HOME`과 `CODEX_HOME`을 우선 사용하며, 지정하지 않으면 사용자 폴더의 `.t3`와 `.codex`를 사용합니다.
T3 업데이트 후 DB 구조가 바뀌면 호환성을 재검증해야 합니다.

구현 시 로컬 설치본의 `AgentSessionImporter` 이벤트 형식과 Codex JSONL 기록 형식을 확인했습니다.

## 라이선스와 상태 확인

MIT 라이선스입니다. T3 코드에서 참고·적용한 스키마와 이벤트 형식의 저작권 고지는 [THIRD_PARTY_NOTICES.md](docs/THIRD_PARTY_NOTICES.md)와 [상위 프로젝트 라이선스](licenses/T3-CODE-MIT.txt)에 보존했습니다.
갱신 오류가 나면 상태 파일에 오류를 기록한 뒤에도 T3가 열릴 수 있습니다. 갱신 성공 여부는 `last-sync.json`에서 확인하세요.
로그에는 대화 제목·식별자·개인 경로가 포함될 수 있고 백업에는 대화 DB가 들어 있으므로 공유하기 전에 내용을 확인하세요.
캐시에도 대화 본문이 있으므로 공개하지 마세요. 갱신기가 종료된 상태에서 캐시만 지우면 다음 실행에 원본에서 다시 만듭니다.

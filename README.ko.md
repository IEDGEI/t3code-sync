# t3code-sync — T3 Codex 자동 갱신

**v1.6.0 Windows 미리보기: Codex와 T3에서 같은 대화를 계속 번갈아 이어갑니다.** 이제 `Install.cmd`가 Live mode를 자동으로 켜고 **시작 시 한 번, 이후 5분(300초) 간격**으로 완료된 Codex 답변을 확인합니다. 기존 30초·1분 Live 설치도 업그레이드하면 300초로 적용됩니다.

[Windows 다운로드](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.6.0-preview) · [상세 설정과 이어쓰기](docs/LIVE-SYNC.md) · [검증 범위](docs/VERIFICATION.md) · [English](README.md)

## Windows 설치·업데이트

**Windows x64 T3 0.1.14**, Python 3.9 이상(`pythonw.exe` 포함), Node.js **24.15 이상 권장**, 로컬 Codex 기록이 필요합니다. 먼저 T3를 한 번 열어 대상 프로젝트를 추가하세요. 설치기는 정확한 서버 파일과 DB 구조를 검사하며, 다른 버전에서는 설치 전에 중단합니다. 의존 프로그램을 대신 내려받지는 않습니다.

1. T3 작업을 끝내고 **PC T3 창을 완전히 닫습니다.**
2. **T3-Codex-AutoSync-Windows.zip**을 내려받아 압축을 풀고 **Install.cmd**를 실행합니다.
3. **Live mode와 5분 간격이 자동 적용**됩니다. 바탕화면에 **T3 Code (Live Sync)**와 **T3 Code (Auto Sync)** 바로가기가 생성됩니다. 기본 설치에서는 `Enable-Live.cmd`를 따로 실행할 필요가 없습니다.
4. 새 설치는 공식 로컬 연결 화면을 완료합니다. 원격 T3는 **Settings → Sharing & access → T3 Connect**에서 같은 계정으로 로그인하고 **같은 PC 환경**을 선택합니다.

기존 Live 설치도 같은 순서입니다. 설치기가 자신이 관리하는 대기 중 서버를 종료하고 새 코드와 300초 설정으로 다시 시작합니다. 연결 포트와 데이터 경로는 유지합니다. 진행 중인 T3 작업이나 열린 PC 창이 있으면 설치를 보류합니다. 사용자 지정 경로는 예전과 같은 값으로 지정하세요. ZIP을 내려받기만 해서는 설치본이 바뀌지 않습니다.

```powershell
.\Install.cmd -InstallDir 'D:\Tools\t3-sync' -T3Exe 'D:\Apps\T3 Code (Beta).exe'
```

PC는 켜져 있고 절전 상태가 아니어야 합니다. PC T3를 최소화하면 서버가 유지되고, 마지막 창을 닫으면 짧은 대기와 작업 완료 후 서버·원격 연결이 종료됩니다. 다시 전용 바로가기로 실행하세요. 기본 설치는 T3 실행 파일을 직접 가리키던 기존 바탕화면·앱 폴더 아이콘도 백업 후 연결합니다. 추가 인수가 있는 아이콘, 작업 표시줄·시작 메뉴 항목은 유지합니다. `-SkipExistingShortcuts`로 기존 아이콘 변경을 생략할 수 있습니다.

설치가 끝나면 압축을 푼 폴더는 지워도 됩니다. **설치된 프로그램 폴더는 유지**하세요. 기본 위치는 `%USERPROFILE%\.t3\tools\codex-autosync`입니다. 서명되지 않은 스크립트이므로 Windows 안내가 나타날 수 있습니다.

## 양쪽에서 계속 이어쓰기

**같은 PC 환경·같은 원본 대화·같은 Codex 저장 폴더**를 사용합니다. 원격 T3가 해당 PC의 Codex 제공자를 조작하는 구조이며, 독립된 두 기기의 저장소를 합치지는 않습니다.

- **Codex → T3:** Codex 답변 완료 → Codex 종료 → PC T3 바로가기 실행 → 같은 대화에 최신 답변이 표시되면 이어서 작업합니다.
- **T3 → Codex:** T3 답변 완료 → PC T3 창 닫기 → 서버 종료 후 Codex 재실행 → 원래 대화를 엽니다. 원격 T3 창만 닫으면 PC 서버의 대화 잠금은 남을 수 있습니다.

이 순서를 반복할 수 있습니다. T3에서 직접 진행한 답변은 기본 실시간 연결로 표시되며 5분을 기다리지 않습니다. 동기화 자체는 모델 API를 호출하지 않아 AI 토큰을 사용하지 않습니다. 큰 기록은 읽기·백업 시간이 추가되며, 첫 업그레이드에서는 기록 캐시를 다시 만들 수 있습니다.

이전에는 T3에서 한 번 작업하면 이후 Codex 기록 반영을 중단했습니다. 1.6.0은 대화·턴·메시지 ID와 본문을 확인해 **기존 T3 작업은 보존하고 새 Codex 메시지만 추가**합니다. T3의 Codex 제공자가 자기 답변을 공유 원본에 저장하며, 이 갱신기가 Codex DB에 직접 쓰는 방식은 아닙니다. [상세 조건](docs/LIVE-SYNC.md#continue-in-codex).

## 갱신 범위와 보호 조건

- 기존 T3 프로젝트와 연결되는 누락 Codex 대화를 가져옵니다. 최초에는 첫 메시지와 최근 기록을 합쳐 최대 200개를 표시하고, 이후 한 번에 최대 500개를 대화별로 나눠 추가합니다.
- 원본 연결을 검증한 완료된 T3 대화도 갱신합니다. T3에서 처음 만든 Codex 대화도 같은 원본 ID가 있으면 처리하지만, Codex 사이드바의 특정 프로젝트에 자동 등록하는 기능은 별개입니다.
- 진행 중·실패·중단된 T3 실행, 분기·인계·본문 변경·연결 불명확 상태는 보류합니다. 두 앱의 동시 수정을 추측해서 합치지 않습니다.
- Codex에서 삭제한 프로젝트·대화는 연결이 확인되면 T3에서도 보관해 목록에서 숨깁니다. 본문을 영구 삭제하지 않으며, T3 자체 작업이 있는 대화는 자동 보관에서 보호합니다.
- 사용자·답변 텍스트를 가져옵니다. 이미지·첨부·도구 활동은 복제하지 않고, 이미 있는 T3 도구 결과는 유지합니다. 누락·압축된 원본이나 지원하지 않는 DB 구조는 건너뜁니다.
- 변경 전 백업과 무결성 검사를 하고 이벤트·화면 데이터·검색·순서를 함께 반영합니다. Live mode는 검증된 T3 서버의 내부 쓰기 경로를 사용하며, 원래 T3 설치 파일은 수정하지 않습니다.

## 선택 기능과 다른 플랫폼

실행 직전 갱신만 원하면 `Install.cmd -Offline`으로 설치하세요. Live mode가 켜져 있으면 먼저 T3를 닫고 `Disable-Live.cmd`를 실행한 뒤 `-Offline`으로 설치합니다. 이 방식은 검증된 T3 0.1.9/마이그레이션 81과 0.1.14/130을 지원합니다. **Codex 답변 완료 → T3 완전 종료 → Auto Sync 실행**이 필요합니다.

`Enable-Live.cmd`는 Offline 설치에서 Live mode로 전환할 때 계속 사용할 수 있습니다. `-Preview`는 변경 없는 설치 점검, `-NoLaunch`는 GUI를 열지 않는 설치용입니다. 독립 백그라운드 서버, 사용자 지정 경로 등은 [상세 안내](docs/LIVE-SYNC.md)를 참고하세요.

[Linux·macOS 공개 설치본](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.3.0-preview)은 기존 **1.3.0/T3 0.1.9** 기준을 유지합니다. 이번 Windows Live 배포가 포함되지 않습니다. [Linux 안내](docs/LINUX.md) · [macOS 안내](docs/MACOS.md).

## 상태 확인과 복구

기본 상태·백업 폴더는 `%USERPROFILE%\.t3\codex-autosync`입니다.

- `last-live-sync.json`: Live 갱신 결과, 추가 개수와 백업 위치
- `live-host.json` / `live-host-error.json`: 관리 서버 상태와 시작 오류
- `last-sync.json` / `sync.log`: Offline 결과와 건너뛴 이유. 로그에는 대화 본문을 넣지 않습니다.
- `backups/`: 검증한 DB 백업. Live 백업은 최근 20개, Offline·수동 백업은 유지합니다.
- `source-cache/`: 선택한 대화 텍스트가 담긴 압축 캐시. 공개하지 마세요.
- `shortcut-backups/`: 변경 전 바로가기

큰 JSONL은 조각으로 읽고 이미지·도구 출력을 제외합니다. 원본 앞부분이 바뀌지 않았는지 SHA-256으로 확인하며, 선택 문자열 16MiB·선택 기록과 구조 64MiB 한도를 넘으면 해당 대화를 보류합니다. 복원 전에는 Live mode를 끄고 T3를 완전히 종료하세요. [복구·제거 안내](docs/RECOVERY.md).

## 개발과 상태 보고

실행 코드는 `src/`, 설치·패키징은 `scripts/`, 검사는 `tests/`, 문서는 `docs/`에 있습니다.

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
python scripts/build_package.py
python scripts/verify_live_t3.py 'C:\path\T3 Code (Beta).exe'
python scripts/verify_codex_handoff.py 'C:\path\T3 Code (Beta).exe' 'C:\path\codex.exe'
```

대화 검사는 격리된 저장소와 로컬 모의 응답으로 실제 T3·Codex 엔진의 반복 이어쓰기, 중복 방지, 새 T3 대화, 두 클라이언트를 확인합니다. 실제 원격 기기나 Codex 데스크톱 GUI 검증과는 구분합니다. [검증 상세](docs/VERIFICATION.md).

문제 보고에는 OS, T3 버전, DB 마이그레이션과 민감 정보를 뺀 오류·상태만 포함하세요. 대화 DB·원본·인증 정보는 올리지 마세요. T3 Tools·OpenAI와 관계없는 커뮤니티 도구이며 MIT 라이선스입니다. [라이선스](LICENSE) · [외부 코드 고지](docs/THIRD_PARTY_NOTICES.md).

# tool-sc

Jjap-Cursor codebase helper tools. Python 프로젝트의 `src/**/*.py`를 인덱싱하고, 심볼 검색/코드 조각 추출/맵 생성을 CLI 또는 GUI로 실행합니다.

## 요구 사항

- Python 3.10 이상 권장
- `watch` 또는 GUI 자동 감시 기능 사용 시 `watchdog`

```bash
pip install watchdog
```

## 빠른 사용법

GUI 없는 서버/터미널 환경에서는 `start.py` CLI를 사용합니다.

```bash
python start.py --help
python start.py index
python start.py map
python start.py extract "src/app.py:10-30"
python start.py lookup MyClass
python start.py retrieve MyClass
python start.py skeleton app.py
python start.py watch
```

GUI가 가능한 환경에서는 아래처럼 실행합니다.

```bash
python start.py gui
```

## 주요 명령

- `index`: `src/**/*.py`를 분석해 `.jjap_context.json`, `.jjap_symbols.json`, `definition_map.json`, `data_protocols.json`, `registry_constants.json` 생성
- `map`: 인덱싱 후 `CODEBASE_MAP.md`, `AI_CODEBASE_MAP.md` 생성
- `extract`: `파일경로:시작줄-끝줄` 형식으로 코드 조각 출력
- `lookup`: 클래스/함수 이름으로 심볼 검색
- `retrieve`: 인덱싱된 심볼의 imports, parent, target snippet 출력
- `skeleton`: 파일 skeleton 출력
- `watch`: 파일 변경 감시 후 인덱스와 맵 자동 갱신
- `gui`: Tk 기반 코드 조각 추출 GUI 실행

## 다른 프로젝트 분석

기본값은 이 저장소 루트입니다. 다른 프로젝트를 분석하려면 `--root`를 지정합니다.

```bash
python start.py --root /path/to/project index
python start.py --root /path/to/project extract "src/main.py:1-80"
```

Windows PowerShell 예시:

```powershell
python start.py --root C:\work\my-project map
```

## 생성 파일

아래 파일은 실행 중 프로젝트 루트에 생성됩니다.

- `.jjap_context.json`
- `.jjap_symbols.json`
- `definition_map.json`
- `data_protocols.json`
- `registry_constants.json`
- `CODEBASE_MAP.md`
- `AI_CODEBASE_MAP.md`

필요하면 `.gitignore`에서 생성 파일 주석을 해제해 커밋 대상에서 제외하세요.

## 문제 해결

- `src` 폴더가 없다는 경고: 분석 대상 프로젝트 루트가 맞는지 `--root` 값을 확인하세요.
- `watchdog` import 오류: `pip install watchdog` 실행 후 다시 시도하세요.
- GUI 없는 환경: `python start.py gui` 대신 `extract`, `lookup`, `retrieve`, `map` 같은 CLI 명령을 사용하세요.

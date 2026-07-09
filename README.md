# tool-sc

Jjap-Cursor codebase helper tools. Python 프로젝트의 `src/**/*.py`를 인덱싱하고, 코드 조각 추출/심볼 검색/맵 생성을 터미널 메뉴(TUI)로 실행합니다.

## 요구 사항

- Python 3.10 이상 권장
- 파일 변경 자동 감시 사용 시 `watchdog`

```bash
pip install watchdog
```

## 실행

명령어를 외울 필요 없이 아래 하나만 실행하면 됩니다.

```bash
python start.py
```

실행하면 번호 선택 메뉴가 나옵니다.

```text
1. Hyperdrive Auto Run
2. 분석 대상 폴더 바꾸기
3. 인덱스/맵 만들기
4. 코드 조각 추출하기
5. 클래스/함수 검색하기
6. 심볼 상세 조회하기
7. 파일 뼈대 보기
8. 파일 변경 자동 감시 시작
0. 종료
```

## 처음 쓰는 순서

1. `python start.py` 실행
2. 다른 프로젝트를 분석하려면 `2` 선택 후 프로젝트 폴더 입력
3. `1` 선택해서 `Hyperdrive Auto Run` 실행
4. 필요한 작업 선택
   - 코드 일부만 복사하고 싶으면 `4`
   - 클래스나 함수 위치를 찾고 싶으면 `5`
   - 심볼 주변 코드까지 보고 싶으면 `6`
   - 파일 구조만 보고 싶으면 `7`

## Hyperdrive Auto Run

`1`을 선택하면 아래 작업을 자동으로 순서대로 실행합니다.

1. 분석 대상과 `src/**/*.py` 파일 확인
2. 인덱스 생성
3. `CODEBASE_MAP.md`, `AI_CODEBASE_MAP.md` 생성
4. 생성 파일 상태 점검
5. 인덱싱된 심볼 미리보기 출력

처음 쓰는 사용자는 `2`로 프로젝트 폴더만 맞춘 뒤 `1`을 누르면 됩니다.

## 코드 조각 추출 형식

메뉴에서 `4`를 선택한 뒤 아래 형식으로 입력합니다.

```text
src/main.py:10-40
src/utils.py:5
```

여러 개를 한 번에 입력할 수 있습니다. 입력을 끝내려면 빈 줄에서 Enter를 누릅니다.

## 생성 파일

아래 파일은 실행 중 분석 대상 프로젝트 루트에 생성됩니다.

- `.jjap_context.json`
- `.jjap_symbols.json`
- `definition_map.json`
- `data_protocols.json`
- `registry_constants.json`
- `CODEBASE_MAP.md`
- `AI_CODEBASE_MAP.md`

필요하면 `.gitignore`에서 생성 파일 주석을 해제해 커밋 대상에서 제외하세요.

## 문제 해결

- `src` 폴더가 없다는 경고: 메뉴 `2`에서 분석 대상 폴더가 맞는지 확인하세요.
- `watchdog` import 오류: `pip install watchdog` 실행 후 다시 시도하세요.
- GUI가 없는 서버: 이 도구는 기본 실행이 TUI라서 `python start.py`만 사용하면 됩니다.

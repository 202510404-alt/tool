"""Jjap-Cursor terminal UI entrypoint."""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path

from cline_tools.console import configure_utf8_stdio
from cline_tools.semantic_navigator import SemanticNavigator

configure_utf8_stdio()

ROOT_DIR = Path(__file__).parent.resolve()
CLINE_TOOLS_DIR = ROOT_DIR / "cline_tools"

WATCHER_SCRIPT = CLINE_TOOLS_DIR / "jjap_watcher.py"
GENERATED_FILES = [
    ".jjap_context.json",
    ".jjap_symbols.json",
    "definition_map.json",
    "data_protocols.json",
    "registry_constants.json",
    "CODEBASE_MAP.md",
    "AI_CODEBASE_MAP.md",
]


def get_best_python() -> str:
    venv_python_win = ROOT_DIR / ".venv" / "Scripts" / "python.exe"
    venv_python_unix = ROOT_DIR / ".venv" / "bin" / "python"

    if venv_python_win.exists():
        return str(venv_python_win)
    if venv_python_unix.exists():
        return str(venv_python_unix)
    return sys.executable


TARGET_PYTHON = get_best_python()


def build_env(root_dir: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([
        str(root_dir),
        str(CLINE_TOOLS_DIR),
        env.get("PYTHONPATH", ""),
    ])
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["JJAP_PROJECT_ROOT"] = str(root_dir)
    return env


def ensure_watchdog() -> None:
    if importlib.util.find_spec("watchdog") is not None:
        return

    print("[deps] watchdog 없음. 설치 시도 중...")
    subprocess.run([TARGET_PYTHON, "-m", "pip", "install", "watchdog"], check=True)


def run_index(root_dir: Path) -> int:
    from cline_tools.indexer import AdvancedIndexerV2

    AdvancedIndexerV2(root_dir).scan_project()
    return 0


def run_map(root_dir: Path) -> int:
    from cline_tools.create_ai_map import generate_ai_optimized_map
    from cline_tools.update_map import update_map

    old_cwd = Path.cwd()
    try:
        os.chdir(root_dir)
        run_index(root_dir)
        update_map()
        generate_ai_optimized_map(root_dir)
    finally:
        os.chdir(old_cwd)
    return 0


def run_extract(root_dir: Path, requests: list[str], request_file: str | None) -> int:
    chunks = []
    if request_file:
        chunks.append(Path(request_file).read_text(encoding="utf-8"))
    chunks.extend(requests)

    raw_prompt = "\n".join(chunks).strip()
    if not raw_prompt:
        print("입력이 없습니다. 예: src/app.py:10-30")
        return 2

    navigator = SemanticNavigator(root_dir)
    slices = navigator.extract_multi_slices(raw_prompt)
    if not slices:
        print("추출 실패: '파일경로:시작줄-끝줄' 형식이 없습니다.")
        return 1

    for item in slices:
        print(f"# FILE: {item['file']} ({item['line_range']}라인)")
        print(item["code"].rstrip())
        print()
    return 0


def print_box(title: str, subtitle: str = "") -> None:
    print()
    print("╔" + "═" * 66 + "╗")
    print(f"║ {title:<64} ║")
    if subtitle:
        print(f"║ {subtitle:<64} ║")
    print("╚" + "═" * 66 + "╝")


def print_phase(index: int, total: int, title: str) -> None:
    print(f"\n[PHASE {index:02d}/{total:02d}] {title}")
    print("─" * 68)


def print_ok(message: str) -> None:
    print(f"  ✓ {message}")


def print_warn(message: str) -> None:
    print(f"  ! {message}")


def load_json_safely(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def collect_project_summary(root_dir: Path) -> dict[str, int]:
    context_data = load_json_safely(root_dir / ".jjap_context.json")
    symbols_data = load_json_safely(root_dir / ".jjap_symbols.json")
    files = context_data.get("files", {})
    symbols = symbols_data.get("symbols", [])

    return {
        "files": len(files),
        "symbols": len(symbols),
        "classes": sum(1 for item in symbols if item.get("type") == "class"),
        "functions": sum(1 for item in symbols if item.get("type") in {"function", "method"}),
    }


def print_generated_file_status(root_dir: Path) -> None:
    for filename in GENERATED_FILES:
        path = root_dir / filename
        if path.exists():
            size_kb = max(1, path.stat().st_size // 1024)
            print_ok(f"{filename:<28} ready ({size_kb} KB)")
        else:
            print_warn(f"{filename:<28} missing")


def print_symbol_preview(root_dir: Path, limit: int = 8) -> None:
    symbols_data = load_json_safely(root_dir / ".jjap_symbols.json")
    symbols = symbols_data.get("symbols", [])
    if not symbols:
        print_warn("표시할 심볼이 없습니다.")
        return

    for item in symbols[:limit]:
        symbol_type = item.get("type", "symbol")
        name = item.get("full_name", item.get("name", "unknown"))
        file_path = item.get("file", "?")
        start_line = item.get("start_line", "?")
        end_line = item.get("end_line", "?")
        print(f"  - [{symbol_type}] {name}  ::  {file_path}:{start_line}-{end_line}")

    if len(symbols) > limit:
        print(f"  ... and {len(symbols) - limit} more")


def run_hyperdrive_auto(root_dir: Path) -> int:
    print_box("HYPERDRIVE AUTO RUN", "scan -> index -> maps -> verify -> ready")

    print_phase(1, 5, "Target lock")
    print_ok(f"Project root: {root_dir}")
    src_dir = root_dir / "src"
    if not src_dir.exists():
        print_warn("src 폴더가 없습니다. 메뉴 2번에서 분석 대상 폴더를 먼저 바꾸세요.")
        return 1

    python_files = sorted(src_dir.glob("**/*.py"))
    print_ok(f"Python files detected: {len(python_files)}")
    if not python_files:
        print_warn("src 아래 Python 파일이 없습니다.")
        return 1

    print_phase(2, 5, "Index and map ignition")
    captured = io.StringIO()
    try:
        with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
            run_map(root_dir)
    except Exception as exc:
        print_warn(f"Auto run failed: {exc}")
        log_tail = captured.getvalue().strip().splitlines()[-8:]
        if log_tail:
            print("\n--- captured log tail ---")
            for line in log_tail:
                print(line)
        return 1
    print_ok("Indexer completed")
    print_ok("CODEBASE_MAP.md generated")
    print_ok("AI_CODEBASE_MAP.md generated")

    print_phase(3, 5, "System telemetry")
    summary = collect_project_summary(root_dir)
    print_ok(f"Indexed files: {summary['files']}")
    print_ok(f"Symbols: {summary['symbols']} total")
    print_ok(f"Classes: {summary['classes']}")
    print_ok(f"Functions/methods: {summary['functions']}")

    print_phase(4, 5, "Artifact check")
    print_generated_file_status(root_dir)

    print_phase(5, 5, "Navigation preview")
    print_symbol_preview(root_dir)
    print("\nREADY: 메뉴 4에서 코드 조각을 뽑고, 메뉴 5/6/7에서 탐색하면 됩니다.")
    return 0


def print_header(root_dir: Path) -> None:
    print("=" * 64)
    print(" Jjap-Cursor TUI")
    print("=" * 64)
    print(f"분석 대상: {root_dir}")
    print()


def prompt_text(label: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"{label}{suffix}: ").strip()
    return value or default


def pause() -> None:
    input("\nEnter를 누르면 메뉴로 돌아갑니다...")


def change_root(current_root: Path) -> Path:
    print("\n분석할 프로젝트 폴더를 입력하세요.")
    print("예: C:\\work\\my-project")
    raw_path = prompt_text("경로", str(current_root))
    next_root = Path(raw_path).expanduser().resolve()
    if not next_root.exists() or not next_root.is_dir():
        print(f"폴더가 없습니다: {next_root}")
        return current_root
    print(f"분석 대상 변경 완료: {next_root}")
    return next_root


def tui_extract(root_dir: Path) -> int:
    print("\n코드 조각 추출")
    print("형식: 파일경로:시작줄-끝줄")
    print("예: src/main.py:10-40")
    print("여러 개면 한 줄에 하나씩 입력하고, 빈 줄에서 종료합니다.\n")

    requests = []
    while True:
        line = input("> ").strip()
        if not line:
            break
        requests.append(line)
    return run_extract(root_dir, requests, None)


def tui_lookup(root_dir: Path) -> int:
    symbol = prompt_text("\n찾을 클래스/함수 이름")
    if not symbol:
        print("이름이 비어 있습니다.")
        return 1
    return run_lookup(root_dir, symbol)


def tui_retrieve(root_dir: Path) -> int:
    symbol = prompt_text("\n상세 조회할 심볼 이름 또는 ID")
    if not symbol:
        print("심볼이 비어 있습니다.")
        return 1
    return run_retrieve(root_dir, symbol)


def tui_skeleton(root_dir: Path) -> int:
    file_path = prompt_text("\n뼈대를 볼 파일 경로 일부", "main.py")
    if not file_path:
        print("파일 경로가 비어 있습니다.")
        return 1
    return run_skeleton(root_dir, file_path)


def tui_watch(root_dir: Path) -> int:
    print("\n파일 변경 감시를 시작합니다. 종료하려면 Ctrl+C를 누르세요.")
    return run_watch(root_dir)


def run_tui(root_dir: Path) -> int:
    while True:
        print_header(root_dir)
        print("1. Hyperdrive Auto Run")
        print("2. 분석 대상 폴더 바꾸기")
        print("3. 인덱스/맵 만들기")
        print("4. 코드 조각 추출하기")
        print("5. 클래스/함수 검색하기")
        print("6. 심볼 상세 조회하기")
        print("7. 파일 뼈대 보기")
        print("8. 파일 변경 자동 감시 시작")
        print("0. 종료")
        choice = input("\n번호 선택: ").strip()

        try:
            if choice == "1":
                run_hyperdrive_auto(root_dir)
                pause()
            elif choice == "2":
                root_dir = change_root(root_dir)
                pause()
            elif choice == "3":
                run_map(root_dir)
                pause()
            elif choice == "4":
                tui_extract(root_dir)
                pause()
            elif choice == "5":
                tui_lookup(root_dir)
                pause()
            elif choice == "6":
                tui_retrieve(root_dir)
                pause()
            elif choice == "7":
                tui_skeleton(root_dir)
                pause()
            elif choice == "8":
                tui_watch(root_dir)
            elif choice == "0":
                print("종료합니다.")
                return 0
            else:
                print("잘못된 선택입니다. 0~8 중에서 고르세요.")
                pause()
        except KeyboardInterrupt:
            print("\n작업이 중단되었습니다.")
            pause()
        except Exception as exc:
            print(f"\n오류: {exc}")
            pause()


def run_retrieve(root_dir: Path, symbol: str) -> int:
    from cline_tools.jjap_retriever import JjapRetriever

    print(JjapRetriever(root_dir).retrieve_symbol(symbol))
    return 0


def run_lookup(root_dir: Path, symbol: str) -> int:
    from cline_tools.jjap_lookup import lookup_symbol

    old_cwd = Path.cwd()
    try:
        os.chdir(root_dir)
        lookup_symbol(symbol)
    finally:
        os.chdir(old_cwd)
    return 0


def run_skeleton(root_dir: Path, file_path: str) -> int:
    from cline_tools.jjap_lookup import show_skeleton

    old_cwd = Path.cwd()
    try:
        os.chdir(root_dir)
        show_skeleton(file_path)
    finally:
        os.chdir(old_cwd)
    return 0


def run_watch(root_dir: Path) -> int:
    ensure_watchdog()
    return subprocess.call(
        [TARGET_PYTHON, str(WATCHER_SCRIPT)],
        cwd=str(root_dir),
        env=build_env(root_dir),
    )


def main() -> int:
    if len(sys.argv) > 1:
        print("이 도구는 TUI 전용입니다.")
        print("명령어 없이 실행하세요: python start.py")
        return 0
    return run_tui(ROOT_DIR)


if __name__ == "__main__":
    raise SystemExit(main())

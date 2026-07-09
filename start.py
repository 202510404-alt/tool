"""Jjap-Cursor command line entrypoint."""

import argparse
import importlib.util
import os
import subprocess
import sys
import time
from pathlib import Path

from cline_tools.console import configure_utf8_stdio
from cline_tools.semantic_navigator import SemanticNavigator

configure_utf8_stdio()

ROOT_DIR = Path(__file__).parent.resolve()
CLINE_TOOLS_DIR = ROOT_DIR / "cline_tools"

WATCHER_SCRIPT = CLINE_TOOLS_DIR / "jjap_watcher.py"
NAVIGATOR_SCRIPT = CLINE_TOOLS_DIR / "agent_navigator.py"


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
        print("사용법: python start.py extract \"src/app.py:10-30\"")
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


def run_gui(root_dir: Path, no_watch: bool) -> int:
    ensure_watchdog()

    watcher_process = None
    if not no_watch:
        watcher_process = subprocess.Popen(
            [TARGET_PYTHON, str(WATCHER_SCRIPT)],
            cwd=str(root_dir),
            env=build_env(root_dir),
            stdout=sys.stdout,
            stderr=sys.stderr,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        )
        time.sleep(1)
        if watcher_process.poll() is not None:
            print(f"워처 실행 실패. returncode={watcher_process.poll()}")
            return watcher_process.poll() or 1

    try:
        return subprocess.call(
            [TARGET_PYTHON, str(NAVIGATOR_SCRIPT)],
            cwd=str(root_dir),
            env=build_env(root_dir),
        )
    finally:
        if watcher_process and watcher_process.poll() is None:
            watcher_process.terminate()
            try:
                watcher_process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                watcher_process.kill()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Jjap-Cursor 코드 인덱싱/검색/컨텍스트 추출 도구",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT_DIR,
        help="분석할 프로젝트 루트 경로 (기본값: 현재 저장소)",
    )

    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("index", help="src/**/*.py를 스캔해 .jjap_*.json 생성")
    subparsers.add_parser("map", help="인덱스와 CODEBASE_MAP.md/AI_CODEBASE_MAP.md 생성")
    subparsers.add_parser("watch", help="파일 변경 감시 후 맵 자동 갱신")

    gui_parser = subparsers.add_parser("gui", help="Tk GUI 실행")
    gui_parser.add_argument("--no-watch", action="store_true", help="GUI만 실행하고 워처는 실행하지 않음")

    extract_parser = subparsers.add_parser("extract", help="파일:라인 범위 코드 조각 추출")
    extract_parser.add_argument("requests", nargs="*", help='예: "src/app.py:10-30"')
    extract_parser.add_argument("-f", "--file", help="요청 목록 텍스트 파일")

    retrieve_parser = subparsers.add_parser("retrieve", help="인덱싱된 심볼의 상세 컨텍스트 출력")
    retrieve_parser.add_argument("symbol", help="심볼 ID 또는 이름")

    lookup_parser = subparsers.add_parser("lookup", help="심볼 검색")
    lookup_parser.add_argument("symbol", help="검색할 클래스/함수 이름")

    skeleton_parser = subparsers.add_parser("skeleton", help="파일 skeleton 출력")
    skeleton_parser.add_argument("path", help="검색할 파일 경로 일부")

    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root_dir = args.root.resolve()

    if args.command is None:
        print("GUI 없는 환경에서는 아래 CLI 명령을 사용하세요.\n")
        print("자주 쓰는 명령:")
        print('  python start.py extract "src/app.py:10-30"')
        print("  python start.py index")
        print("  python start.py map")
        print("  python start.py lookup MyClass")
        print("  python start.py gui")
        print("\n전체 도움말: python start.py --help")
        return 0

    if args.command == "index":
        return run_index(root_dir)
    if args.command == "map":
        return run_map(root_dir)
    if args.command == "watch":
        return run_watch(root_dir)
    if args.command == "gui":
        return run_gui(root_dir, args.no_watch)
    if args.command == "extract":
        return run_extract(root_dir, args.requests, args.file)
    if args.command == "retrieve":
        return run_retrieve(root_dir, args.symbol)
    if args.command == "lookup":
        return run_lookup(root_dir, args.symbol)
    if args.command == "skeleton":
        return run_skeleton(root_dir, args.path)

    return 2


if __name__ == "__main__":
    raise SystemExit(main())

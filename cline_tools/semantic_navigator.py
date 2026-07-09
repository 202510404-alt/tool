"""Headless-safe code slice extraction engine."""

import json
import re
from pathlib import Path


class SemanticNavigator:
    def __init__(self, root_dir: Path):
        self.root_dir = root_dir.resolve()
        self.symbols_path = self.root_dir / ".jjap_symbols.json"
        self.symbols_data = self._load_database()

    def _load_database(self):
        if not self.symbols_path.exists():
            return {"symbols": []}
        try:
            with open(self.symbols_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"symbols": []}

    def extract_multi_slices(self, raw_prompt: str):
        """Extract every ``path:start-end`` or ``path:line`` request from text."""
        pattern = r"([a-zA-Z0-9_\-\./\\]+)\s*:\s*(\d+)(?:\s*-\s*(\d+))?"
        matches = re.findall(pattern, raw_prompt)
        results = []

        for idx, match in enumerate(matches, start=1):
            file_rel_path = match[0].strip().replace("\\", "/")
            start_line = int(match[1])
            end_line = int(match[2]) if match[2] else start_line

            if start_line < 1 or end_line < start_line:
                sliced_code = "⚠️ 라인 범위가 올바르지 않습니다."
            else:
                full_file_path = (self.root_dir / file_rel_path).resolve()
                try:
                    full_file_path.relative_to(self.root_dir)
                except ValueError:
                    sliced_code = f"⚠️ 프로젝트 루트 밖의 파일은 읽을 수 없습니다: {file_rel_path}"
                else:
                    sliced_code = self._read_slice(full_file_path, file_rel_path, start_line, end_line)

            results.append({
                "req_num": idx,
                "file": file_rel_path,
                "line_range": f"{start_line} ~ {end_line}",
                "code": sliced_code,
            })

        return results

    def _read_slice(self, full_file_path: Path, file_rel_path: str, start_line: int, end_line: int) -> str:
        if not full_file_path.exists():
            return f"⚠️ 실제 디스크에 파일이 존재하지 않습니다: {file_rel_path}"

        try:
            with open(full_file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except Exception as e:
            return f"⚠️ 소스코드 로드 실패: {e}"

        max_lines = len(lines)
        s_idx = max(0, start_line - 1)
        e_idx = min(max_lines, end_line)
        target_lines = lines[s_idx:e_idx]

        if not target_lines:
            return f"⚠️ 지정한 라인 범위가 파일의 총 라인수({max_lines})를 벗어났습니다."

        return "".join(f"{line_no:4d} | {line}" for line_no, line in enumerate(target_lines, start=start_line))

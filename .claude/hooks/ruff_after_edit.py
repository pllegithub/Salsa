"""PostToolUse hook: format and lint a Python file after Claude edits it.

Reads the hook payload from stdin. Exits 2 with ruff's output on stderr when lint errors remain,
so Claude sees them and fixes them. Does nothing for non-Python files.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def find_ruff(project_dir: Path) -> str | None:
    for candidate in (
        project_dir / ".venv" / "Scripts" / "ruff.exe",
        project_dir / ".venv" / "bin" / "ruff",
    ):
        if candidate.is_file():
            return str(candidate)
    return shutil.which("ruff")


def main() -> int:
    payload = json.loads(sys.stdin.read())
    file_path = payload.get("tool_input", {}).get("file_path")
    if not file_path or Path(file_path).suffix != ".py":
        return 0

    project_dir = Path(os.environ["CLAUDE_PROJECT_DIR"])
    ruff = find_ruff(project_dir)
    if ruff is None:
        print("ruff not installed; skipped format and lint.", file=sys.stderr)
        return 0

    subprocess.run([ruff, "format", "--quiet", file_path], check=False)
    lint = subprocess.run(
        [ruff, "check", "--fix", "--quiet", file_path],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if lint.returncode != 0:
        print(lint.stdout + lint.stderr, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

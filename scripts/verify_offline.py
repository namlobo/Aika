"""Verify Aika operates with zero outbound network connections in strict offline mode."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    pytest_exe = ROOT / "backend" / ".venv" / "Scripts" / "pytest.exe"
    cmd = [
        str(pytest_exe if pytest_exe.exists() else sys.executable),
        *([] if pytest_exe.exists() else ["-m", "pytest"]),
        str(ROOT / "backend" / "tests" / "test_offline_privacy.py"),
        "-v",
    ]
    print("Running Aika offline & privacy verification:", " ".join(cmd))
    return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())

"""Check actual checkout bytes, including paths containing whitespace."""

import os
import subprocess
from pathlib import Path

names = subprocess.check_output(["git", "ls-files", "-z", "--", "*.sh"])
scripts = [Path(os.fsdecode(name)) for name in names.split(b"\0") if name]
for script in scripts:
    if b"\r" in script.read_bytes():
        raise SystemExit(f"CR in shell script: {script}")
print(f"LF check: {len(scripts)} tracked shell scripts")

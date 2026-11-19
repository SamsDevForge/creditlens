"""Reject tracked credentials and Python cache artifacts without printing their values."""
from pathlib import Path
import re
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\0")
bad = []
pattern = re.compile(rb"AIza[A-Za-z0-9_-]{30,}|gsk_[A-Za-z0-9]{25,}|ghp_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{30,}")
for name in filter(None, paths):
    path = root / name
    if not path.is_file():
        continue
    if "__pycache__" in path.parts or path.suffix in {".pyc", ".env"} or (path.name.startswith(".env") and not path.name.endswith(".example")):
        bad.append(name)
    elif path.stat().st_size < 2_000_000 and path.suffix not in {".png", ".jpg", ".webp"} and pattern.search(path.read_bytes()):
        bad.append(name)
if bad:
    print("Credential/cache review required for these tracked paths:\n" + "\n".join(sorted(set(bad))))
    sys.exit(1)
print("Tracked-file secret and cache checks passed.")

from __future__ import annotations

import subprocess
from pathlib import Path


def git(root: str | Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=A Writer", "-c", "user.email=a@localhost",
         "-c", "commit.gpgsign=false", *args],
        capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {done.stderr or done.stdout}")
    return done.stdout.strip()


def written(root: str | Path, name: str, text: str) -> None:
    at = Path(root, name)
    at.parent.mkdir(parents=True, exist_ok=True)
    at.write_text(text, encoding="utf-8")


def committed(root: str | Path, name: str, text: str, said: str = "write") -> str:
    written(root, name, text)
    git(root, "add", "--all")
    git(root, "commit", "-q", "-m", f"{said} {name}")
    return git(root, "rev-parse", "HEAD")

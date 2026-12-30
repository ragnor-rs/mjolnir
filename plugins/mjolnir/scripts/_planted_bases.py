from __future__ import annotations

import contextlib
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Iterator, Protocol
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _base_conflict as conflict  # noqa: E402
import _git_refs as git_refs  # noqa: E402

WORK = "feature/1-a-change"
FAST = 0.2
CLEARED_WITHIN = 5.0


class Check(Protocol):
    def __call__(self, name: str, ok: bool, detail: object = "") -> None: ...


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


def ready_to_land(root: str | Path, beside: str, name: str, text: str) -> str:
    git(root, "clone", "-q", git(root, "remote", "get-url", "origin"), beside)
    committed(beside, name, text, "land")
    return f"git -C {shlex.quote(beside)} push -q origin HEAD:main"


@contextlib.contextmanager
def read_at_once() -> Iterator[None]:
    with mock.patch.object(git_refs, "merged_with_commit", no_host()), \
            mock.patch.object(conflict, "EVERY", FAST), \
            mock.patch.object(conflict, "SHARED_FOR", 0.0):
        yield


def is_running(pid_file: str) -> bool:
    pid = int(Path(pid_file).read_text(encoding="utf-8"))
    until = time.monotonic() + CLEARED_WITHIN
    while time.monotonic() < until:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        time.sleep(0.05)
    return True


class Planted:
    def __init__(self, scratch: str, name: str) -> None:
        self.at = os.path.join(scratch, name)
        self.remote = os.path.join(self.at, "remote.git")
        self.other = os.path.join(self.at, "other")
        self.mine = os.path.join(self.at, "mine")
        os.makedirs(self.at)
        git(self.at, "init", "-q", "--bare", "--initial-branch=main", self.remote)
        git(self.at, "clone", "-q", self.remote, self.other)
        git(self.other, "checkout", "-q", "-B", "main")
        written(self.other, "shared.txt", "one\ntwo\nthree\n")
        committed(self.other, "beside.txt", "beside\n")
        git(self.other, "push", "-q", "origin", "main")
        git(self.at, "clone", "-q", self.remote, self.mine)
        git(self.mine, "checkout", "-q", "-b", WORK)

    def moves(self, name: str, text: str) -> str:
        made = committed(self.other, name, text, "land")
        git(self.other, "push", "-q", "origin", "HEAD:main")
        return made

    def fresh(self) -> None:
        for one in Path(self.mine, ".git", "mjolnir", "base").glob("*.json"):
            one.unlink()

    def read(self, revision: str = "", seconds: float = 30.0) -> conflict.Reading:
        self.fresh()
        return conflict.read(self.mine, revision=revision, branch=WORK if revision else "",
                             seconds=seconds)


def as_it_stood(root: str) -> tuple[str, bytes, str, str]:
    return (git(root, "status", "--porcelain"), Path(root, ".git", "index").read_bytes(),
            git(root, "count-objects"), git(root, "for-each-ref"))


class _NoHost(Protocol):
    def __call__(self, *args: object, **more: object) -> tuple[bool | None, str]: ...


def no_host(landed: bool | None = None, why: str = "") -> _NoHost:
    def answer(*_args: object, **_more: object) -> tuple[bool | None, str]:
        return landed, why
    return answer

from __future__ import annotations

import dataclasses
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _exclusive as exclusive  # noqa: E402
import _git_refs as git_refs  # noqa: E402
import holder  # noqa: E402
from _values import Value  # noqa: E402

SECONDS = 20.0


@dataclasses.dataclass(frozen=True)
class Place:
    tree: str
    branch: str
    ours: bool


class Unread(Exception):
    pass


def _answers(tree: str | Path, *args: str) -> subprocess.CompletedProcess[str]:
    try:
        return git_refs.git(tree, *args, check=False, timeout=SECONDS)
    except (git_refs.ClaimError, OSError, subprocess.TimeoutExpired) as error:
        raise Unread(f"`git {args[0]}` did not answer in {tree} "
                     f"({type(error).__name__})") from error


def _held_here(tree: str | Path, commit: str) -> bool:
    return _answers(tree, "cat-file", "-e", f"{commit}^{{commit}}").returncode == 0


def carries(tree: str | Path, older: str, newer: str) -> bool:
    asked = _answers(tree, "merge-base", "--is-ancestor", older, newer)
    if asked.returncode not in (0, 1) and _held_here(tree, older) and _held_here(tree, newer):
        raise Unread(f"`git merge-base` failed in {tree}: {asked.stderr.strip()[:200]}")
    return asked.returncode == 0


def _trees(root: str | Path) -> list[tuple[str, str]]:
    listed = _answers(root, "worktree", "list", "--porcelain")
    if listed.returncode != 0:
        raise Unread(f"`git worktree` failed in {root}: {listed.stderr.strip()[:200]}")
    found: list[tuple[str, str]] = []
    tree = ""
    for line in listed.stdout.splitlines():
        if line.startswith("worktree "):
            tree = line[len("worktree "):]
        elif line.startswith("branch " + git_refs.REFS_PREFIX):
            found.append((tree, line[len("branch " + git_refs.REFS_PREFIX):]))
    return found


def _ours(tree: str, session: str, standing: str) -> bool:
    kind = holder.verdict_for_tree(tree, session, take_over=False).kind
    if kind != holder.FREE:
        return kind == holder.HOLDS
    here, there = Path(standing).resolve(), Path(tree).resolve()
    inside = holder.tree_of(here)
    return inside[0] == there if inside is not None else (
        holder.tree_of(there) is None and (here == there or there in here.parents))


def of(root: str | Path, commit: str, *, protected: Value = None, session: str | None = None,
       standing: str | None = None) -> Place | None:
    asking = holder.identity() if session is None else session
    at = os.getcwd() if standing is None else standing
    found = [Place(tree, branch, _ours(tree, asking, at)) for tree, branch in _trees(root)
             if not exclusive.held_name(tree, branch, protected) and carries(tree, commit, "HEAD")]
    return next((one for one in found if one.ours), found[0] if found else None)

#!/usr/bin/env python3
"""A version's own branch: created, cut from, and its fixes brought back (§ 34).

A grouping whose `ref_prefix` composes `<ref_prefix><version>` sends a value's
claims to that branch once the remote holds it (§ 10). This carrier is what
makes the branch exist, holds a cut to it, and carries what landed on it back to
the remote's default. ⛔ **Every ref it names is composed through
`Config.grouping_ref`**, the one composition the gate and the claim read: a
second composition is a branch created where no claim will look for it.

⛔ **Its boundary, which is not `release.py`'s.** That carrier writes files and
nothing else. This one performs three acts and no others:

  * **one push**, creating `<ref_prefix><version>` at the remote default's tip
    under the claim's create-only lease, so an existing branch of that name is
    refused rather than fast-forwarded, and the creation is read back;
  * **commits on a branch cut from the default**, one `cherry-pick -x` per
    commit the version's branch carries and the default does not, which the
    finishing role lands as a change like any other;
  * **reads** -- the remote's heads, a tree's head, a commit's files.

No tag, no merge, no force, and ⛔ **no deletion**: a version's branch outlives
its cut, since a later item of that version whose branch were gone would be cut
from the default.

Usage:
    release_branch.py branch --version V [--item N]...    create the branch
    release_branch.py tag-commit --version V              the commit a tag belongs on
    release_branch.py bring-back --version V [--list]     carry the branch's fixes
    release_branch.py bring-back --version V --continue   after a conflict is resolved

Exit status: 0 the act was performed or the answer produced, 1 refused and the
report names why, 2 the configuration could not be read.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, Protocol, TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _git_refs as git_refs  # noqa: E402 -- the remote's heads, the default, the lease
import config  # noqa: E402 -- the one reader of the surface
import _version_files as version_files  # noqa: E402

REMOTE = "origin"

# The key a branch step refuses without, named as the reader names it.
REF_PREFIX_KEY = f"{config.GROUPING_KEY}.ref_prefix"

# What `cherry-pick -x` appends, and what a commit carried to the default by an
# earlier bring-back is recognised by after a squash landing has merged several
# picks into one patch that `git cherry` no longer matches one by one.
CARRIED = re.compile(r"^\(cherry picked from commit ([0-9a-f]{40})\)$", re.MULTILINE)


class Releasing(Protocol):
    """The accessors this carrier reads off a configuration."""

    def grouping_ref(self, value: str, name: str | None = None) -> str | None: ...

    def release(self) -> config.Block | None: ...


class Answer(TypedDict):
    holds: bool
    report: list[str]


def _git(root: str, *args: str) -> subprocess.CompletedProcess[str]:
    return git_refs.git(root, *args, check=False)


def _out(root: str, *args: str) -> str:
    return git_refs.git(root, *args).stdout.strip()


def composed_ref(configuration: Releasing, version: str) -> str | None:
    """`<ref_prefix><version>`, or None where the grouping states no prefix or there is none."""
    try:
        return configuration.grouping_ref(version)
    except config.ConfigError:
        return None


def _regex_files(configuration: Releasing) -> list[config.Block]:
    stated = configuration.release()
    if stated is None:
        return []
    return [entry for entry in config.as_blocks(stated["files"]) if entry["kind"] == "regex"]


def _captured(entry: config.Block, text: str) -> set[str]:
    pattern = re.compile(config.as_text(entry["pattern"]))
    return {match.group(config.VERSION_CAPTURE) for match in pattern.finditer(text)}


def _fetched(root: str, remote: str, branch: str) -> str | None:
    """The remote-tracking ref for `branch` after a fetch, or None where it could not be read."""
    tracking = f"refs/remotes/{remote}/{branch}"
    done = _git(root, "fetch", "--quiet", remote, f"+{git_refs.REFS_PREFIX}{branch}:{tracking}")
    return tracking if done.returncode == 0 else None


# --- the branch step ---------------------------------------------------------


def branch(configuration: Releasing, root: str, version: str, items: list[str],
           remote: str = REMOTE) -> Answer:
    """Create `<ref_prefix><version>` on the remote at the default's tip, or refuse."""
    ref = composed_ref(configuration, version)
    if not ref:
        return {"holds": False, "report": [
            f"Refused: the grouping states no `{REF_PREFIX_KEY}`, so no branch is composed for "
            f"{version} and nothing was pushed (§ 34)."]}
    try:
        held = git_refs.remote_ref_sha(root, remote, ref)
        default = git_refs.integration_branch(root, remote)
        tip = git_refs.remote_ref_sha(root, remote, default)
    except git_refs.ClaimError as error:
        return {"holds": False, "report": [f"Refused: {error}. Nothing was pushed (§ 34)."]}
    if held:
        return {"holds": False, "report": [
            f"Refused: `{ref}` already exists on `{remote}` at {held}, so no ref changed (§ 34)."]}
    if not tip or not _fetched(root, remote, default):
        return {"holds": False, "report": [
            f"Refused: the tip of `{default}` on `{remote}` could not be read, so nothing was "
            "pushed (§ 34)."]}
    target = git_refs.REFS_PREFIX + ref
    pushed = _git(root, "push", "--porcelain", git_refs.LEASE.format(ref=target), remote,
                  f"{tip}:{target}")
    after = git_refs.remote_ref_sha(root, remote, ref)
    if pushed.returncode != 0 or not git_refs._push_created_ref(pushed.stdout, ref) or after != tip:
        return {"holds": False, "report": [
            f"Refused: the push did not create `{ref}` on `{remote}` "
            f"({(pushed.stderr or pushed.stdout).strip() or 'no output'}); it now reads "
            f"{after or 'absent'} (§ 34)."]}
    report = [f"`{ref}` created on `{remote}` at {tip}, the tip of `{default}` (§ 34)."]
    for item in items:
        for name, _sha in git_refs.refs_for_item(root, remote, item):
            report.append(
                f"Item {item}'s claim `{name}` was cut from `{default}`; under the targeting rule "
                f"its finishing role now stops naming `{default}` and `{ref}`, and the person "
                "decides it (§ 10).")
    report.append(
        f"Next, on a branch cut from `{default}`: `release.py develop --branched {version}`, "
        "landed through the finishing role, so the default carries the next version's "
        "development version (§ 34).")
    return {"holds": True, "report": report}


# --- the cut, held to the branch --------------------------------------------


def cut_refusal(configuration: Releasing, version: str, root: str,
                remote: str = REMOTE) -> str | None:
    """Why a cut of `version` may not plan or write in this tree, or None.

    Where the remote holds `<ref_prefix><version>`, the tree's HEAD has to be at
    that branch's remote tip; a tree at the default carries the next version's
    work. A remote that could not be read is a refusal, never a pass.
    """
    ref = composed_ref(configuration, version)
    if not ref or not git_refs.remote_url(root, remote):
        return None
    try:
        tip = git_refs.remote_ref_sha(root, remote, ref)
    except git_refs.ClaimError as error:
        return f"whether `{remote}` holds `{ref}` could not be read ({error}) (§ 34)"
    if tip is None:
        return None
    head = _git(root, "rev-parse", "HEAD").stdout.strip()
    if head != tip:
        return (f"`{ref}` is on `{remote}` at {tip}, and this tree's HEAD is {head or 'unread'}: "
                f"a cut of {version} is planned and written only on `{ref}` (§ 34)")
    return None


def held_ref(configuration: Releasing, version: str, root: str,
             remote: str = REMOTE) -> str | None:
    """`<ref_prefix><version>` where the remote holds it; None where it does not or is unread."""
    ref = composed_ref(configuration, version)
    if not ref or not git_refs.remote_url(root, remote):
        return None
    try:
        return ref if git_refs.remote_ref_sha(root, remote, ref) else None
    except git_refs.ClaimError:
        return None


def tag_commit(configuration: Releasing, root: str, version: str,
               remote: str = REMOTE) -> Answer:
    """The commit on `<ref_prefix><version>` the tag belongs on, read off the remote."""
    ref = composed_ref(configuration, version)
    if not ref:
        return {"holds": False, "report": [
            f"Refused: the grouping states no `{REF_PREFIX_KEY}` (§ 34)."]}
    try:
        tip = git_refs.remote_ref_sha(root, remote, ref)
    except git_refs.ClaimError as error:
        return {"holds": False, "report": [f"Refused: {error} (§ 34)."]}
    if not tip or not _fetched(root, remote, ref):
        return {"holds": False, "report": [f"Refused: `{ref}` is not on `{remote}` (§ 34)."]}
    wrong: list[str] = []
    for entry in _regex_files(configuration):
        path = config.as_text(entry["path"])
        shown = _git(root, "show", f"{tip}:{path}")
        if shown.returncode != 0:
            if not entry.get("optional"):
                wrong.append(f"{path} is not in {tip}")
            continue
        found = _captured(entry, shown.stdout)
        if found != {version}:
            wrong.append(f"{path} carries {', '.join(sorted(found)) or 'nothing'}")
    if wrong:
        return {"holds": False, "report": [
            f"The tip of `{ref}`, {tip}, does not carry {version}: " + "; ".join(wrong)
            + ". The version write has not landed there (§ 34)."]}
    return {"holds": True, "report": [
        f"The tag for {version} belongs on {tip}, the tip of `{ref}`, whose files carry "
        f"{version}. The tag is the project's own act (§ 34)."]}


# --- bringing fixes back ------------------------------------------------------


class _Ground(TypedDict):
    ref: str
    default: str
    fork: str
    tracking: str


def _ground(configuration: Releasing, root: str, version: str, remote: str,
            resume: bool = False) -> tuple[_Ground | None, str | None]:
    ref = composed_ref(configuration, version)
    if not ref:
        return None, f"the grouping states no `{REF_PREFIX_KEY}`"
    try:
        default = git_refs.integration_branch(root, remote)
    except git_refs.ClaimError as error:
        return None, str(error)
    current = _git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if current in ("", "HEAD", default, ref):
        return None, (f"this tree is on `{current or 'nothing'}`; the fixes are carried on a "
                      f"branch cut from `{default}`, never on `{default}` or `{ref}` themselves")
    tracking = _fetched(root, remote, ref)
    on_default = _fetched(root, remote, default)
    if not tracking or not on_default:
        return None, f"`{ref}` or `{default}` could not be read from `{remote}`"
    # A resumed pick is on the branch the first run accepted; the default moving since is the
    # finishing role's to take in by merge, never a reason to strand the resolved pick.
    if not resume and _git(root, "merge-base", "--is-ancestor", on_default,
                           "HEAD").returncode != 0:
        return None, f"this branch was not cut from the tip of `{default}`; cut it again from there"
    fork = _git(root, "merge-base", on_default, tracking).stdout.strip()
    if not fork:
        return None, f"`{ref}` shares no history with `{default}`"
    return {"ref": ref, "default": default, "fork": fork, "tracking": tracking}, None


def version_only(configuration: Releasing, root: str, sha: str) -> bool:
    """Whether a commit changes nothing but the version capture of `regex` files: a version write.

    Read by replaying the commit's version onto each file's parent text through the file's own
    pattern: where that reproduces the commit's text in every file it touched, the commit is the
    version write, which the default never takes (it keeps its own development version).
    """
    by_path = {config.as_text(entry["path"]): entry for entry in _regex_files(configuration)}
    touched = _out(root, "diff-tree", "--no-commit-id", "--name-only", "-r", sha).split()
    if not touched or any(path not in by_path for path in touched):
        return False
    for path in touched:
        entry = by_path[path]
        after = _git(root, "show", f"{sha}:{path}")
        before = _git(root, "show", f"{sha}~1:{path}")
        if after.returncode != 0 or before.returncode != 0:
            return False
        written = _captured(entry, after.stdout)
        if len(written) != 1:
            return False
        if version_files._applied(entry, before.stdout, next(iter(written))) != after.stdout:
            return False
    return True


def _present(root: str, sha: str) -> bool:
    """Whether the commit's changes are already in this tree: its patch applies in reverse.

    What a squash landing of several picks leaves, where neither `git cherry` (one combined patch)
    nor an `-x` line (a message the landing rewrote) recognises a commit already carried.
    """
    patch = _git(root, "diff", "--binary", f"{sha}~1", sha).stdout
    if not patch.strip():
        return True
    checked = subprocess.run(["git", "-C", root, "apply", "--reverse", "--check", "-"],
                             input=patch, capture_output=True, text=True)
    return checked.returncode == 0


def to_carry(configuration: Releasing, root: str,
             ground: _Ground) -> tuple[list[str], list[str], list[str]]:
    """`(the commits still to carry, oldest first; the version writes left; the merges)`."""
    fork, tracking = ground["fork"], ground["tracking"]
    merges = _out(root, "rev-list", "--merges", f"{fork}..{tracking}").split()
    marked = _out(root, "cherry", "HEAD", tracking, fork)
    unmatched = {line[2:].strip() for line in marked.splitlines() if line.startswith("+ ")}
    carried = {found.group(1)
               for found in CARRIED.finditer(_out(root, "log", "--format=%B", f"{fork}..HEAD"))}
    order = _out(root, "rev-list", "--reverse", "--no-merges", f"{fork}..{tracking}").split()
    candidates = [sha for sha in order
                  if sha in unmatched and sha not in carried and not _present(root, sha)]
    writes = [sha for sha in candidates if version_only(configuration, root, sha)]
    return [sha for sha in candidates if sha not in writes], writes, merges


def _versions(configuration: Releasing, root: str) -> dict[str, str]:
    """Each `regex` file's one version in the tree, by path."""
    held: dict[str, str] = {}
    for entry in _regex_files(configuration):
        path = config.as_text(entry["path"])
        full = os.path.join(root, path)
        if os.path.exists(full):
            found = _captured(entry, Path(full).read_text(encoding="utf-8"))
            if len(found) == 1:
                held[path] = next(iter(found))
    return held


def _keep_versions(configuration: Releasing, root: str, before: dict[str, str]) -> list[str]:
    """Write each moved version capture back to the tree's own; the paths rewritten."""
    moved: list[str] = []
    for entry in _regex_files(configuration):
        path = config.as_text(entry["path"])
        if path not in before:
            continue
        full = os.path.join(root, path)
        text = Path(full).read_text(encoding="utf-8")
        if _captured(entry, text) != {before[path]}:
            Path(full).write_text(version_files._applied(entry, text, before[path]), encoding="utf-8")
            moved.append(path)
    return moved


def _settle_pick(configuration: Releasing, root: str, sha: str,
                 before: dict[str, str]) -> str:
    """Restore the versions in the pick just committed; drop it where nothing is left."""
    moved = _keep_versions(configuration, root, before)
    if moved:
        git_refs.git(root, "add", "--", *moved)
        git_refs.git(root, "commit", "--quiet", "--amend", "--no-edit", "--allow-empty")
    if _git(root, "diff", "--quiet", "HEAD~1", "HEAD").returncode == 0:
        git_refs.git(root, "reset", "--quiet", "--soft", "HEAD~1")
        return f"{sha} dropped: it carried only the version write"
    kept = " (its version hunks left out)" if moved else ""
    return f"{sha} carried as {_out(root, 'rev-parse', 'HEAD')}{kept}"


def bring_back(configuration: Releasing, root: str, version: str, *, listing: bool = False,
               resume: bool = False, remote: str = REMOTE) -> Answer:
    """Carry every commit `<ref_prefix><version>` holds and the default does not, by `-x` picks."""
    ground, why = _ground(configuration, root, version, remote, resume)
    if ground is None:
        return {"holds": False, "report": [f"Refused: {why} (§ 34)."]}
    report: list[str] = []
    before = _versions(configuration, root)
    picking = _git(root, "rev-parse", "-q", "--verify", "CHERRY_PICK_HEAD").stdout.strip()
    if picking and not resume:
        return {"holds": False, "report": [
            f"Refused: the pick of {picking} is unresolved in this tree; resolve it and run "
            "again with --continue (§ 34)."]}
    if resume:
        if not picking:
            return {"holds": False, "report": ["Refused: no pick is in progress (§ 34)."]}
        if _git(root, "diff", "--name-only", "--diff-filter=U").stdout.strip():
            return {"holds": False, "report": [
                f"Refused: the pick of {picking} still has unmerged paths (§ 34)."]}
        message = _out(root, "log", "-1", "--format=%B", picking)
        note = Path(tempfile.mkstemp(prefix="bring-back-")[1])
        note.write_text(f"{message}\n\n(cherry picked from commit {picking})\n", encoding="utf-8")
        git_refs.git(root, "commit", "--quiet", "--allow-empty", "-F", str(note))
        note.unlink()
        report.append(_settle_pick(configuration, root, picking, before))
    pending, writes, merges = to_carry(configuration, root, ground)
    if merges:
        return {"holds": False, "report": [
            f"Refused: `{ground['ref']}` carries merge commits since it forked "
            f"({', '.join(merges)}); a fix lands there as one commit (§ 2, § 34)."]}
    if writes:
        report.append(f"Not carried, being version writes the default does not take: "
                      f"{', '.join(writes)} (§ 34).")
    if listing:
        report.insert(0, f"To carry from `{ground['ref']}` onto this branch: "
                      + (", ".join(pending) if pending else "nothing") + " (§ 34).")
        return {"holds": True, "report": report}
    for sha in pending:
        picked = _git(root, "cherry-pick", "-x", sha)
        if picked.returncode != 0:
            left = pending[pending.index(sha) + 1:]
            report.append(
                f"{sha} conflicts: resolve it in this tree, stage it, and run again with "
                "--continue" + (f"; still to carry after it: {', '.join(left)}" if left else ""))
            return {"holds": False, "report": report}
        report.append(_settle_pick(configuration, root, sha, before))
    report.append(
        f"Nothing is left to carry from `{ground['ref']}`. The change lands on "
        f"`{ground['default']}` through the finishing role; `{ground['ref']}` is kept (§ 34).")
    return {"holds": True, "report": report}


def _arguments() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("what", nargs="?", choices=("branch", "tag-commit", "bring-back"))
    parser.add_argument("--version", dest="version")
    parser.add_argument("--item", dest="items", action="append", default=None)
    parser.add_argument("--repo-root", default=None)
    parser.add_argument("--skills-root", default=None)
    parser.add_argument("--remote", default=REMOTE)
    parser.add_argument("--list", dest="listing", action="store_true")
    parser.add_argument("--continue", dest="resume", action="store_true")
    return parser


class _Arguments(argparse.Namespace):
    """What `main`'s parser hands back, an attribute per argument."""

    what: str | None
    version: str | None
    items: list[str] | None
    repo_root: str | None
    skills_root: str | None
    remote: str
    listing: bool
    resume: bool


def main(argv: list[str] | None = None) -> int:
    parser = _arguments()
    args = parser.parse_args(argv, namespace=_Arguments())
    what, version, remote = args.what, args.version, args.remote
    if not what or not version:
        parser.error("name the act and the version: branch | tag-commit | bring-back --version V")
    skills_root = args.skills_root or os.getcwd()
    root = args.repo_root or skills_root
    try:
        configuration = config.load(skills_root)
    except (config.ConfigError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    items, listing, resume = list(args.items or []), args.listing, args.resume
    acts: dict[str, Callable[[], Answer]] = {
        "branch": lambda: branch(configuration, root, version, items, remote),
        "tag-commit": lambda: tag_commit(configuration, root, version, remote),
        "bring-back": lambda: bring_back(configuration, root, version, listing=listing,
                                         resume=resume, remote=remote),
    }
    answer = acts[what]()
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return 0 if answer["holds"] else 1

if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, main))

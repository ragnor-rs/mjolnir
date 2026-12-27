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
    release_branch.py --self-test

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
    import release  # noqa: PLC0415 -- the one composition of a file's new text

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
        if release._applied(entry, before.stdout, next(iter(written))) != after.stdout:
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
    import release  # noqa: PLC0415 -- the one composition of a file's new text

    moved: list[str] = []
    for entry in _regex_files(configuration):
        path = config.as_text(entry["path"])
        if path not in before:
            continue
        full = os.path.join(root, path)
        text = Path(full).read_text(encoding="utf-8")
        if _captured(entry, text) != {before[path]}:
            Path(full).write_text(release._applied(entry, text, before[path]), encoding="utf-8")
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


# --- the suite -----------------------------------------------------------------


class _HeadsRead(Protocol):
    """`claim.remote_ref_sha`'s shape, which the suite plants a racing read in place of."""

    def __call__(self, root: str | Path, remote: str, branch: str,
                 timeout: float | None = None) -> str | None: ...


class _Stated:
    """A configuration stating one grouping prefix and the release facet, and nothing else."""

    def __init__(self, prefix: str | None, release: config.Block | None) -> None:
        self.prefix = prefix
        self.stated = release

    def grouping_ref(self, value: str, name: str | None = None) -> str | None:
        return f"{self.prefix}{value}" if self.prefix else None

    def release(self) -> config.Block | None:
        return self.stated


VERSION_FILE = "plugin.json"
PATTERN = '"version": "(?P<version>[0-9]+\\.[0-9]+\\.[0-9]+(?:-dev)?)"'
FACET: config.Block = {
    "carrier": "list",
    "files": [{"path": VERSION_FILE, "kind": "regex", "pattern": PATTERN,
               "replace": '"version": "{version}"'}],
    "publishes_packages": False,
    "changelog_ci_owned": False,
    "development": {"suffix": "-dev", "next": "minor"},
}


def _world(tmp: str) -> tuple[str, str, str]:
    """A bare remote on `main` whose file carries 0.2.0-dev, and two clones."""
    origin = os.path.join(tmp, "origin.git")
    subprocess.run(["git", "init", "--quiet", "--bare", "--initial-branch=main", origin],
                   check=True)
    clones: list[str] = []
    for name in ("seed", "one", "two"):
        path = os.path.join(tmp, name)
        subprocess.run(["git", "clone", "--quiet", origin, path], check=True,
                       capture_output=True)
        for key, value in (("user.email", name), ("user.name", name)):
            git_refs.git(path, "config", key, value)
        clones.append(path)
    seed = clones[0]
    _write(seed, VERSION_FILE, '{"version": "0.2.0-dev"}\n')
    _write(seed, "code.txt", "line one\n")
    git_refs.git(seed, "add", ".")
    git_refs.git(seed, "commit", "--quiet", "-m", "seed")
    git_refs.git(seed, "branch", "-M", "main")
    git_refs.git(seed, "push", "--quiet", "origin", "main")
    for path in clones[1:]:
        git_refs.git(path, "fetch", "--quiet", "origin")
        git_refs.git(path, "checkout", "--quiet", "-B", "main", "origin/main")
        git_refs.git(path, "remote", "set-head", "origin", "main")
    return origin, clones[1], clones[2]


def _write(root: str, path: str, text: str) -> None:
    Path(root, path).write_text(text, encoding="utf-8")


def _read(root: str, path: str) -> str:
    return Path(root, path).read_text(encoding="utf-8")


def _on_remote(origin: str, ref: str) -> str:
    return git_refs.git(origin, "rev-parse", "--verify", "--quiet", f"refs/heads/{ref}",
                     check=False).stdout.strip()


def _commit(root: str, message: str) -> str:
    git_refs.git(root, "add", ".")
    git_refs.git(root, "commit", "--quiet", "-m", message)
    return _out(root, "rev-parse", "HEAD")


def _land(root: str, branch_name: str, onto: str) -> None:
    """Squash-land `branch_name` onto `onto` on the remote, as the finishing role's method does."""
    git_refs.git(root, "fetch", "--quiet", "origin")
    git_refs.git(root, "checkout", "--quiet", "-B", onto, f"origin/{onto}")
    git_refs.git(root, "merge", "--quiet", "--squash", branch_name)
    git_refs.git(root, "commit", "--quiet", "-m", f"land {branch_name}")
    git_refs.git(root, "push", "--quiet", "origin", onto)


def self_test() -> int:
    failures: list[str] = []

    def check(label: str, held: bool, detail: object = "") -> None:
        print(f"  {'ok  ' if held else 'FAIL'}  {label}")
        if not held:
            failures.append(label)
            print(f"          {detail}")

    import release  # noqa: PLC0415 -- the development step and the plan are that carrier's

    stated = _Stated("release/", FACET)
    with tempfile.TemporaryDirectory() as tmp:
        origin, one, two = _world(tmp)
        main_tip = _on_remote(origin, "main")

        print("Branching a version:")
        answer = branch(stated, one, "0.2.0", [])
        listed = git_refs.git(one, "ls-remote", "--heads", "origin", "release/0.2.0").stdout
        check("⛔ branching 0.2.0 creates release/0.2.0 at the default's tip",
              answer["holds"] and listed.split("\t")[0] == main_tip, f"{answer} {listed!r}")
        again = branch(stated, one, "0.2.0", [])
        check("⛔ branching it again is refused, naming the ref, and no ref changes",
              not again["holds"] and "`release/0.2.0` already exists" in again["report"][0]
              and _on_remote(origin, "release/0.2.0") == main_tip, again)
        # ⛔ A branch at an ancestor would be fast-forwarded by a plain push: the lease refuses.
        git_refs.git(two, "push", "--quiet", "origin", f"{main_tip}:refs/heads/release/0.9.0")
        _write(two, "code.txt", "line one\nmoved on\n")
        git_refs.git(two, "push", "--quiet", "origin", f"{_commit(two, 'moved')}:refs/heads/main")
        ahead = branch(stated, one, "0.9.0", [])
        check("⛔ an existing branch behind the default is refused, never fast-forwarded",
              not ahead["holds"] and _on_remote(origin, "release/0.9.0") == main_tip, ahead)
        # ⛔ The lease's own arm: the ref appears after the read and before the push, planted by
        # a read that answers absent once. With the lease the push is refused; with the lease
        # planted away it fast-forwards the branch, which is the red this check reads.
        real_read = git_refs.remote_ref_sha

        def raced(ref: str) -> _HeadsRead:
            asked: list[str] = []

            def read(root: str | Path, remote: str, branch: str,
                     timeout: float | None = None) -> str | None:
                if branch == ref and not asked:
                    asked.append(branch)
                    return None
                return real_read(root, remote, branch, timeout=timeout)

            return read

        lease = git_refs.LEASE
        for ref, planted in (("release/0.8.0", False), ("release/0.7.0", True)):
            git_refs.git(two, "push", "--quiet", "origin", f"{main_tip}:refs/heads/{ref}")
            setattr(git_refs, "remote_ref_sha", raced(ref))
            if planted:
                setattr(git_refs, "LEASE", "--verbose")
            try:
                raced_answer = branch(stated, one, ref.split("/")[1], [])
            finally:
                setattr(git_refs, "remote_ref_sha", real_read)
                setattr(git_refs, "LEASE", lease)
            moved = _on_remote(origin, ref) != main_tip
            if planted:
                check("and with the lease planted away the same race fast-forwards it",
                      moved, raced_answer)
            else:
                check("⛔ a branch that appears between the read and the push is refused by the "
                      "lease, unmoved", not raced_answer["holds"] and not moved, raced_answer)
        bare = branch(_Stated(None, FACET), one, "0.2.0", [])
        check("⛔ a grouping stating no ref_prefix is refused, naming the key",
              not bare["holds"] and REF_PREFIX_KEY in bare["report"][0], bare)
        git_refs.git(two, "push", "--quiet", "origin", "HEAD:refs/heads/feature/40-x")
        named = branch(stated, one, "0.3.0", ["40"])
        check("and the open claims of the version handed in are named",
              named["holds"] and any("`feature/40-x`" in line for line in named["report"]),
              named)

        print("\nThe development versions on the two branches:")
        git_refs.git(one, "fetch", "--quiet", "origin")
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/41-develop", "origin/main")
        developed = release.develop(_Root(one, FACET), None, branched="0.2.0")
        _commit(one, "develop after branching 0.2.0")
        _land(one, "feature/41-develop", "main")
        on_main = git_refs.git(origin, "show", "main:" + VERSION_FILE).stdout
        on_branch = git_refs.git(origin, "show", "release/0.2.0:" + VERSION_FILE).stdout
        check("⛔ after branching, the default carries 0.3.0-dev and release/0.2.0 0.2.0-dev",
              developed is not None and developed["holds"]
              and '"0.3.0-dev"' in on_main and '"0.2.0-dev"' in on_branch,
              f"{developed} main={on_main!r} branch={on_branch!r}")

        print("\nCutting from the branch:")
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/42-cut", "origin/main")
        refused = release.plan(_Root(one, FACET, stated), "0.2.0")
        check("⛔ the plan for 0.2.0 in a tree at the default is refused, naming release/0.2.0",
              refused is not None and not refused["holds"]
              and any("`release/0.2.0`" in line for line in refused["report"]), refused)
        written = release.apply(_Root(one, FACET, stated), "0.2.0")
        check("⛔ and the apply writes nothing",
              written is not None and written["written"] == []
              and '"0.3.0-dev"' in _read(one, VERSION_FILE), written)
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/43-cut", "origin/release/0.2.0")
        cut = release.apply(_Root(one, FACET, stated), "0.2.0")
        _commit(one, "cut 0.2.0")
        _land(one, "feature/43-cut", "release/0.2.0")
        tagged = tag_commit(stated, one, "0.2.0")
        tip = _on_remote(origin, "release/0.2.0")
        check("⛔ a cut on release/0.2.0 writes the files there, and names the tag's commit",
              cut is not None and cut["written"] == [VERSION_FILE] and tagged["holds"]
              and tip in tagged["report"][0]
              and '"0.2.0"' in git_refs.git(origin, "show", f"{tip}:{VERSION_FILE}").stdout,
              f"{cut} {tagged}")
        git_refs.git(one, "fetch", "--quiet", "origin")
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/43-develop", "origin/release/0.2.0")
        on_its_branch = release.develop(_Root(one, FACET, stated), None)
        _commit(one, "develop after the cut of 0.2.0")
        _land(one, "feature/43-develop", "release/0.2.0")
        check("⛔ the development step after the cut moves release/0.2.0 by a patch, to 0.2.1-dev",
              on_its_branch is not None and on_its_branch["holds"]
              and '"0.2.1-dev"' in git_refs.git(origin, "show",
                                             "release/0.2.0:" + VERSION_FILE).stdout,
              on_its_branch)
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/43-stray", "origin/main")
        _write(one, VERSION_FILE, '{"version": "0.2.0"}\n')
        stray = release.develop(_Root(one, FACET, stated), None)
        check("⛔ and run for 0.2.0 in a tree that is not at release/0.2.0 it writes nothing",
              stray is not None and not stray["holds"]
              and '"0.2.0"' in _read(one, VERSION_FILE), stray)
        git_refs.git(one, "checkout", "--quiet", "--", VERSION_FILE)

        print("\nBringing fixes back:")
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/44-fix", "origin/release/0.2.0")
        _write(one, "fix.txt", "the fix\n")
        fix = _commit(one, "the fix")
        _land(one, "feature/44-fix", "release/0.2.0")
        git_refs.git(one, "fetch", "--quiet", "origin")
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/45-back", "origin/main")
        on_main_branch = bring_back(stated, one, "0.2.0", listing=True)
        brought = bring_back(stated, one, "0.2.0")
        parents = _out(one, "rev-list", "--min-parents=2", "origin/main..HEAD")
        messages = _out(one, "log", "--format=%B", "origin/main..HEAD")
        check("⛔ the bring-back carries the fix as a cherry-pick -x commit, with no merge commit",
              on_main_branch["holds"] and brought["holds"] and parents == ""
              and Path(one, "fix.txt").exists() and "cherry picked from commit" in messages,
              f"{brought} {messages!r}")
        check("⛔ and leaves the default's version alone",
              '"0.3.0-dev"' in _read(one, VERSION_FILE), _read(one, VERSION_FILE))
        _land(one, "feature/45-back", "main")
        cherry = _out(one, "cherry", "origin/main", "origin/release/0.2.0")
        plus = [line for line in cherry.splitlines() if line.startswith("+")]
        writes = {_out(one, "log", "-1", "--format=%H", f"--grep=land feature/43-{name}",
                       "origin/release/0.2.0") for name in ("cut", "develop")}
        check("⛔ after it lands, git cherry lists no commit but the version writes",
              {line[2:] for line in plus} == writes
              and '"0.3.0-dev"' in git_refs.git(origin, "show", "main:" + VERSION_FILE).stdout,
              f"{cherry!r} writes={writes} fix={fix}")
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/46-back", "origin/main")
        nothing = bring_back(stated, one, "0.2.0", listing=True)
        check("and a second bring-back finds nothing to carry",
              nothing["holds"] and "nothing" in nothing["report"][0], nothing)
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/49-fixes", "origin/release/0.2.0")
        for name in ("a", "b"):
            _write(one, f"{name}.txt", f"fix {name}\n")
            _commit(one, f"fix {name}")
        git_refs.git(one, "push", "--quiet", "origin", "feature/49-fixes:refs/heads/release/0.2.0")
        git_refs.git(one, "fetch", "--quiet", "origin")
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/50-back", "origin/main")
        two_brought = bring_back(stated, one, "0.2.0")
        _land(one, "feature/50-back", "main")
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/51-back", "origin/main")
        squashed = bring_back(stated, one, "0.2.0", listing=True)
        check("⛔ two fixes squash-landed with no -x line are read as carried, nothing listed",
              two_brought["holds"] and squashed["holds"] and "nothing" in squashed["report"][0],
              f"{two_brought} {squashed}")
        git_refs.git(one, "checkout", "--quiet", "main")
        git_refs.git(one, "reset", "--quiet", "--hard", "origin/main")
        on_default = bring_back(stated, one, "0.2.0")
        check("⛔ a bring-back on the default itself is refused",
              not on_default["holds"] and "never on `main`" in on_default["report"][0],
              on_default)

        print("\nA conflict, resolved in the change's branch:")
        git_refs.git(two, "fetch", "--quiet", "origin")
        git_refs.git(two, "checkout", "--quiet", "-B", "feature/47-fix", "origin/release/0.2.0")
        _write(two, "code.txt", "line one\nfixed on the release\n")
        _commit(two, "conflicting fix")
        _land(two, "feature/47-fix", "release/0.2.0")
        git_refs.git(two, "checkout", "--quiet", "-B", "feature/48-back", "origin/main")
        stopped = bring_back(stated, two, "0.2.0")
        git_refs.git(one, "fetch", "--quiet", "origin")
        git_refs.git(one, "checkout", "--quiet", "-B", "feature/52-more", "origin/main")
        _write(one, "more.txt", "more\n")
        _commit(one, "the default moves on")
        _land(one, "feature/52-more", "main")
        _write(two, "code.txt", "line one\nmoved on\nfixed on the release\n")
        git_refs.git(two, "add", "code.txt")
        resumed = bring_back(stated, two, "0.2.0", resume=True)
        check("⛔ a conflict stops naming the commit, and --continue carries it with its -x line, "
              "the default having moved meanwhile",
              not stopped["holds"] and "conflicts" in stopped["report"][-1] and resumed["holds"]
              and "cherry picked from commit" in _out(two, "log", "-1", "--format=%B"),
              f"{stopped} {resumed}")

        print("\nThe branch is kept:")
        check("⛔ after the cut and the bring-backs release/0.2.0 is still listed",
              bool(git_refs.git(one, "ls-remote", "--heads", "origin", "release/0.2.0").stdout),
              "gone")

    print()
    if failures:
        print(f"{len(failures)} check(s) failed.")
        return 1
    print("every check passed.")
    return 0


class _Root:
    """`release.py`'s configuration over a tree: the facet, the code root, the grouping."""

    def __init__(self, root: str, facet: config.Block, grouping: _Stated | None = None) -> None:
        self.root = root
        self.facet = facet
        self.grouping = grouping

    def release(self) -> config.Block | None:
        return self.facet

    @property
    def code_root(self) -> str:
        return self.root

    def unavailable(self) -> list[str]:
        return []

    def grouping_ref(self, value: str, name: str | None = None) -> str | None:
        return self.grouping.grouping_ref(value, name) if self.grouping else None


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
    parser.add_argument("--self-test", action="store_true")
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
    self_test: bool


def main(argv: list[str] | None = None) -> int:
    parser = _arguments()
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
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

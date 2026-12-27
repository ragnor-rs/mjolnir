from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _git_refs as git_refs  # noqa: E402
import config  # noqa: E402
from release_branch import REF_PREFIX_KEY, _out, branch, bring_back, tag_commit  # noqa: E402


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


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))

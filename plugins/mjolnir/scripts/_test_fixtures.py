from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _git_refs import ClaimError as ClaimError, git as git  # noqa: E402


class _Named(Protocol):
    """What `_bare_world` reads off its argument: a directory's name."""

    @property
    def name(self) -> str: ...


def _bare_world(stack: _Named) -> tuple[str, str, str]:
    """A bare repository standing in for the host, and two clones standing in for two sessions.

    Two *clones* rather than two sessions in one clone, deliberately: the race the claim exists to
    lose safely is between machines, and two sessions in one clone would be arbitrated by the
    local branch namespace -- the half that was never in doubt.
    """
    root = Path(stack.name)
    origin = root / "origin.git"
    # ⚠️ The integration branch is named explicitly rather than inherited. A bare repository's
    # HEAD follows whatever this machine's default branch name is, and where that differs from
    # the name the seed pushes, HEAD points at a ref nothing created -- so every clone checks
    # out nothing, has no local integration branch, and the suite dies resolving it instead of
    # testing anything. Measured: green on a machine configured one way, a crash on a runner
    # configured the other.
    subprocess.run(
        ["git", "init", "--quiet", "--bare", "--initial-branch=main", str(origin)], check=True
    )

    seed = root / "seed"
    # ⚠️ This clone is of a repository with no commits yet, which git warns about on stderr --
    # and `--quiet` does not cover a warning. The fixture is built this way on purpose, so the
    # warning carries no information, and this world is built once per section of the suite: the
    # copies pile up above the report and only make a reader hunt for a failure that is not
    # there. Captured rather than discarded: a clone that genuinely fails must still say why.
    seeded = subprocess.run(
        ["git", "clone", "--quiet", str(origin), str(seed)], capture_output=True, text=True
    )
    if seeded.returncode != 0:
        raise ClaimError(f"the fixture's seed clone failed: {seeded.stderr.strip()}")
    for key, value in (("user.email", "seed"), ("user.name", "Seed")):
        git(seed, "config", key, value)
    (seed / "README.md").write_text("seed\n")
    git(seed, "add", "README.md")
    git(seed, "commit", "--quiet", "-m", "seed")
    git(seed, "branch", "-M", "main")
    git(seed, "push", "--quiet", "origin", "main")

    one = root / "session-one"
    two = root / "session-two"
    for path in (one, two):
        subprocess.run(["git", "clone", "--quiet", str(origin), str(path)], check=True)
    return str(origin), str(one), str(two)


def plant_repository(scratch: Path) -> tuple[Path, Path]:
    """A repository with one commit and a linked tree on `feature/7-x`: (main checkout, tree)."""
    main = scratch / "repo"
    main.mkdir()
    for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t"),
                 ("config", "user.name", "t"), ("commit", "-q", "--allow-empty", "-m", "c")):
        command: list[str] = ["git", "-C", str(main), *args]
        subprocess.run(command, capture_output=True, check=False)
    tree = scratch / "trees" / "7-x"
    subprocess.run(["git", "-C", str(main), "worktree", "add", "-q", str(tree), "-b",
                    "feature/7-x"], capture_output=True, check=False)
    return main, tree

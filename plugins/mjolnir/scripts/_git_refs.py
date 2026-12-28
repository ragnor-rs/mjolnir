from __future__ import annotations

import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _branch_names import ref_is_for_item  # noqa: E402

# ⛔ The claim is a test-and-set in **two** arms, because the two orders fail differently and
# neither arm catches both. Measured, and the first draft of this file shipped only the second:
#
#   1. The ref already existed when this session connected. Git then sends nothing at all --
#      a push of the same sha to an existing ref is `Everything up-to-date`, exit 0, and the
#      lease is never consulted because no update is attempted. Two sessions claiming one item
#      push the *same* integration tip, so this is the common case rather than the exotic one.
#      What separates it from a successful claim is only whether the ref was **created**, which
#      `--porcelain` reports per ref and the human output does not.
#   2. The ref appeared between this session's ref advertisement and its write. Git sends the
#      create, and the lease below is what the receiving end refuses it with.
#
# ⚠️ A probe that pushes a *different* sha to an existing ref exercises arm 2 only and passes,
# which reads as proof of a mechanism that is not holding arm 1 at all.
CREATED = "*"

# An empty expected value means "the named ref must not already exist" -- `git push --help`, and
# the code host honours it. ⚠️ The empty string after the colon is the whole mechanism;
# `--force-with-lease=<ref>` without it is a different and much weaker option.
LEASE = "--force-with-lease={ref}:"
REFS_PREFIX = "refs/heads/"

# The variable in a local branch's configuration section that names the branch its claim was cut
# from, where that is not the remote's default (§ 10 -> *The claim on a work item*).
BASE_KEY = "mjolnir-base"

UNDERIVED = "DERIVE_BASE: Optional[Callable[[str], str]] = None"


class ClaimError(RuntimeError):
    """A refusal, or a failure to read the store the claim lives in."""


def git(
    root: str | Path, *args: str, check: bool = True, timeout: float | None = None
) -> subprocess.CompletedProcess[str]:
    """⚠️ `timeout` is **None** for every role calling this, and that is the wanted default.

    A role is a turn somebody is waiting through, so a git call that hangs is a call they can see
    hanging and interrupt. A **hook** is not: it runs inside a budget the harness kills the whole
    of, so a reader that reaches the network from one states its own bound and passes it here
    rather than having one applied to every caller.
    """
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if check and proc.returncode != 0:
        raise ClaimError(
            f"git {' '.join(args)} failed in {root}: {proc.stderr.strip() or proc.stdout.strip()}"
        )
    return proc


def remote_url(root: str | Path, remote: str) -> str | None:
    """The remote's URL, or None where the project has none.

    § 10's derived absent case: a code root with no remote cannot publish a ref, so the claim is
    local-only there. That is read here rather than configured.
    """
    proc = git(root, "remote", "get-url", remote, check=False)
    return proc.stdout.strip() or None if proc.returncode == 0 else None


def integration_branch(
    root: str | Path, remote: str, stated: str | None = None, timeout: float | None = None
) -> str:
    """The branch a claim is cut from, derived rather than named.

    ⛔ **This surface carries no key for it, and this module does not invent one.** § 10 speaks of
    "the integration branch" throughout and no facet states which it is -- so a command taking it
    as a required argument would push a value with no home on the surface into every role that
    calls it, which is the defect the sweep exists for one layer down. It is derived from what git
    already records, with an explicit value accepted as an override.

    ⚠️ Where it cannot be derived the role is told so by name. A guess here is a claim cut from
    the wrong base, which reads as a successful start.
    """
    if stated:
        return stated

    # What the remote advertised as its default when this clone was made.
    proc = git(root, "symbolic-ref", "--short", f"refs/remotes/{remote}/HEAD", check=False)
    if proc.returncode == 0 and proc.stdout.strip():
        name = proc.stdout.strip()
        return name[len(remote) + 1 :] if name.startswith(remote + "/") else name

    # The clone may predate the remote having a default, so ask the remote itself.
    proc = git(root, "ls-remote", "--symref", remote, "HEAD", check=False, timeout=timeout)
    if proc.returncode == 0:
        for line in proc.stdout.splitlines():
            if line.startswith("ref:"):
                ref = line[len("ref:") :].split()[0].strip()
                if ref.startswith(REFS_PREFIX):
                    return ref[len(REFS_PREFIX) :]

    # No remote at all: the claim is local-only and this checkout's own branch is the base.
    if not remote_url(root, remote):
        proc = git(root, "rev-parse", "--abbrev-ref", "HEAD", check=False)
        if proc.returncode == 0 and proc.stdout.strip() not in ("", "HEAD"):
            return proc.stdout.strip()

    raise ClaimError(
        "the integration branch could not be derived from the remote's default or this "
        "checkout's own branch; state it explicitly rather than having one guessed."
    )


def grouping_ref(skills_root: str | Path, value: str, grouping: str | None = None) -> str | None:
    """The branch an item's grouping value names, through the reader's one composition.

    ⛔ Read through `config.Config.grouping_ref` rather than composed here: § 5's
    `grouping_ref_exists` confirms the same ref exists, and a claim cut from a second composition
    is one cut from a branch the gate never looked at. `None` is a grouping stating no
    `ref_prefix`, or a project with no configuration at all — § 10's default arm either way.
    """
    try:
        import config  # noqa: PLC0415 -- every other subcommand runs without a configuration
    except Exception as error:  # noqa: BLE001 -- any failure is the answer here
        raise ClaimError(
            f"refused: the configuration reader could not be loaded ({error}), so whether the "
            f"grouping value {value!r} names a branch is unknown."
        ) from None
    loaded, stop = config.read_or_why(str(skills_root))
    if stop:
        raise ClaimError(
            "refused: this project's configuration did not resolve, so whether the grouping "
            f"value {value!r} names a branch is unknown. {config.REFUSAL_PREFACE} {stop}"
        )
    if loaded is None:
        return None
    try:
        return loaded.grouping_ref(value, grouping)
    except config.ConfigError as error:
        raise ClaimError(f"refused: {error}") from None


def claim_base(
    root: str | Path,
    remote: str,
    stated: str | None = None,
    *,
    grouping_value: str | None = None,
    grouping: str | None = None,
    skills_root: str | Path = ".",
    timeout: float | None = None,
) -> tuple[str, str]:
    """`(the branch a claim is cut from, the revision that names its tip here)`.

    § 10's rule in one place: an explicit value overrides; a grouping value whose grouping states
    a `ref_prefix` names the branch the item's work lands on; otherwise the remote's default, as
    `integration_branch` derives it. The finishing role's pull-request base is the first half, so
    a change is opened against the branch it was cut from.

    ⛔ **The grouping's branch is read at the remote's tip, never at a local branch of that name**,
    which may be weeks behind or absent: the ref is fetched and the remote-tracking ref is the
    revision. A fetch that fails is a refusal naming the ref and not a fall back to the default —
    that fall back is the claim cut from the wrong base, which reads as a successful start.
    """
    branch, tip, _ = _claim_base(
        root, remote, stated, grouping_value=grouping_value, grouping=grouping,
        skills_root=skills_root, timeout=timeout,
    )
    return branch, tip


def _claim_base(
    root: str | Path,
    remote: str,
    stated: str | None = None,
    *,
    grouping_value: str | None = None,
    grouping: str | None = None,
    skills_root: str | Path = ".",
    timeout: float | None = None,
) -> tuple[str, str, bool]:
    """`claim_base`, and whether the base is the one the grouping value composed."""
    if stated:
        return stated, stated, False
    composed = grouping_ref(skills_root, grouping_value, grouping) if grouping_value else None
    if not composed:
        name = integration_branch(root, remote, timeout=timeout)
        return name, name, False
    # ⛔ § 4.8's `ref_absent: default`: only a remote that answered and holds no branch at the
    # composed ref sends the claim to the default. One that could not be read still refuses.
    if absent_takes_default(skills_root, grouping):
        held, unread = _ref_on_remote(root, remote, composed, timeout)
        if unread:
            raise ClaimError(
                f"refused: the grouping value {grouping_value!r} names `{composed}`, and whether "
                f"`{remote}` holds it could not be read ({unread}). No claim is cut from the "
                "remote's default in its place (§ 10)."
            )
        if not held:
            name = integration_branch(root, remote, timeout=timeout)
            return name, name, False
    tracking, unread = _remote_tip(root, remote, composed, timeout)
    if unread:
        raise ClaimError(
            f"refused: the grouping value {grouping_value!r} names `{composed}`, which could not "
            f"be read from `{remote}` ({unread}). No claim is cut from the remote's default in "
            "its place (§ 10)."
        )
    return composed, tracking, True


def absent_takes_default(skills_root: str | Path, grouping: str | None = None) -> bool:
    """Whether § 4.8's `ref_absent` sends a value with no branch to the default, read off the
    reader's own value so no second spelling of it lives here."""
    import config  # noqa: PLC0415 -- `grouping_ref` has already loaded it without a stop

    loaded, stop = config.read_or_why(str(skills_root))
    if stop or loaded is None:
        return False
    try:
        return loaded.grouping_ref_absent(grouping) == config.REF_ABSENT_DEFAULT
    except config.ConfigError as error:
        raise ClaimError(f"refused: {error}") from None


def absent_note(
    root: str | Path,
    remote: str,
    *,
    grouping_value: str | None,
    grouping: str | None,
    skills_root: str | Path,
    base: str,
) -> str | None:
    """The line saying a composed branch was absent and the default was taken, or None.

    ⛔ § 10: every claim that takes the default in place of a composed branch says so, naming the
    ref it looked for, so a misspelt prefix shows on the first claim rather than never. With no
    remote, what was read is this repository's own branches, and the line says that.
    """
    composed = grouping_ref(skills_root, grouping_value, grouping) if grouping_value else None
    if not composed or composed == base:
        return None
    if not remote_url(root, remote):
        return (
            f"`{composed}` is absent in this repository, which has no remote, so the base is this "
            f"checkout's branch `{base}` (`ref_absent: default`, § 10)."
        )
    return (
        f"`{composed}` is absent on `{remote}`, so the base is the remote's default `{base}` "
        "(`ref_absent: default`, § 10)."
    )


def _ref_on_remote(
    root: str | Path, remote: str, name: str, timeout: float | None = None
) -> tuple[bool, str | None]:
    """`(whether the remote holds the branch, why that could not be read)`.

    The one reader of the remote's heads, `remote_ref_sha`, answers it: a ref it lists is held, an
    answer listing none is absent, and a refusal to answer is unread. With no remote, the local
    branch is the only one there is.
    """
    if not remote_url(root, remote):
        return _local_branch(root, name), None
    try:
        return remote_ref_sha(root, remote, name, timeout=timeout) is not None, None
    except ClaimError as error:
        return False, str(error)


def _remote_tip(
    root: str | Path, remote: str, name: str, timeout: float | None = None
) -> tuple[str, str | None]:
    """`(the revision naming `name`'s tip on the remote, why it could not be read)`.

    Fetched onto its remote-tracking ref, never read off a local branch of that name. With no
    remote the branch on this machine is the only one there is, so it is the revision.
    """
    if not remote_url(root, remote):
        return name, None
    tracking = f"refs/remotes/{remote}/{name}"
    fetched = git(
        root, "fetch", "--quiet", remote, f"+{REFS_PREFIX}{name}:{tracking}",
        check=False, timeout=timeout,
    )
    if fetched.returncode != 0:
        return tracking, fetched.stderr.strip() or "no output"
    return tracking, None


def record_base(root: str | Path, branch: str, base: str) -> None:
    """Write beside the local branch the branch its claim was cut from (§ 10).

    ⛔ Written only where the base is not the remote's default, so a project whose groupings state
    no `ref_prefix` records nothing and reads exactly as it did. It lives in the branch's own
    configuration section, so deleting the branch deletes it too and no record outlives its claim.
    """
    git(root, "config", f"branch.{branch}.{BASE_KEY}", base)


def recorded_base(root: str | Path, branch: str, timeout: float | None = None) -> str | None:
    """The branch a claim was recorded as cut from, or None where nothing was recorded."""
    if not branch or branch == "HEAD":
        return None
    proc = git(root, "config", "--get", f"branch.{branch}.{BASE_KEY}", check=False,
               timeout=timeout)
    return proc.stdout.strip() or None


def base_branch(
    root: str | Path, remote: str, branch: str, timeout: float | None = None
) -> tuple[str, bool]:
    """`(the name of the branch a tree's work is measured against, whether a claim recorded it)`.

    ⛔ **The one derivation of a tree's base, whichever reading asks** (§ 10): the landed reading,
    the behind report and the load report each take it here, so a tree cut from a grouping's
    branch is measured against that branch everywhere or nowhere. Where nothing is recorded it is
    the remote's default, exactly as before the record existed. A recorded name is returned as
    recorded and never checked here: whether the remote answers for it is each reading's own
    question, and one it cannot answer is that reading's *unestablished*, never the default.
    """
    recorded = recorded_base(root, branch, timeout=timeout)
    if recorded:
        return recorded, True
    return integration_branch(root, remote, timeout=timeout), False


def tree_base(root: str | Path, remote: str, timeout: float | None = None) -> str:
    named = git(root, "rev-parse", "--abbrev-ref", "HEAD", check=False, timeout=timeout)
    branch = named.stdout.strip() if named.returncode == 0 else ""
    return base_branch(root, remote, branch, timeout=timeout)[0]


def standalone_base() -> str:
    needed = (ClaimError, git, remote_url, integration_branch, recorded_base, base_branch,
              tree_base)
    body = "\n\n".join([
        "from pathlib import Path",
        f"REFS_PREFIX = {REFS_PREFIX!r}\nBASE_KEY = {BASE_KEY!r}",
        *(inspect.getsource(part).rstrip() for part in needed),
        'return tree_base(root, "origin")',
    ])
    return (f"def _derived_base(root: str) -> str:\n{textwrap.indent(body, '    ')}\n\n\n"
            + UNDERIVED.replace("= None", "= _derived_base"))


def with_standalone_base(vendored: str) -> str:
    if vendored.count(UNDERIVED) != 1:
        raise ValueError(
            f"the vendored half states {vendored.count(UNDERIVED)} {UNDERIVED!r} lines where a "
            "render needs exactly one to substitute")
    return vendored.replace(UNDERIVED, standalone_base(), 1)


def change_in(
    root: str | Path, remote: str, timeout: float | None = None, *, onto: str | None = None,
    onto_base: str | None = None,
) -> tuple[str, str, list[str], str | None]:
    try:
        named = git(root, "rev-parse", "--abbrev-ref", "HEAD", check=False, timeout=timeout)
        branch = onto or (named.stdout.strip() if named.returncode == 0 else "")
        if not branch or branch == "HEAD":
            return "", "", [], "the branch this tree is on could not be read"
        base = onto_base or base_branch(root, remote, branch, timeout=timeout)[0]
        listed: set[str] = set()
        reads: tuple[tuple[str, ...], ...] = (
            ("diff", "--name-only", "--no-renames", "-z", f"{remote}/{base}...HEAD"),
            ("diff", "--name-only", "--no-renames", "-z", "HEAD"),
            ("ls-files", "--others", "--exclude-standard", "--full-name", "-z", ":/"),
        )
        for args in reads:
            read = git(root, *args, check=False, timeout=timeout)
            if read.returncode != 0:
                return "", "", [], (
                    f"`git {args[0]} {args[1]}` against `{remote}/{base}` did not answer, so "
                    "the paths the change touches could not be read")
            listed.update(path for path in read.stdout.split("\0") if path)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return "", "", [], f"{type(error).__name__} while reading the change in this tree"
    return branch, base, sorted(listed), None


def change_base(
    root: str | Path,
    remote: str,
    *,
    branch: str | None = None,
    grouping_value: str | None = None,
    grouping: str | None = None,
    skills_root: str | Path = ".",
) -> tuple[str, str | None]:
    """`(the branch a change is opened against, the note naming an earlier value unbranched)`.

    ⛔ **The one derivation of a change's base** (§ 10), which `integration-branch` prints and the
    finishing role's `open_change.py` opens the change against, so the two cannot disagree. With a
    `branch` named, a base the claim recorded that the derivation no longer answers is refused
    rather than either one picked: which of the two the change is opened against is the person's
    call.
    """
    derived = claim_base(
        root, remote, grouping_value=grouping_value, grouping=grouping, skills_root=skills_root,
    )[0]
    note = absent_note(
        root, remote, grouping_value=grouping_value, grouping=grouping,
        skills_root=skills_root, base=derived,
    )
    if branch:
        # ⛔ § 10: the change is opened against the branch the claim was cut from. A branch
        # created since moves the derivation, and the base is the person's call.
        cut_from, recorded = base_branch(root, remote, branch)
        if cut_from != derived:
            # ⛔ The record lives in the checkout that took the claim, so with none here the
            # cause is not knowable: a branch created since, or another checkout.
            why = (
                f"`{branch}` records `{cut_from}` as the branch it was cut from"
                if recorded else
                f"`{branch}` records no base in this checkout, so it reads as cut from the "
                f"default `{cut_from}`: either `{derived}` was created since the claim, or the "
                "claim was taken in another checkout"
            )
            raise ClaimError(
                f"refused: {why}, and the derivation now answers `{derived}`. Which one the "
                "change is opened against is the person's call; nothing is opened on either "
                "(§ 10)."
            )
    return derived, note or None


def _push_created_ref(porcelain: str, branch: str) -> bool:
    """Whether the push *created* the ref, read off `--porcelain`'s per-ref flag.

    The human output says `[new branch]` for a creation and `Everything up-to-date` for arm 1 of
    the comment above, but it says them in prose that varies; `--porcelain` puts the flag in the
    first tab-separated field, which is a grammar rather than a sentence.
    """
    target = REFS_PREFIX + branch
    for line in porcelain.splitlines():
        fields = line.split("\t")
        if len(fields) < 2:
            continue
        if fields[1].endswith(":" + target) or fields[1] == target:
            return fields[0].strip() == CREATED
    return False


def remote_ref_sha(
    root: str | Path, remote: str, branch: str, timeout: float | None = None
) -> str | None:
    """The sha the published claim points at, or None where the ref does not exist."""
    proc = git(root, "ls-remote", "--heads", remote, branch, check=False, timeout=timeout)
    if proc.returncode != 0:
        raise ClaimError(f"could not read `{remote}`: {proc.stderr.strip()}")
    for line in proc.stdout.splitlines():
        sha, _, ref = line.partition("\t")
        if ref.strip() == REFS_PREFIX + branch:
            return sha.strip()
    return None


def all_refs(root: str | Path, remote: str) -> list[tuple[str, str]]:
    """Every branch in the namespace the claim lives in, as `(branch, sha)`.

    The host's namespace where there is one, and this machine's where there is not -- the same
    split `status` makes, for the same reason: with no remote the local branch is the whole of
    the claim.
    """
    if remote_url(root, remote):
        proc = git(root, "ls-remote", "--heads", remote, check=False)
        if proc.returncode != 0:
            raise ClaimError(f"could not read `{remote}`: {proc.stderr.strip()}")
        found = []
        for line in proc.stdout.splitlines():
            sha, _, ref = line.partition("\t")
            ref = ref.strip()
            if ref.startswith(REFS_PREFIX):
                found.append((ref[len(REFS_PREFIX) :], sha.strip()))
        return found
    proc = git(root, "for-each-ref", "--format=%(objectname) %(refname:short)", REFS_PREFIX)
    found = []
    for line in proc.stdout.splitlines():
        sha, _, name = line.partition(" ")
        if name.strip():
            found.append((name.strip(), sha.strip()))
    return found


def refs_for_item(root: str | Path, remote: str, item: str) -> list[tuple[str, str]]:
    """Every published ref whose name claims this item, newest-sorted by nothing.

    ⛔ **A list of candidates, never a verdict.** What the caller does with it is apply the
    landed/live/orphaned reading to each, because the item's number appearing in a ref name is
    exactly as true after the work lands as before it -- and a filter that stopped here would
    read a landed item as taken for as long as the ref survives the merge.
    """
    return sorted((b, sha) for b, sha in all_refs(root, remote) if ref_is_for_item(b, item))


def _entries(value: object) -> list[object]:
    """`value` where it is a JSON array, else none."""
    if isinstance(value, list):
        items: list[object] = value
        return items
    return []


def _fields(value: object) -> dict[str, object]:
    """`value` where it is a JSON object, else an empty one."""
    if isinstance(value, dict):
        pairs: dict[str, object] = value
        return pairs
    return {}


def _string(value: object) -> str | None:
    """`value` where it is a JSON string, else None."""
    return value if isinstance(value, str) else None


def host_slug(url: str) -> str | None:
    """`OWNER/NAME` where the remote is the code host, else None.

    Both URL forms, because a project's remote may be either and the claim is read from whichever
    one the person cloned with.
    """
    match = re.search(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/?$", url.strip())
    return match.group(1) if match else None


def tree_root(tree_dir: str | Path | None, main_tree: str | None) -> str | None:
    """`tree_dir` as a place, anchored on the **main checkout** and not on the caller's tree.

    ⛔ **The anchor is the rule and getting it wrong is silent.** § 10's `tree_dir`
    is where trees are cut relative to the checkout, and the role that cuts them
    runs in that checkout. The carriers that read them do not: the sweep runs on
    the event that opens a session, and that session is routinely standing *in*
    one of the trees, where a relative value resolves to the tree itself.
    ⚠️ **Measured by running the shipped sweep on this repository**: joined to the
    tree rather than to the checkout, `../mjolnir-wt` resolved to a directory one
    level too deep that does not exist, so every real tree read as *outside* and
    the sweep became the no-op it exists to end.

    ⚠️ **An absolute value is taken as written**, which § 10 names as the shape a
    project may not copy: one directory for every project that states it.
    """
    if tree_dir is None:
        return None
    stated = str(tree_dir)
    if os.path.isabs(stated) or main_tree is None:
        return stated
    return os.path.normpath(os.path.join(main_tree, stated))


def a_work_tree(path: str, main_tree: str, tree_dir: str | Path | None = None) -> bool:
    """Is this registered worktree one a role could be working an item in?

    ⛔ **A tree the harness cut for a helper is not a work tree**, and § 10's
    session reading does not separate them: that reading tells a helper *process*
    holding a directory from a session working in it, and this is a helper
    *tree*, registered in the repository by whatever spawned it.

    ⚠️ **The configured directory is the test, because naming is not available.**
    § 10 refuses a list of process names for the process case -- a helper belongs
    to whichever harness ships it, so naming one puts a project's value in shared
    code -- and a directory name is the same value under a different spelling.
    What is structural instead: the main checkout is a work tree under
    `in_place`, where the branch is held in the checkout itself; under `worktree`
    it is a tree **one level under `tree_dir` and no deeper**, that being where
    the leaf § 10 derives sits.

    ⛔ **The depth is half the test rather than tidiness.** A harness cuts its
    helpers' trees directly under the managed root that `tree_dir` sits one level
    below -- measured as the three per-agent trees of one review, cut there and
    left behind by it -- so *one level under* separates the two populations where
    *at or below* does not. ⚠️ A worktree registered at any other depth under the
    directory is held out by the same comparison, which is what the rule does
    rather than a placement anything here has measured a harness choosing.

    ⚠️ **Where no directory is handed over the nesting reading is the fallback**,
    and § 10 states it as such: weaker in both directions -- blind to a project
    whose trees are nested, and admitting a worktree somebody cut by hand beside
    the checkout -- and kept so a caller with nothing to resolve gets the older
    answer rather than an empty one. ⛔ No role on this route is such a caller.
    """
    here, main = os.path.realpath(path), os.path.realpath(main_tree)
    if here == main:
        return True
    configured = tree_root(tree_dir, main)
    if configured is not None:
        # ⚠️ Realpaths on both sides, which is the one thing this comparison cannot
        # skip: a tree directory reached through a symlinked parent -- the ordinary
        # shape of a temporary directory on one of the two platforms measured --
        # compares unequal as text and equal as a place.
        return os.path.dirname(here) == os.path.realpath(configured)
    return not here.startswith(main + os.sep)


def merged_with_commit(
    root: str | Path, branch: str, seconds: float, remote: str = "origin", revision: str = "HEAD"
) -> tuple[bool | None, str]:
    """Whether the host records a merged pull request of `branch` carrying `revision`'s commit.

    ⛔ The commit and not the name: a branch name reused after an earlier merge is a new claim,
    and a merge recorded for the old one says nothing about it. The commit may be the merged head
    or any commit of the merged request, so a tree behind a head updated on the host still reads
    as landed. ⚠️ Bounded by `seconds`; a read cut short, refused or unparsable is unread. No code
    host to ask — no remote, one this module does not read, or no client — is no reading and no
    failure either, and answers with an empty reason.
    """
    try:
        url = remote_url(root, remote)
        slug = host_slug(url) if url else None
        if not slug or not shutil.which("gh"):
            return None, ""
        head = git(root, "rev-parse", revision, check=False, timeout=seconds).stdout.strip()
        done = subprocess.run(
            ["gh", "pr", "list", "--repo", slug, "--head", branch, "--state", "merged",
             "--json", "number,headRefOid,commits"],
            capture_output=True, text=True, timeout=seconds, check=False)
    except Exception as error:  # noqa: BLE001 -- a host read that fails is unread, never landed
        return None, f"the host's record of {branch} could not be read ({type(error).__name__})"
    if done.returncode != 0 or not head:
        return None, f"the host's record of {branch} could not be read"
    try:
        requests: object = json.loads(done.stdout or "[]")
    except json.JSONDecodeError:
        return None, f"the host's record of {branch} did not parse"
    for request in (_fields(r) for r in _entries(requests)):
        carried = {_string(request.get("headRefOid"))}
        carried |= {_string(_fields(c).get("oid")) for c in _entries(request.get("commits"))}
        if head in carried:
            return True, ""
    return False, ""


def _local_branch(root: str | Path, branch: str) -> bool:
    """Whether this machine already has the branch, ref name and all."""
    return git(
        root, "rev-parse", "--verify", "--quiet", REFS_PREFIX + branch, check=False
    ).returncode == 0


def main_checkout(root: str | Path) -> str:
    """The repository's main checkout, whichever of its trees `root` is.

    git lists it first, which is the documented order of `worktree list`.
    """
    for line in git(root, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            return line[len("worktree "):]
    raise ClaimError(f"the main checkout of {root} could not be read")

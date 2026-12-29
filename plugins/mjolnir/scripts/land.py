#!/usr/bin/env python3
"""The finishing role's merge: the one command a change lands through.

The rule is `plugins/mjolnir/config/schema.md § 7 -> A merge made outside the finishing role's
command, held at the call`, cited and not restated. This module makes the merge call inside its own
process, as `port.py --invoke create_item` makes the filing role's create, so the guard sees this
command and never the client call it makes. The guard holds this command to the merge ask's record,
the person-answered done checks, the direction rule and the administrator override, and refuses the
same merge typed by hand.

Usage:
    land.py --change OWNER/REPO#NUMBER --method merge|squash|rebase \
        [--subject TEXT] [--body TEXT] [--admin] [--delete-branch] (--item ITEM | --no-item)
    land.py --local REF --root DIR [--ff-only | --squash --subject TEXT] (--item ITEM | --no-item)
    land.py --self-test

`--change` lands an open change through the host's own merge. `--local` merges `REF` into the
branch checked out at `--root`, for a project that lands by a local merge into a held branch.
`--item` names the work item the change carries, and `--no-item` states that it carries none, as an
epic branch landing on its base does; one of the two is required, so leaving the item out is a
statement rather than an omission.

The merge is read back from state and never from the call's exit status, and it is never retried:
a call that dies after the host merged exits non-zero for a merge that is in. The output is one JSON
document naming what landed and the finishing role's steps that follow it.

Exit status: 0 the merge is read back as landed; 4 it is read back as not landed, the call's own
output named; 2 whether it landed could not be read back; 1 the command line or the merge
was refused, and nothing was merged.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NoReturn, Optional, TypedDict

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config  # noqa: E402 -- the one typing of a parsed document
import holder  # noqa: E402

LANDED = 0
REFUSED = 1
UNREAD = 2
NOT_LANDED = 4

CITATION = "schema § 7 → A merge made outside the finishing role's command, held at the call"
# The file name the guard recognises this command by, at any command position of a call.
NAME = "land.py"
METHODS = ("merge", "squash", "rebase")
CHANGE = re.compile(r"^(?P<slug>[^/\s#]+/[^/\s#]+)#(?P<number>\d+)$")
# An interpreter this command may be run under, and the runners whose `run` it may stand behind.
INTERPRETER = re.compile(r"^python(?:\d+(?:\.\d+)*)?$")
RUNNERS = {"uv"}
# A word the shell would expand before this command reads it, which the guard cannot read.
EXPANSION = re.compile(r"[$`]|^~")
# The flags whose value is text the change carries, never a landing's own word.
TEXT_FLAGS = {"--subject", "--body"}
# ⚠️ Generous, since a host's merge can wait on its own checks; a call cut short here is read back.
MERGE_TIMEOUT = 300
READ_TIMEOUT = 60

# A runner: the argument list, the timeout, and back the exit status and the combined output.
Runner = Callable[[Sequence[str], int], tuple[int, str]]


class Landing(TypedDict):
    """What one call of this command lands, read off its words."""

    slug: Optional[str]
    number: Optional[str]
    method: Optional[str]
    admin: bool
    local: Optional[str]
    root: Optional[str]
    ff_only: bool
    squash: bool
    item: Optional[str]
    named: Optional[str]


class _Arguments(argparse.Namespace):
    self_test: bool = False
    change: Optional[str] = None
    method: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None
    admin: bool = False
    delete_branch: bool = False
    local: Optional[str] = None
    root: Optional[str] = None
    ff_only: bool = False
    squash: bool = False
    item: Optional[str] = None
    no_item: bool = False


class Refused(Exception):
    """The command line does not state a landing this command makes."""


class _Parser(argparse.ArgumentParser):
    """A parser that raises rather than exits, so the guard and `main` read one grammar."""

    def error(self, message: str) -> NoReturn:
        raise Refused(message)


def parser() -> _Parser:
    """The one grammar of this command, read by `main` and by the guard alike."""
    made = _Parser(prog=NAME, add_help=False, allow_abbrev=False,
                   description=(__doc__ or "").splitlines()[0])
    made.add_argument("--self-test", action="store_true")
    made.add_argument("--change", default=None, help="OWNER/REPO#NUMBER, the change to land")
    made.add_argument("--method", default=None, choices=METHODS,
                      help="how the host lands it, as the configuration states")
    made.add_argument("--subject", default=None, help="the squash commit's subject")
    made.add_argument("--body", default=None, help="the squash commit's body")
    made.add_argument("--admin", action="store_true",
                      help="the administrator override, held to `admin_override`")
    made.add_argument("--delete-branch", action="store_true",
                      help="delete the head branch, under `delete_branch: procedure`")
    made.add_argument("--local", default=None, help="the ref merged into the held branch")
    made.add_argument("--root", default=None, help="the checkout the held branch is checked out in")
    made.add_argument("--ff-only", action="store_true")
    made.add_argument("--squash", action="store_true")
    made.add_argument("--item", default=None, help="the work item this change carries")
    made.add_argument("--no-item", action="store_true", help="the change carries no work item")
    return made


def read(argv: Sequence[str]) -> tuple[_Arguments, Landing]:
    """The arguments and the landing they state, or `Refused` naming what is wrong."""
    args = parser().parse_args(list(argv), namespace=_Arguments())
    if args.self_test:
        return args, _empty()
    if (args.item is None) == (not args.no_item):
        raise Refused("state the item the change carries with --item, or --no-item where it "
                      "carries none; exactly one of the two")
    if args.item is not None and not args.item.strip():
        raise Refused("--item names no item")
    if (args.change is None) == (args.local is None):
        raise Refused("name exactly one of --change (the host's merge) and --local (a local "
                      "merge into a held branch)")
    landing = _empty()
    landing["item"] = args.item
    if args.change is not None:
        found = CHANGE.match(args.change)
        if not found:
            raise Refused(f"--change {args.change!r} is not OWNER/REPO#NUMBER")
        if args.method is None:
            raise Refused("--method is required with --change, read from the configuration")
        if args.local is None and (args.root or args.ff_only or args.squash):
            raise Refused("--root, --ff-only and --squash belong to --local")
        landing["slug"] = found.group("slug")
        landing["number"] = found.group("number")
        landing["method"] = args.method
        landing["admin"] = args.admin
        return args, landing
    if not args.local or args.local.startswith("-") or args.local == "-":
        raise Refused("--local names no ref")
    if not args.root:
        raise Refused("--root is required with --local: the checkout the held branch is in")
    if args.method or args.admin or args.delete_branch or args.body:
        raise Refused("--method, --admin, --delete-branch and --body belong to --change")
    if args.ff_only and args.squash:
        raise Refused("--ff-only and --squash are two forms; state one")
    if args.squash and not args.subject:
        raise Refused("--squash with --local makes a commit, and --subject is its message")
    landing["local"] = args.local
    landing["root"] = args.root
    landing["ff_only"] = args.ff_only
    landing["squash"] = args.squash
    return args, landing


def _empty() -> Landing:
    return {"slug": None, "number": None, "method": None, "admin": False, "local": None,
            "root": None, "ff_only": False, "squash": False, "item": None, "named": None}


def landing_of(called: str, arguments: Sequence[str]) -> Optional[Landing]:
    """The landing one command position makes through this command, else None.

    ⛔ Recognised by its file name: run directly, under a Python interpreter wherever the file
    stands among its arguments, or through `uv run`. ⛔ **A call naming this command that cannot
    be read exactly fails closed**: one carrying a shell expansion, or one this grammar refuses,
    comes back unresolved with `named` set, which the guard refuses as a change it cannot resolve.
    The shell may hand this command words the guard never saw, so a call read as nothing would be
    a merge held to nothing.
    """
    words = list(arguments)
    if os.path.basename(called) in RUNNERS and words[:1] == ["run"]:
        called, words = (words[1], words[2:]) if len(words) > 1 else ("", [])
    if INTERPRETER.match(os.path.basename(called)):
        at = next((index for index, word in enumerate(words)
                   if os.path.basename(word) == NAME), None)
        if at is None:
            return None
        called, words = words[at], words[at + 1:]
    if os.path.basename(called) != NAME:
        return None
    words = _uncommented(words)
    unresolved = _empty()
    unresolved["named"] = " ".join([NAME, *words])
    if any(EXPANSION.search(word) for word in words):
        return unresolved
    try:
        args, landing = read(words)
    except Refused:
        return unresolved
    return None if args.self_test else landing


def _uncommented(words: list[str]) -> list[str]:
    """The words before a shell comment, a text flag's value excepted.

    ⚠️ The words reach here with their quotes gone, so a word opening with `#` is read as a
    comment unless it is the value `--subject` or `--body` takes, the one place it is text.
    """
    for index, word in enumerate(words):
        if word.startswith("#") and not (index and words[index - 1] in TEXT_FLAGS):
            return words[:index]
    return words


# --- the merge, and reading it back ----------------------------------------


def _run(argv: Sequence[str], timeout: int) -> tuple[int, str]:
    try:
        proc = subprocess.run(list(argv), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"stopped at its {timeout} s bound"
    except OSError as error:
        return 127, f"{type(error).__name__}: {error}"
    # ⛔ On a clean exit the answer is stdout alone: the host's client prints hints on stderr,
    # a banner read with the answer leaves a JSON read-back unparsed and a landing unread.
    if proc.returncode == 0:
        return 0, proc.stdout.strip()
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def host_merge(args: _Arguments, landing: Landing, run: Runner) -> dict[str, object]:
    """Land the change through the host's merge, then read it back from the change's state."""
    slug, number = str(landing["slug"]), str(landing["number"])
    call = ["gh", "pr", "merge", number, "--repo", slug, f"--{landing['method']}"]
    if args.subject is not None:
        call += ["--subject", args.subject]
    if args.body is not None:
        call += ["--body", args.body]
    if args.admin:
        call.append("--admin")
    if args.delete_branch:
        call.append("--delete-branch")
    code, said = run(call, MERGE_TIMEOUT)
    back, state = run(["gh", "pr", "view", number, "--repo", slug, "--json",
                       "state,mergedAt,mergeCommit"], READ_TIMEOUT)
    report: dict[str, object] = {"change": f"{slug}#{number}", "call_exit": code,
                                 "call_said": said[-2000:]}
    if back != 0:
        report.update(landed=None, exit=UNREAD,
                      read_back=f"the host did not say whether it merged: {state[-500:]}")
        return report
    try:
        parsed: object = json.loads(state or "{}")
        read_back = config.as_value(parsed)
    except (json.JSONDecodeError, ValueError):
        read_back = None
    if not isinstance(read_back, dict):
        report.update(landed=None, exit=UNREAD, read_back="the host's answer did not parse")
        return report
    oid = config.as_block(read_back.get("mergeCommit")).get("oid")
    merged = read_back.get("state") == "MERGED"
    report.update(landed=merged, exit=LANDED if merged else NOT_LANDED,
                  state=read_back.get("state"), merged_at=read_back.get("mergedAt"),
                  merge_commit=oid)
    return report


def local_merge(args: _Arguments, landing: Landing, run: Runner) -> dict[str, object]:
    """Merge the ref into the branch checked out at the root, then read the landing back."""
    root, ref = str(landing["root"]), str(landing["local"])
    form = ["--ff-only"] if landing["ff_only"] else ["--squash"] if landing["squash"] else []
    code, said = run(["git", "-C", root, "merge", *form, ref], MERGE_TIMEOUT)
    report: dict[str, object] = {"ref": ref, "root": root, "call_exit": code,
                                 "call_said": said[-2000:]}
    if code == 0 and landing["squash"]:
        code, said = run(["git", "-C", root, "commit", "-m", str(args.subject)], READ_TIMEOUT)
        report.update(commit_exit=code, commit_said=said[-2000:])
    back, head = run(["git", "-C", root, "rev-parse", "HEAD"], READ_TIMEOUT)
    if back != 0:
        report.update(landed=None, exit=UNREAD, read_back="the checkout's head could not be read")
        return report
    report["head"] = head
    if landing["squash"]:
        # ⚠️ A squash rewrites the commits, so ancestry cannot confirm it: the commit made is it.
        report.update(landed=code == 0, exit=LANDED if code == 0 else NOT_LANDED)
        return report
    contained, _ = run(["git", "-C", root, "merge-base", "--is-ancestor", ref, "HEAD"],
                       READ_TIMEOUT)
    report.update(landed=contained == 0, exit=LANDED if contained == 0 else NOT_LANDED)
    return report


def private_refusal(args: _Arguments, landing: Landing) -> str:
    said = "\n\n".join(one for one in (args.subject, args.body) if one)
    if not landing["slug"]:
        return ""
    import boundary  # noqa: PLC0415
    import leads  # noqa: PLC0415

    return leads.sent_refusal([said], boundary.side_of_repo(str(landing["slug"])),
                              holder.identity())


def choice_refusal(landing: Landing, root: str) -> str:
    if landing["item"] is None:
        return ""
    import choices  # noqa: PLC0415

    top = _project(root)
    if top is None:
        return ""
    try:
        held = choices.of_items(config.load(top), top, [str(landing["item"])])
    except (choices.Unreadable, config.ConfigError) as error:
        return f"the choices a role took for this item could not be read: {error}"
    return "; ".join(why for why in map(choices.undecided, held) if why)


def _project(root: str) -> Optional[str]:
    return next((str(one) for one in (Path(root).resolve(), *Path(root).resolve().parents)
                 if (one / config.CONFIG_PATH).is_file()), None)


def _local_head(landing: Landing, root: str, run: Runner) -> tuple[str, str, Optional[str]]:
    code, head = run(["git", "-C", root, "rev-parse", "--verify", f"{landing['local']}^{{commit}}"],
                     READ_TIMEOUT)
    back, base = run(["git", "-C", root, "symbolic-ref", "--short", "HEAD"], READ_TIMEOUT)
    unread = None if code == 0 and back == 0 else "git did not name the commit or the branch"
    return head.strip(), base.strip(), unread


def base_refusal(landing: Landing, root: str, run: Runner) -> str:
    top = _project(root)
    if top is None:
        return ""
    import _host_reads as host_reads  # noqa: PLC0415
    import base_runs  # noqa: PLC0415

    def host(args: list[str], timeout: int) -> tuple[int, str]:
        return run(["gh", *args], timeout)

    try:
        whole = config.load(top)
        slug = str(landing["slug"] or "")
        resolved = base_runs.for_change(whole, slug) if slug else whole.standing_in(root)
        if resolved is None or not base_runs.applies(resolved):
            return ""
        if slug:
            root = resolved.code_root
            head, base, unread = host_reads.change_head(slug, str(landing["number"]), host)
        else:
            head, base, unread = _local_head(landing, root, run)
        if unread:
            return f"whether a check is red on the base could not be read: {unread}"
        return "; ".join(base_runs.held(resolved, root, base, head, host))
    except (config.ConfigError, base_runs.Unread) as error:
        return f"whether a check is red on the base could not be read: {error}"


def land(args: _Arguments, landing: Landing, run: Runner) -> dict[str, object]:
    """Make the landing and say what follows it in the finishing role."""
    private = private_refusal(args, landing)
    if private:
        return {"landed": False, "exit": REFUSED, "refused": private, "item": landing["item"],
                "next": ["nothing was asked of the host: take what is refused out of the text"]}
    undecided = choice_refusal(landing, str(landing["root"] or os.getcwd()))
    if undecided:
        return {"landed": False, "exit": REFUSED, "refused": undecided, "item": landing["item"],
                "next": ["nothing was asked of the host: the choice is answered or the work done "
                         "again first, by the finishing role's step 8"]}
    red = base_refusal(landing, str(landing["root"] or os.getcwd()), run)
    if red:
        return {"landed": False, "exit": REFUSED, "refused": red, "item": landing["item"],
                "next": ["nothing was merged: the check is green on the base first, or the change "
                         "contains the red commit and passes the check"]}
    report = host_merge(args, landing, run) if landing["slug"] else local_merge(args, landing, run)
    report["item"] = landing["item"]
    item = landing["item"]
    shared = ([f"the finishing role's step 10, whether or not that release succeeded: bring the "
               f"shared checkout up to the merge with prune.py host-merged forward --change "
               f"{landing['slug']}#{landing['number']}"] if landing["slug"] else [])
    report["next"] = (
        [f"the finishing role's step 9: move item {item} through the port",
         "the finishing role's step 10: release the tree and the branch with claim.py release",
         *shared,
         "the finishing role's step 10, whether or not that release succeeded: write the landing "
         "save artifact, by references/landing-artifact.md"]
        if item is not None and report.get("landed")
        else ["the change carries no work item, so nothing moves; a tree cut for it is released "
              "with claim.py release", *shared] if report.get("landed")
        else ["nothing landed: the change and its tree stay as they are, and the merge is not "
              "retried until its state is read"])
    return report


# --- self-test ---------------------------------------------------------------


def _view(state: str, oid: Optional[str]) -> str:
    """What the host's read of a change prints, in the fields this command reads."""
    commit: Optional[dict[str, str]] = {"oid": oid} if oid else None
    shown: dict[str, object] = {"state": state, "mergedAt": "x" if oid else None,
                                "mergeCommit": commit}
    return json.dumps(shown)


def self_test() -> int:
    failures = 0

    def check(label: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f" -- {detail}"))
        if not ok:
            failures += 1

    def refused(words: list[str]) -> bool:
        try:
            read(words)
        except Refused:
            return True
        return False

    print("The command line states one landing, and the item or its absence:")
    _, landing = read(["--change", "an-owner/a-repo#7", "--method", "squash", "--item", "12"])
    check("a host landing reads its change, method and item",
          landing["slug"] == "an-owner/a-repo" and landing["number"] == "7"
          and landing["method"] == "squash" and landing["item"] == "12", repr(landing))
    _, landing = read(["--change", "an-owner/a-repo#7", "--method", "merge", "--no-item"])
    check("--no-item is a stated route, read as the same landing", landing["item"] is None
          and landing["number"] == "7", repr(landing))
    _, landing = read(["--local", "a-branch", "--root", "/a/root", "--ff-only", "--item", "3"])
    check("a local landing reads its ref, root and form",
          landing["local"] == "a-branch" and landing["root"] == "/a/root" and landing["ff_only"],
          repr(landing))
    for label, words in (
        ("neither --item nor --no-item", ["--change", "o/r#7", "--method", "squash"]),
        ("both --item and --no-item",
         ["--change", "o/r#7", "--method", "squash", "--item", "1", "--no-item"]),
        ("no change and no local ref", ["--method", "squash", "--item", "1"]),
        ("both a change and a local ref",
         ["--change", "o/r#7", "--method", "squash", "--local", "x", "--root", ".", "--item", "1"]),
        ("a change that is not OWNER/REPO#NUMBER",
         ["--change", "7", "--method", "squash", "--item", "1"]),
        ("a host landing with no method", ["--change", "o/r#7", "--item", "1"]),
        ("a method outside the list", ["--change", "o/r#7", "--method", "fast", "--item", "1"]),
        ("a local landing with no root", ["--local", "x", "--item", "1"]),
        ("a local squash with no subject", ["--local", "x", "--root", ".", "--squash",
                                            "--item", "1"]),
        ("a word this command does not take", ["--change", "o/r#7", "--method", "squash",
                                               "--item", "1", "--force"]),
    ):
        check(f"refused: {label}", refused(words))

    print("\nThe guard reads it at a command position, under an interpreter or not:")
    words = ["--change", "o/r#7", "--method", "squash", "--item", "1"]
    check("run under python3 by its path",
          (landing_of("python3", ["-I", "/a/plugin/scripts/land.py", *words]) or _empty())[
              "number"] == "7")
    check("run directly", (landing_of("/a/plugin/scripts/land.py", words) or _empty())[
        "number"] == "7")
    check("another file of the same interpreter is not it",
          landing_of("python3", ["/a/plugin/scripts/port.py", *words]) is None)
    check("its self-test lands nothing", landing_of("python3", ["land.py", "--self-test"]) is None)
    check("under an interpreter flag that takes a value, it is still read",
          (landing_of("python3", ["-X", "utf8", "land.py", *words]) or _empty())["number"] == "7")
    check("through `uv run`, it is still read",
          (landing_of("uv", ["run", "land.py", *words]) or _empty())["number"] == "7")
    check("a trailing shell comment is not read as its words",
          (landing_of("python3", ["land.py", *words, "#", "a", "note"]) or _empty())["number"]
          == "7")
    check("a subject opening with `#` is text, not a comment",
          (landing_of("python3", ["land.py", *words, "--subject", "#744 a subject"])
           or _empty())["number"] == "7")
    for label, unread in (
        ("a call this grammar refuses", ["--change", "o/r#7", "--method", "squash"]),
        ("a change the shell expands", ["--change", "$C", "--method", "squash", "--no-item"]),
        ("a word the shell substitutes", [*words, "--subject", "`a-command`"]),
    ):
        found = landing_of("python3", ["land.py", *unread])
        check(f"{label} fails closed: read as a landing whose change is unresolved",
              found is not None and found["number"] is None and found["named"] is not None,
              repr(found))

    print("\nThe merge is read back from state, never from the call's exit status:")

    def host(merge_code: int, view: tuple[int, str]) -> tuple[Runner, list[list[str]]]:
        calls: list[list[str]] = []

        def run(argv: Sequence[str], _timeout: int) -> tuple[int, str]:
            calls.append(list(argv))
            if list(argv[:3]) == ["gh", "pr", "merge"]:
                return merge_code, "a client's own words"
            return view

        return run, calls

    args, landing = read(["--change", "o/r#7", "--method", "squash", "--subject", "a subject",
                          "--delete-branch", "--item", "12"])
    run, calls = host(0, (0, _view("MERGED", "abc")))
    report = land(args, landing, run)
    check("a merge the host reads as MERGED is landed, naming the item's steps",
          report["exit"] == LANDED and report["merge_commit"] == "abc"
          and "step 9" in str(report["next"]) and "12" in str(report["next"]), repr(report))
    check("and its landing save, owed whether or not the release succeeds",
          "landing-artifact.md" in str(report["next"])
          and "whether or not that release succeeded" in str(report["next"]), repr(report))
    said = str(report["next"])
    order = [said.find(step) for step in ("claim.py release", "host-merged forward --change o/r#7",
                                          "landing-artifact.md")]
    check("and the shared checkout's fast-forward, between the release and the save",
          -1 not in order and order == sorted(order), repr(report))
    check("the method, the subject and the deletion are named on the client's call",
          calls[0] == ["gh", "pr", "merge", "7", "--repo", "o/r", "--squash", "--subject",
                       "a subject", "--delete-branch"], repr(calls[0]))
    run, calls = host(1, (0, _view("MERGED", "abc")))
    report = land(args, landing, run)
    check("a call that failed after the host merged is read as landed, and not retried",
          report["exit"] == LANDED and sum(c[:3] == ["gh", "pr", "merge"] for c in calls) == 1,
          repr(report))
    run, _ = host(0, (0, _view("OPEN", None)))
    report = land(args, landing, run)
    check("a call that exited 0 with the change still open is not landed",
          report["exit"] == NOT_LANDED and report["landed"] is False, repr(report))
    run, _ = host(0, (1, "rate limited"))
    report = land(args, landing, run)
    check("a read-back the host did not answer is unread, never landed",
          report["exit"] == UNREAD and report["landed"] is None, repr(report))
    args, landing = read(["--change", "o/r#7", "--method", "merge", "--no-item"])
    run, _ = host(0, (0, _view("MERGED", "abc")))
    report = land(args, landing, run)
    check("a change carrying no item lands with nothing to move",
          report["exit"] == LANDED and "no work item" in str(report["next"]), repr(report))
    check("and its shared checkout is still brought up to the merge",
          "host-merged forward --change o/r#7" in str(report["next"]), repr(report))

    print("\nA local landing is read back by ancestry, a squash by its commit:")

    def local(merge_code: int, ancestor: int) -> tuple[Runner, list[list[str]]]:
        calls: list[list[str]] = []

        def run(argv: Sequence[str], _timeout: int) -> tuple[int, str]:
            calls.append(list(argv))
            if "merge-base" in argv:
                return ancestor, ""
            if "rev-parse" in argv:
                return 0, "def"
            if "merge" in argv:
                return merge_code, "merged"
            return 0, ""

        return run, calls

    args, landing = read(["--local", "a-branch", "--root", "/r", "--ff-only", "--item", "3"])
    run, calls = local(0, 0)
    report = land(args, landing, run)
    check("a fast-forward the head now contains is landed",
          report["exit"] == LANDED and calls[0] == ["git", "-C", "/r", "merge", "--ff-only",
                                                    "a-branch"], repr(calls))
    check("and names no fast-forward of the shared checkout, having moved the branch itself",
          "host-merged" not in str(report["next"]), repr(report))
    run, _ = local(1, 1)
    check("a merge that stopped is not landed", land(args, landing, run)["exit"] == NOT_LANDED)
    args, landing = read(["--local", "a-branch", "--root", "/r", "--squash", "--subject", "s",
                          "--no-item"])
    run, calls = local(0, 1)
    report = land(args, landing, run)
    check("a squash commits with its subject and is landed by that commit",
          report["exit"] == LANDED and ["git", "-C", "/r", "commit", "-m", "s"] in calls,
          repr(calls))


    print("\nA client's hint on stderr is not read as its answer:")
    hinted = [sys.executable, "-c", "import json, sys; print(json.dumps({'state': 'OPEN'})); "
              "print('hint: a banner', file=sys.stderr)"]
    code, said = _run(hinted, READ_TIMEOUT)
    check("a clean exit's answer is stdout alone, and parses",
          code == 0 and said == '{"state": "OPEN"}', repr(said))
    failed = [sys.executable, "-c", "import sys; print('a reason', file=sys.stderr); sys.exit(3)"]
    code, said = _run(failed, READ_TIMEOUT)
    check("a failed call still carries what it printed on stderr",
          code == 3 and "a reason" in said, repr(said))
    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s).")
    return 1 if failures else 0


def main(argv: list[str]) -> int:
    try:
        args, landing = read(argv)
    except Refused as error:
        print(f"refused: {error} ({CITATION})", file=sys.stderr)
        return REFUSED
    if args.self_test:
        return self_test()
    report = land(args, landing, _run)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    code = report.get("exit")
    return code if isinstance(code, int) else UNREAD


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))

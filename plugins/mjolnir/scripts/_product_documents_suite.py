#!/usr/bin/env python3
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
import tempfile
from collections.abc import Callable
from unittest import mock

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import config as reader  # noqa: E402
import _planted_ledgers as plants  # noqa: E402
import ledger  # noqa: E402
import product_documents as carrier  # noqa: E402

ITEM = "7"
BASE = "main"
GUIDE = "docs/guide.md"
HOST_BASE = "a-base/ref"


def plant(resolved: reader.Config, root: str, item: str, base: str = HOST_BASE,
          review: str | None = "clear") -> None:
    files = carrier.Files(ledger.top(root))
    if base == HOST_BASE:
        ledger._git(files.root, "branch", "-f", base, "HEAD")
    result: reader.Block = {"item": item, "searched": {"where": ["every file"], "for": "a behaviour"},
                            "read": [], "updated": [], "new_behaviour": [], "found_none": True}
    bound = carrier._bound(files, base, [])
    carrier._write(resolved, files.root, item, carrier.RESULT,
                   {"result": result, "covers": [], "bound": bound})
    if review is None:
        with contextlib.suppress(FileNotFoundError):
            os.remove(os.path.join(carrier._directory(resolved, files.root, item), carrier.REVIEW))
        return
    findings: list[reader.Value] = [{"what": "a wrong line", "state": "open"}] \
        if review == "open" else []
    carrier._write(resolved, files.root, item, carrier.REVIEW,
                   {"review": {"item": item, "read": [], "findings": findings},
                    "of": carrier._digest(result), "bound": bound})


class _World:
    def __init__(self, where: str, listed: list[str] | None) -> None:
        os.makedirs(where)
        self.root = plants._scratch_repository(where)
        self.git("branch", "-M", BASE)
        self.write("README.md", "It prints one line.\n")
        self.write(GUIDE, "A guide.\n")
        self.write("app.py", "print(1)\n")
        self.commit("the start")
        self.git("checkout", "-q", "-b", f"feature/{ITEM}-x")
        self.project = plants._scratch_project(where, self.root, None)
        self.state(listed)

    def state(self, listed: list[str] | None) -> None:
        path = os.path.join(self.project, ".claude", "mjolnir.yaml")
        with open(path, encoding="utf-8") as handle:
            text = re.sub(r"(?m)^product_documents:\n(?:  .*\n)*", "", handle.read())
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text + f"\nproduct_documents:\n  files: {json.dumps(listed or 'none')}\n")
        self.resolved = reader.load(self.project)

    def git(self, *args: str) -> str:
        return ledger._git(self.root, *args).decode("utf-8").strip()

    def write(self, name: str, text: str | bytes) -> None:
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(text.encode("utf-8") if isinstance(text, str) else text)

    def commit(self, said: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", said)
        return self.git("rev-parse", "HEAD")

    def call(self, *argv: str, given: reader.Block | None = None) -> tuple[int, str]:
        words = ["--skills-root", self.project, *argv, "--root", self.root]
        with tempfile.TemporaryDirectory() as scratch:
            if given is not None:
                path = os.path.join(scratch, "given.json")
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(given, handle)
                words += ["--file", path]
            with contextlib.redirect_stdout(io.StringIO()) as said, \
                    contextlib.redirect_stderr(io.StringIO()) as complained:
                status = carrier.main(words)
        return status, said.getvalue() + complained.getvalue()

    def keep(self, given: reader.Block) -> tuple[int, str]:
        return self.call("keep", "--item", ITEM, "--base", BASE, given=given)

    def review(self, given: reader.Block) -> tuple[int, str]:
        return self.call("review", "--item", ITEM, given=given)

    def why(self, commit: str | None = None) -> str:
        return carrier.result_missing(self.resolved, self.root, ITEM, commit) or ""

    def asked(self, base: str = BASE) -> list[str]:
        return carrier.withheld(self.resolved, self.root, ITEM, self.git("rev-parse", "HEAD"), base)


Check = Callable[[str, bool, object], None]


def _result(**fields: reader.Value) -> reader.Block:
    made: reader.Block = {"item": ITEM, "read": ["README.md", GUIDE], "updated": [], "new_behaviour": []}
    made.update(fields)
    return made


def _answer(said: str) -> reader.Block:
    loaded: object = json.loads(said)
    return reader.as_block(reader.as_value(loaded))


def _without(block: reader.Block, field: str) -> reader.Block:
    return {name: value for name, value in block.items() if name != field}


UPDATED: list[reader.Value] = [{"document": "README.md", "was": "one line", "now": "two lines"}]
SEARCHED: reader.Block = {"where": ["README.md", "docs"], "for": "how many lines it prints"}


def _listed(where: str, check: Check) -> None:
    print("\nA project that lists its documents:")
    one = _World(os.path.join(where, "listed"), ["README.md", "docs/**/*.md"])
    status, said = one.call("decide")
    check("`decide` names each file the patterns match", status == 0 and GUIDE in said, said)
    one.write("app.py", "print(1)\nprint(2)\n")
    check("with nothing kept, `read` says so with an exit of its own",
          one.call("read", "--item", ITEM)[0] == 3 and "not `none affected`" in one.why(), one.why())

    refusals: tuple[tuple[str, reader.Block, str], ...] = (
        ("a result with no answer at all", _result(), "unanswered"),
        ("a result that leaves out the new behaviour", _without(
            _result(none_affected=True), "new_behaviour"), "new_behaviour"),
        ("a new behaviour with neither a document nor a reason", _result(
            none_affected=True, new_behaviour=[{"behaviour": "a second line"}]), "exactly one"),
        ("a new behaviour with both", _result(new_behaviour=[
            {"behaviour": "a second line", "document": GUIDE, "reason": "none"}]), "exactly one"),
        ("a new behaviour whose document this branch leaves as it was", _result(
            new_behaviour=[{"behaviour": "a second line", "document": GUIDE}]), "does not change it"),
        ("an updated document this branch leaves as it was", _result(updated=UPDATED),
         "does not change it"),
        ("a listed document left out", _result(read=["README.md"], none_affected=True), GUIDE),
        ("every document named as unread while each can be read", _result(read=[], unread=[
            {"document": "README.md", "why": "x"}, {"document": GUIDE, "why": "x"}]), "can be read"),
        ("an unread document that is no file", _result(none_affected=True, unread=[
            {"document": "docs/gone.md", "why": "x"}]), "no file"),
        ("`none_affected` that is not `true`", _result(none_affected=False), "is `true` or"),
        ("a search recorded beside a list", _result(none_affected=True, searched=SEARCHED),
         "states one"),
        ("`found_none` beside a list", _result(found_none=True), "a list"),
        ("a document read that is no file", _result(
            read=["README.md", GUIDE, "docs/gone.md"], none_affected=True), "no file"),
        ("a document both read and unread", _result(none_affected=True, unread=[
            {"document": GUIDE, "why": "x"}]), "can be read"),
        ("an unread document with no reason", _result(
            read=["README.md"], none_affected=True, unread=[{"document": GUIDE}]), "could not be read"),
        ("a field the form does not carry", _result(none_affected=True, note="x"), "the form does not"),
        ("a result about another item", _result(item="8", none_affected=True), "about item"),
    )
    for label, given, fragment in refusals:
        status, said = one.keep(given)
        check(f"⛔ {label} is refused", status == 1 and fragment in said, said)
    check("and none of them was kept", one.call("read", "--item", ITEM)[0] == 3, one.why())

    status, said = one.keep(_result(none_affected=True))
    check("a result saying none is affected is kept with the documents read", status == 0, said)
    head = one.commit("the work, as it was read")
    check("committing the content that was read leaves it standing",
          one.why() == "" and one.why(head) == "", one.why(head))

    one.write("README.md", "It prints two lines.\n")
    check("⛔ a later change to a document makes it stale, naming what moved",
          "README.md" in one.why() and "changed" in one.why(), one.why())
    check("while the commit it was kept for still holds", one.why(head) == "", one.why(head))
    check("an update beside `none_affected` is refused",
          "stands beside" in one.keep(_result(updated=UPDATED, none_affected=True))[1], "")
    status, said = one.keep(_result(updated=UPDATED, new_behaviour=[
        {"behaviour": "a second line", "document": "README.md"},
        {"behaviour": "a log line", "reason": "nobody reads it"}]))
    check("an updated document and each new behaviour's answer are kept",
          status == 0 and '"outcome": "updated"' in said, said)
    check("⛔ the commit without that correction does not hold", "README.md" in one.why(head),
          one.why(head))
    head = one.commit("the correction")
    check("the commit with it does", one.why(head) == "", one.why(head))
    check("a base other than the change's is refused", "against `release/x`" in str(
        carrier.result_missing(one.resolved, one.root, ITEM, head, "release/x")), "")

    print("\nThe review's reading of it:")
    check("⛔ the merge ask is withdrawn with no review", "no review" in " ".join(one.asked()),
          one.asked())
    read: list[reader.Value] = ["README.md", GUIDE]
    clear: reader.Block = {"item": ITEM, "read": read, "findings": []}
    readings: list[tuple[str, reader.Block, str]] = [
        ("a reading that leaves out a document", {**clear, "read": ["README.md"]}, GUIDE),
        ("a reading that names a readable document as unread",
         {**clear, "read": ["README.md"], "unread": [{"document": GUIDE, "why": "x"}]}, "can be read"),
        ("a reading of a document that is no file",
         {**clear, "read": [*read, "docs/gone.md"]}, "no file"),
        ("a reading that states no findings", _without(clear, "findings"), "findings"),
        ("a finding in no state", {**clear, "findings": [{"what": "wrong"}]}, "in no state"),
        ("a finding fixed with no answer",
         {**clear, "findings": [{"what": "wrong", "state": "fixed"}]}, "answer"),
    ]
    for label, given, fragment in readings:
        status, said = one.review(given)
        check(f"⛔ {label} is refused", status == 1 and fragment in said, said)
    wrong: reader.Block = {"what": "the guide still says one line", "document": GUIDE, "state": "open"}
    status, said = one.review({**clear, "findings": [wrong]})
    check("a reading with a finding is kept", status == 0, said)
    check("⛔ and withdraws the ask while the finding is open",
          "still says one line" in " ".join(one.asked()), one.asked())
    one.write(GUIDE, "A guide to two lines.\n")
    one.commit("the fix")
    check("⛔ the fix makes the result stale, naming what moved",
          len(one.asked()) == 1 and GUIDE in one.asked()[0] and "before" in one.asked()[0], one.asked())
    check("⛔ and the review cannot be kept over a stale result", one.review(clear)[0] == 1, "")
    fixed: list[reader.Value] = [*UPDATED, {"document": GUIDE, "was": "one line", "now": "two"}]
    status, said = one.keep(_result(updated=fixed))
    check("the documents are read again", status == 0, said)
    check("⛔ and the review's own reading is stale until it is too",
          "the review read" in " ".join(one.asked()), one.asked())
    status, said = one.review(clear)
    check("⛔ a reading that drops the earlier finding is refused",
          status == 1 and "leaves them out" in said, said)
    status, said = one.review({**clear, "findings": [
        {**wrong, "state": "fixed", "answer": "the guide says two"}]})
    check("one that carries it as fixed is kept", status == 0, said)
    check("and the ask is put", one.asked() == [], one.asked())
    check("⛔ but not for a change against another base", "against `release/x`" in " ".join(
        one.asked("release/x")), one.asked("release/x"))
    status, said = one.keep(_result(updated=fixed, new_behaviour=[
        {"behaviour": "a log line", "reason": "nobody reads it"}]))
    check("⛔ a result kept again after the review withdraws the ask, with no file changed",
          status == 0 and "kept again after the review" in " ".join(one.asked()), one.asked())
    status, said = one.review({**clear, "findings": [
        {**wrong, "state": "fixed", "answer": "the guide says two"}]})
    check("and the review of it puts the ask", status == 0 and one.asked() == [], said)

    print("\nA listed document that cannot be read, and a pattern matching nothing:")
    one.write("docs/binary.md", b"\xff\xfe\x00")
    status, said = one.call("decide")
    check("the document is named with the reason, and the step goes on",
          status == 0 and "docs/binary.md" in said and "not a text file" in said, said)
    status, said = one.keep(_result(read=[*read, "docs/binary.md"], updated=fixed))
    check("⛔ counting it as read is refused", status == 1 and "Name it under `unread`" in said, said)
    status, said = one.keep(_result(updated=fixed, unread=[
        {"document": "docs/binary.md", "why": "it is not a text file"}]))
    check("naming it as unread is kept", status == 0, said)
    status, said = one.keep(_result(read=[], none_affected=True, updated=[], unread=[
        {"document": "docs/binary.md", "why": "it is not a text file"}]))
    check("⛔ and it never stands for a document that could be read", status == 1 and GUIDE in said, said)
    one.state(["README.md", "manual/*.md"])
    status, said = one.call("decide")
    check("⛔ a pattern that matches no file is named and stops the step",
          status == 1 and "manual/*.md" in said, said)
    check("⛔ and a result kept earlier does not stand over it", "manual/*.md" in one.why(), one.why())


def _unlisted(where: str, check: Check) -> None:
    print("\nA project that states no list:")
    one = _World(os.path.join(where, "unlisted"), None)
    status, said = one.call("decide")
    check("the step still runs, says no list is stated and offers where to search",
          status == 0 and '"listed": false' in said and "README.md" in said
          and '"docs": 1' in said and "no `product_documents.files`" in said, said)
    one.write("app.py", "print(1)\nprint(2)\n")
    one.write("README.md", "It prints two lines.\n")
    for label, given, fragment in (
        ("a result that does not say what was searched", _result(updated=UPDATED), "searched"),
        ("a search that names no place", _result(
            updated=UPDATED, searched={"where": [], "for": "x"}), "no place"),
        ("a search that found nothing written as none affected", _result(
            read=[], none_affected=True, searched=SEARCHED), "found_none"),
        ("`found_none` beside a document read", _result(found_none=True, searched=SEARCHED),
         "found no document"),
    ):
        status, said = one.keep(given)
        check(f"⛔ {label} is refused", status == 1 and fragment in said, said)
    check("a search that found nothing is kept as an answer of its own", '"outcome": "found_none"' in
          one.keep(_result(read=[], found_none=True, searched=SEARCHED))[1], "")
    status, said = one.keep(_result(read=[GUIDE], updated=UPDATED, searched=SEARCHED))
    check("a document the search found is kept as updated", status == 0, said)
    check("⛔ and refused where the branch leaves it as it was", "does not change it" in one.keep(
        _result(updated=[{"document": GUIDE, "was": "x", "now": "y"}], searched=SEARCHED))[1], "")

    print("\nThe base moves, and files that are no plain text:")
    one.write("a name\nin two lines.txt", "x\n")
    os.symlink("README.md", os.path.join(one.root, "link"))
    status, said = one.keep(_result(updated=UPDATED, searched=SEARCHED))
    head = one.commit("the work")
    check("an odd name and a link read the same before and after the commit",
          status == 0 and one.why(head) == "", said + one.why(head))
    one.git("checkout", "-q", BASE)
    one.write("other.py", "pass\n")
    one.commit("somebody else's change")
    one.git("checkout", "-q", "-")
    one.git("merge", "-q", "--no-edit", BASE)
    check("taking in a base that touched none of these files leaves it standing",
          one.why() == "", one.why())
    path = os.path.join(carrier._directory(one.resolved, one.root, ITEM), carrier.RESULT)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("[]")
    check("⛔ a record that cannot be read is unread, never a result that stands",
          one.call("read", "--item", ITEM)[0] == 2, "")


def _bound(where: str, check: Check) -> None:
    print("\nA link, a submodule, and a file left out of the commit:")
    one = _World(os.path.join(where, "bound"), ["guide.md"])
    one.git("checkout", "-q", BASE)
    one.write("text/real.md", "It prints one line.\n")
    os.symlink("text/real.md", os.path.join(one.root, "guide.md"))
    os.symlink("../elsewhere.md", os.path.join(one.root, "out.md"))
    start = one.git("rev-parse", "HEAD")
    one.git("update-index", "--add", "--cacheinfo", f"160000,{start},vendored")
    one.git("add", "guide.md", "out.md", "text")
    one.git("commit", "-q", "-m", "a link and a submodule")
    one.git("branch", "-f", f"feature/{ITEM}-x", BASE)
    one.git("checkout", "-q", f"feature/{ITEM}-x")
    os.makedirs(os.path.join(one.root, "vendored"), exist_ok=True)
    one.git("update-index", "--cacheinfo", f"160000,{one.git('rev-parse', 'HEAD')},vendored")
    one.git("commit", "-q", "-m", "the submodule moved")
    linked = _result(read=["guide.md"], none_affected=True)
    status, said = one.call("keep", "--item", ITEM, "--base", f"origin/{BASE}", given=linked)
    head = one.git("rev-parse", "HEAD")
    check("a submodule that is not checked out reads the same in the tree and at the commit",
          status == 0 and one.why() == "" and one.why(head) == "", said + one.why(head))
    check("a base named with its remote is the branch itself", carrier.result_missing(
        one.resolved, one.root, ITEM, head, BASE) is None, "")
    one.state(["out.md"])
    status, said = one.keep(_result(read=["out.md"], none_affected=True))
    check("⛔ a link that leaves the project is no document that was read",
          status == 1 and "leads out of the project" in said, said)
    one.state(["guide.md"])
    one.git("checkout", "-q", BASE)
    one.write("text/real.md", "It prints three lines.\n")
    one.git("add", "text")
    one.git("commit", "-q", "-m", "somebody else's change")
    one.git("checkout", "-q", "-")
    one.git("merge", "-q", "--no-edit", BASE)
    check("⛔ a base that changed the file a linked document leads to makes the result stale",
          "text/real.md" in one.why(), one.why())

    one.write("left-out.txt", "x\n")
    one.keep(linked)
    head = one.git("rev-parse", "HEAD")
    check("a file left uncommitted is named at the commit, with the way to read the commit instead",
          "left-out.txt" in one.why(head) and f"--commit {head}" in one.why(head), one.why(head))
    status, said = one.call("keep", "--item", ITEM, "--base", BASE, "--commit", head, given=linked)
    check("and the result kept for the commit stands there", status == 0 and one.why(head) == "",
          said + one.why(head))
    status, said = one.call("review", "--item", ITEM, "--commit", head,
                            given={"item": ITEM, "read": ["guide.md"], "findings": []})
    check("as the review kept for it does", status == 0 and one.asked() == [], one.asked())

    status, said = one.call("review", "--item", ITEM, given={"item": ITEM, "read": ["guide.md"],
                                                              "findings": []})
    check("a review over that tree is refused, naming the way to read the commit",
          status == 1 and "--commit <the commit>" in said, said)

    one.git("branch", "release/x", BASE)
    one.call("keep", "--item", ITEM, "--base", "release/x", "--commit", head, given=linked)
    check("⛔ a review read against one base does not stand for a result kept against another",
          "and the result is against `release/x`" in " ".join(one.asked("release/x")),
          one.asked("release/x"))

    print("\nA linked folder, a file that became a folder, a stored form, and an odd name:")
    odd = _World(os.path.join(where, "odd"), ["guide.md"])
    odd.write("text/real.md", "It prints one line.\n")
    os.symlink("text", os.path.join(odd.root, "pages"))
    os.symlink("pages/real.md", os.path.join(odd.root, "guide.md"))
    os.remove(os.path.join(odd.root, "app.py"))
    odd.write("app.py/a.py", "print(1)\n")
    odd.git("add", "-A")
    blob = odd.git("rev-parse", f"{BASE}:README.md")
    odd.git("update-index", "--add", "--cacheinfo", f"100644,{blob},caf\udce9.txt")
    odd.git("commit", "-q", "-m", "the work")
    head = odd.git("rev-parse", "HEAD")
    status, said = odd.call("keep", "--item", ITEM, "--base", BASE, "--commit", head, given=linked)
    path = os.path.join(carrier._directory(odd.resolved, odd.root, ITEM), carrier.RESULT)
    with open(path, encoding="utf-8") as handle:
        loaded: object = json.load(handle)
    record = reader.as_block(reader.as_value(loaded))
    held = reader.as_block(reader.as_block(record.get("bound")).get("documents"))
    check("a document reached through a linked folder is read, and bound to each link and the file",
          status == 0 and {*held} == {"guide.md", "pages", "text/real.md"}, said or str(held))
    check("a change with a name that is no UTF-8 is kept and holds", odd.why(head) == "", odd.why(head))
    tree, there = (carrier.Files(odd.root, at).blobs(["app.py"]) for at in (None, head))
    check("a file that became a folder is gone in the tree and at the commit alike",
          tree == there == {"app.py": None}, (tree, there))

    odd.state(["docs/*.pdf"])
    odd.git("config", "filter.stored.clean", "wc -c")
    odd.write(".gitattributes", "*.pdf filter=stored\n")
    odd.write("docs/a.pdf", b"\x00\x01\xff")
    odd.git("rm", "-q", "--cached", "caf\udce9.txt")
    odd.git("add", ".gitattributes", "docs")
    odd.git("commit", "-q", "-m", "a document stored in another form")
    status, said = odd.keep(_result(read=[], unread=[{"document": "docs/a.pdf", "why": "no text"}]))
    head = odd.git("rev-parse", "HEAD")
    check("a document git stores in another form is unread in the tree and at the commit alike",
          status == 0 and odd.why(head) == "", said + odd.why(head))

    print("\nWhat setup suggests:")
    found = carrier.patterns(["README.md", "docs/a.rst", "docs/b/c.md", "docs/d.png", "src/docs/e.md"])
    check("a pattern for each kind of text a folder holds, and none for a kind it does not",
          found == ["README.md", "docs/**/*.md", "docs/**/*.rst"], found)


def _split(where: str, check: Check) -> None:
    print("\nA listed document that is an index of parts:")
    one = _World(os.path.join(where, "split"), ["docs/guide.md"])
    printing, saving, asking = (f"docs/guide/{name}.md" for name in ("printing", "saving", "asking"))
    one.write(GUIDE, "A guide.\n\n- [Printing](guide/printing.md)\n- [Saving](guide/saving.md)\n")
    one.write(printing, "It prints one line.\n")
    one.write(saving, "It saves.\n")
    one.commit("a guide in parts")
    one.git("branch", "-f", BASE, "HEAD")
    one.write("app.py", "print(1)\nprint(2)\n")
    status, said = one.call("decide")
    decided = _answer(said)
    check("`decide` names the index and its parts, and lists the index alone",
          status == 0 and decided["files"] == [GUIDE]
          and decided["indexes"] == {GUIDE: [printing, saving]}, said)

    def parts(*read: str, why: str = "the parts on printing", **more: reader.Value) -> reader.Block:
        entry: reader.Block = {"index": GUIDE, "read": [*read], "why": why}
        return _result(read=[GUIDE], none_affected=True, parts=[{**entry, **more}])

    refusals: tuple[tuple[str, reader.Block, str], ...] = (
        ("a result that does not say which parts were read", _result(
            read=[GUIDE], none_affected=True), "never read as none"),
        ("a choice of parts with no reason", parts(printing, why=" "), "were chosen"),
        ("a part of no index", parts("README.md"), "no parts of"),
        ("parts of a document that is no index", parts(printing, index="README.md"),
         "no listed index"),
        ("an index left out of what was read", {**parts(printing), "read": []}, GUIDE),
    )
    for label, given, fragment in refusals:
        status, said = one.keep(given)
        check(f"⛔ {label} is refused", status == 1 and fragment in said, said)
    status, said = one.keep(parts(why="no part is about counting lines"))
    check("a result saying that no part is concerned is kept", status == 0, said)
    status, said = one.keep(parts(printing))
    check("a part read counts as a document read", status == 0
          and _answer(said)["covers"] == [GUIDE, printing], said)
    clear: reader.Block = {"item": ITEM, "read": [GUIDE, printing], "findings": []}
    status, said = one.review(clear)
    check("⛔ a review that does not choose the parts again is refused",
          status == 1 and "never read as none" in said, said)
    choice: reader.Block = {"index": GUIDE, "read": [saving], "why": "saving prints too"}
    status, said = one.review({**clear, "parts": [choice]})
    check("one that reads a part the result left out is kept", status == 0
          and _answer(said)["covers"] == [GUIDE, printing, saving], said)
    encoded = "docs/guide/two words.md"
    one.write(encoded, "Two words.\n")
    for form in ("guide/two%20words.md", "/docs/guide/two%20words.md"):
        one.write(GUIDE, f"A guide.\n\n- [Two words]({form})\n")
        check(f"an index that links a part as `{form}` is an index",
              GUIDE in reader.as_block(_answer(one.call("decide")[1])["indexes"]), form)
    one.write(GUIDE, "A guide.\n\n- [Printing](guide/printing.md)\n- [Saving](guide/saving.md)\n")
    os.remove(os.path.join(one.root, encoded))
    one.write(saving, "It saves two lines.\n")
    check("⛔ a part changed since makes the result stale", saving in one.why(), one.why())
    status, said = one.keep(parts(printing))
    check("⛔ and a changed part left out of the choice is refused",
          status == 1 and saving in said and "changes" in said, said)
    status, said = one.keep(parts(printing, saving))
    check("one that names it is kept", status == 0, said)
    short: reader.Block = {"index": GUIDE, "read": [printing], "why": "printing"}
    status, said = one.review({**clear, "read": [GUIDE, printing, saving], "parts": [short]})
    check("⛔ and a review whose choice leaves out a changed part is refused",
          status == 1 and saving in said and "changes" in said, said)
    one.write(asking, "It asks.\n")
    check("a part the index does not link is still named", asking in one.call("decide")[1], "")
    one.write(GUIDE, "A guide.\n")
    check("a document that links nothing in the directory of its name is no index",
          _answer(one.call("decide")[1])["indexes"] == {}, "")
    one.write(GUIDE, "A guide.\n\n- [Printing](guide/printing.md)\n")
    one.state(["docs/**/*.md"])
    check("⛔ and a part a pattern lists itself is read whole, never chosen",
          _answer(one.call("decide")[1])["indexes"] == {}, "")


def _disabled(where: str, check: Check) -> None:
    print("\nPlanted: with a refusal taken out, what it refuses is kept:")
    one = _World(os.path.join(where, "disabled"), ["README.md"])
    one.write("app.py", "print(2)\n")
    held = _result(read=["README.md"], none_affected=True)
    one.keep(held)
    one.write("app.py", "print(3)\n")

    def still(_bound: reader.Block, _files: carrier.Files) -> list[str]:
        return []

    stale = one.why()
    with mock.patch.object(carrier, "_moved", still):
        check("the comparison with what was read", stale != "" and one.why() == "", stale)

    def anything(_files: carrier.Files, _names: list[str], _read: list[str]) -> None:
        return None

    gone = _result(read=["README.md", "gone.md"], none_affected=True)
    refused = one.keep(gone)[0]
    with mock.patch.object(carrier, "_held_as_read", anything):
        check("the reading of each document", refused == 1 and one.keep(gone)[0] == 0, refused)


def self_test() -> int:
    failures: list[str] = []

    def check(label: str, ok: bool, detail: object = "") -> None:
        print(f"  {'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f" -- {detail}"))
        if not ok:
            failures.append(label)

    with tempfile.TemporaryDirectory() as where:
        _listed(where, check)
        _unlisted(where, check)
        _bound(where, check)
        _split(where, check)
        _disabled(where, check)
    print()
    if failures:
        print(f"{len(failures)} assertion(s) did not hold.")
        return 1
    print("Every assertion held.")
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))

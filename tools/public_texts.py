#!/usr/bin/env python3
"""Read every text this repository has published on its host, and reword the ones a person agreed to.

The rule is schema § 14, *No figure and no description of another project leaves its machine*.
What this holds and what it cannot is in docs/single-source-of-truth.md, under *The texts already
published*.

Usage:
    public_texts.py fetch                read every published text into the clone's record store
    public_texts.py scan                 list what the wide terms match in them and in the tree
    public_texts.py show                 render the proposals, and print the mark a yes is bound to
    public_texts.py agree --mark M --said WORDS
                                         record the person's yes to exactly these proposals
    public_texts.py apply [--at-most N]  write the agreed proposals, one at a time
    public_texts.py --self-test          run every case against a stand-in for the host
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plugins" / "mjolnir" / "scripts"))
sys.path.insert(0, str(ROOT / "tools"))

import throttle  # noqa: E402
from run_log import _block, _list, _number, _text  # noqa: E402
from check_no_project_names import LINE_BREAK, another_project_told  # noqa: E402

Entry = dict[str, object]
Client = Callable[[list[str], str], "tuple[int, str, str]"]

PLACE = Path("mjolnir") / "records" / "public-texts"
PAGE = 100
FLOOR = 600
APART = 1.0
A_MINUTE, AN_HOUR = 60, 500
WAIT_AT_MOST = 3700
SECONDS = 60

NUMBER = r"(?:one|two|three|four|five|six|seven|eight|nine|\d+)"
WIDE = {
    "adopter": r"\badopters?\b",
    "adopting project": r"\badopting (?:projects?|repositor(?:y|ies))\b",
    "another project": r"\b(?:another|other|a second|a different) (?:projects?|repositor(?:y|ies))\b",
    "a count of projects": rf"\b(?:{NUMBER}) (?:\w+ )?(?:projects?|copies|carriers|installations|"
                           r"repositories|codebases)\b|\bone project's\b",
    "surveyed": r"\bsurvey(?:s|ed)?\b",
    "measured": r"\bmeasured (?:project|case|instance|on|in|at|by|against|across)\b",
    "a lettered project": r"\bProjects? [A-F]\b",
    "where it came from": r"\bproject it came from\b|\breported by an? \w+\b",
    "a copy of a role": r"\bcop(?:y|ies)\b[^.\n]{0,40}\b(?:role|skill|loop|command)s?\b",
}

LISTS = (
    ("issue", "issues?state=all", ("title", "body")),
    ("comment", "issues/comments?sort=created", ("body",)),
    ("review comment", "pulls/comments?sort=created", ("body",)),
    ("release", "releases?x=1", ("name", "body")),
    ("milestone", "milestones?state=all", ("title", "description")),
)
REVIEWS = """query($owner:String!,$name:String!,$after:String){repository(owner:$owner,name:$name){
issues{totalCount} pullRequests(first:50,after:$after){totalCount pageInfo{hasNextPage endCursor}
nodes{number reviews(first:100){totalCount nodes{databaseId url body}}}}}}"""


class Unread(Exception):
    pass


class Refused(Exception):
    pass


def _rows(value: object) -> list[Entry]:
    return [_block(one) for one in _list(value)]


def mark(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _gh(arguments: list[str], given: str) -> tuple[int, str, str]:
    done = subprocess.run(["gh", *arguments], input=given, capture_output=True, text=True,
                          check=False, timeout=SECONDS)
    return done.returncode, done.stdout, done.stderr


class Host:
    def __init__(self, repository: str, client: Client = _gh,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.repository = repository
        self.client = client
        self.sleep = sleep

    def call(self, path: str, method: str = "GET", fields: Entry | None = None) -> object:
        arguments = ["api", "--include", "--method", method, path]
        given = ""
        if fields is not None:
            arguments += ["--input", "-"]
            given = json.dumps(fields)
        for tried in range(4):
            try:
                code, out, said = self.client(arguments, given)
            except subprocess.TimeoutExpired:
                raise Unread(f"{path}: no answer in {SECONDS} s") from None
            if code == 0:
                body = throttle.HEAD_BLOCK.sub("", out, count=1) or "null"
                try:
                    answer: object = json.loads(body)
                except ValueError:
                    raise Unread(f"{path}: the answer is no JSON") from None
                return answer
            held = throttle.reading(throttle.refused_text(out, said))
            if held is None:
                raise Unread(f"{path}: {said.strip()[:160] or 'the host refused it'}")
            wait = held.wait if held.source else held.wait << tried
            if tried == 3 or wait > WAIT_AT_MOST:
                raise Unread(f"{path}: refused for a rate limit, {wait} s still to wait")
            self.sleep(wait)
        raise Unread(path)

    def pages(self, listing: str) -> list[Entry]:
        found: list[Entry] = []
        page = 1
        while True:
            answer = self.call(f"repos/{self.repository}/{listing}&per_page={PAGE}&page={page}")
            if not isinstance(answer, list):
                raise Unread(f"{listing}: page {page} is no list")
            rows = _rows(answer)
            found += rows
            if len(rows) < PAGE:
                return found
            page += 1

    def reviews(self) -> tuple[list[Entry], int]:
        owner, _, name = self.repository.partition("/")
        found: list[Entry] = []
        after: object = None
        while True:
            answer = _block(self.call("graphql", "POST", {
                "query": REVIEWS, "variables": {"owner": owner, "name": name, "after": after}}))
            whole = _block(_block(answer.get("data")).get("repository"))
            changes = _block(whole.get("pullRequests"))
            if answer.get("errors") or not changes:
                raise Unread("reviews: the host answered with an error")
            for change in _rows(changes.get("nodes")):
                held = _block(change.get("reviews"))
                rows = _rows(held.get("nodes"))
                if len(rows) != _number(held.get("totalCount")):
                    raise Unread(f"reviews: change {change.get('number')} has more than one page")
                found += [{**row, "number": change.get("number")} for row in rows]
            page = _block(changes.get("pageInfo"))
            if page.get("hasNextPage") is not True:
                total = (_number(_block(whole.get("issues")).get("totalCount"))
                         + _number(changes.get("totalCount")))
                return found, total
            after = page.get("endCursor")

    def allowance(self) -> int:
        answer = _block(self.call("rate_limit"))
        return _number(_block(_block(answer.get("resources")).get("core")).get("remaining"))


def _address(kind: str, row: Entry) -> str:
    if kind in ("issue", "milestone"):
        return str(row.get("number"))
    if kind == "review":
        return f"{row.get('number')}/{row.get('databaseId')}"
    return str(row.get("id"))


def fetch(host: Host, place: Path) -> int:
    left = host.allowance()
    print(f"{left} requests are left this hour.")
    if left < FLOOR:
        raise Refused(f"fewer than {FLOOR} requests are left, and other sessions share them")
    texts: list[Entry] = []
    counts: Entry = {}
    unread: list[str] = []

    def keep(kind: str, rows: list[Entry], fields: tuple[str, ...]) -> None:
        for row in rows:
            named = "pull request" if kind == "issue" and "pull_request" in row else kind
            counts[named] = _number(counts.get(named)) + 1
            texts.extend({"kind": kind, "at": _address(kind, row), "field": field,
                          "is": named, "url": _text(row.get("html_url")) or _text(row.get("url")),
                          "text": _text(row.get(field))}
                         for field in fields if _text(row.get(field)))

    for kind, listing, fields in LISTS:
        try:
            keep(kind, host.pages(listing), fields)
        except Unread as problem:
            unread.append(f"{kind}: {problem}")
    try:
        rows, total = host.reviews()
        keep("review", rows, ("body",))
        read = _number(counts.get("issue")) + _number(counts.get("pull request"))
        if read != total:
            unread.append(f"issue: {read} were read and the host states {total}")
    except Unread as problem:
        unread.append(f"review: {problem}")
    told: Entry = {"counts": counts, "unread": unread}
    _write(place / "texts.json", {**told, "texts": texts})
    print(json.dumps(told, indent=2))
    return 1 if unread else 0


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    beside = path.with_suffix(path.suffix + ".new")
    beside.write_text(json.dumps(value, indent=1, ensure_ascii=False), encoding="utf-8")
    beside.replace(path)


def _read(path: Path) -> object:
    try:
        value: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as problem:
        raise Refused(f"{path.name} could not be read: {type(problem).__name__}") from None
    return value


def matches(text: str) -> list[Entry]:
    found: list[Entry] = []
    for paragraph in filter(str.strip, re.split(r"\n", text)):
        line = str(paragraph)
        terms = [name for name, term in WIDE.items() if re.search(term, line, re.IGNORECASE)]
        if terms:
            found.append({"terms": terms, "line": line})
    rows = text.split("\n")
    for first, second in zip(rows, rows[1:]):
        if not first.strip() or not second.strip():
            continue
        both = LINE_BREAK.sub(" ", f"{first}\n{second}")
        terms = [name for name, term in WIDE.items() if re.search(term, both, re.IGNORECASE)
                 and not any(re.search(term, one, re.IGNORECASE) for one in (first, second))]
        if terms:
            found.append({"terms": terms, "line": both})
    if another_project_told(text) and not found:
        found.append({"terms": ["told"], "line": text})
    return found


def scan(place: Path, tree: Path) -> int:
    fetched = _block(_read(place / "texts.json"))
    unread = fetched.get("unread")
    public = [{**one, "text": "", "matches": found} for one in _rows(fetched.get("texts"))
              if (found := matches(_text(one.get("text"))))]
    listed = subprocess.run(["git", "-C", os.fspath(tree), "ls-files", "-z"], capture_output=True,
                            text=True, check=True).stdout
    files: list[Entry] = []
    for name in filter(None, listed.split("\0")):
        try:
            text = (tree / name).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if found := matches(text):
            files.append({"file": name, "matches": found})
    _write(place / "matches.json", {"public": public, "files": files})
    kinds: dict[str, int] = {}
    for one in public:
        kinds[_text(one["is"])] = kinds.get(_text(one["is"]), 0) + 1
    told: Entry = {"terms": sorted(WIDE), "public texts matched": kinds,
                   "files matched": len(files), "unread": unread}
    print(json.dumps(told, indent=2))
    return 1 if unread else 0


def _proposals(place: Path) -> tuple[list[Entry], str]:
    rows = _rows(_read(place / "proposals.json"))
    for row in rows:
        if not all(_text(row.get(key)) for key in ("kind", "at", "field", "old", "new", "reason")):
            raise Refused("a proposal states no kind, address, field, old text, new text or reason")
    return rows, mark(json.dumps(rows, sort_keys=True))


def show(place: Path) -> int:
    rows, bound = _proposals(place)
    out = [f"# {len(rows)} proposed rewordings", "", f"Mark: `{bound}`", ""]
    for number, row in enumerate(rows, 1):
        old, new = _text(row["old"]).splitlines(), _text(row["new"]).splitlines()
        out += [f"## {number}. {row.get('is', row['kind'])}, {row['field']}", "",
                _text(row.get("url")), "", f"Why: {row['reason']}", "", "```diff",
                *(line for line in difflib.ndiff(old, new) if line[:1] in "+-"), "```", ""]
    place.joinpath("proposals.md").write_text("\n".join(out), encoding="utf-8")
    told: Entry = {"proposals": len(rows), "mark": bound,
                   "read": os.fspath(place / "proposals.md")}
    print(json.dumps(told, indent=2))
    return 0


def agree(place: Path, given: str, said: str) -> int:
    _, bound = _proposals(place)
    if given != bound:
        raise Refused("the proposals are not the ones that mark was printed for")
    if not said.strip():
        raise Refused("the person's own words are part of the record")
    _write(place / "agreed.json", {"mark": bound, "said": said,
                                   "on": datetime.now(timezone.utc).isoformat()})
    print("The yes is recorded.")
    return 0


def _where(repository: str, row: Entry) -> tuple[str, str]:
    kind, at = _text(row["kind"]), _text(row["at"])
    base = f"repos/{repository}"
    if kind == "review":
        change, _, review = at.partition("/")
        return f"{base}/pulls/{change}/reviews/{review}", "PUT"
    folder = {"issue": "issues", "comment": "issues/comments", "review comment": "pulls/comments",
              "release": "releases", "milestone": "milestones"}[kind]
    return f"{base}/{folder}/{at}", "PATCH"


def _key(row: Entry) -> str:
    named: list[object] = [row[each] for each in ("kind", "at", "field", "old", "new")]
    return mark(json.dumps(named))


def apply(host: Host, place: Path, at_most: int = 0,
          now: Callable[[], float] = time.time) -> int:
    rows, bound = _proposals(place)
    record = place / "agreed.json"
    if not record.exists() or _block(_read(record)).get("mark") != bound:
        raise Refused("no recorded yes is bound to these proposals as they stand")
    log = place / "written.json"
    done: list[Entry] = _rows(_read(log)) if log.exists() else []
    finished = {_text(one.get("key")) for one in done}
    skipped: list[str] = []
    wrote = 0
    for row in rows:
        old, new = _text(row["old"]), _text(row["new"])
        key = _key(row)
        if key in finished:
            continue
        if at_most and wrote >= at_most:
            break
        path, method = _where(host.repository, row)
        _pace(host, [_when(one) for one in done], now)
        current = _text(_block(host.call(path)).get(_text(row["field"])))
        if current != new and current != old:
            skipped.append(f"{_text(row.get('url')) or path}: changed since it was read")
            continue
        if current == old:
            host.call(path, method, {_text(row["field"]): new})
            wrote += 1
            done.append({"key": key, "at": now()})
        else:
            done.append({"key": key, "at": 0})
        finished.add(key)
        _write(log, done)
    left = sum(_key(row) not in finished for row in rows)
    told: Entry = {"written": wrote, "left": left, "skipped": skipped}
    print(json.dumps(told, indent=2))
    return 1 if skipped or left else 0


def _when(one: Entry) -> float:
    at = one.get("at")
    return float(at) if isinstance(at, (int, float)) else 0.0


def _pace(host: Host, times: list[float], now: Callable[[], float]) -> None:
    for within, allowed in ((60.0, A_MINUTE), (3600.0, AN_HOUR)):
        at = now()
        recent = sorted(one for one in times if at - one < within)
        if len(recent) >= allowed:
            host.sleep(within - (at - recent[-allowed]) + 1)
    if times and now() - max(times) < APART:
        host.sleep(APART)


class Planted:
    def __init__(self) -> None:
        self.issues: list[Entry] = [
            {"number": n, "title": f"Issue {n}", "body": "a body", "html_url": f"https://h/{n}",
             **({"pull_request": "yes"} if n > 100 else {})} for n in range(1, 131)]
        self.issues[4]["body"] = "It took 9 s in another project."
        self.total = 130
        self.refusals = 1
        self.left = 5000
        self.broken = ""
        self.writes: list[tuple[str, str]] = []
        self.slept: list[float] = []
        self.clock = 1000.0

    def now(self) -> float:
        return self.clock

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.clock += seconds

    def client(self, arguments: list[str], given: str) -> tuple[int, str, str]:
        method, path = arguments[3], arguments[4]
        if self.broken and self.broken in path:
            return 1, "HTTP/2.0 502 Bad Gateway\r\n\r\n", "gh: HTTP 502"
        if path == "rate_limit":
            return self.answer({"resources": {"core": {"remaining": self.left}}})
        if path == "graphql":
            nobody: list[object] = []
            return self.answer({"data": {"repository": {
                "issues": {"totalCount": self.total - 30},
                "pullRequests": {"totalCount": 30, "pageInfo": {"hasNextPage": False},
                                 "nodes": [{"number": 101, "reviews": {"totalCount": 1, "nodes": [
                                     {"databaseId": 7, "url": "https://h/r", "body": "fine"}]}},
                                     {"number": 102, "reviews": {"totalCount": 0,
                                                                 "nodes": nobody}}]}}}})
        if "issues?state=all" in path:
            if path.endswith("page=2") and self.refusals:
                self.refusals -= 1
                return 1, "HTTP/2.0 403 Forbidden\r\nRetry-After: 37\r\n\r\n{}", "gh: HTTP 403"
            page = int(path.rsplit("=", 1)[1])
            return self.answer(self.issues[(page - 1) * PAGE:page * PAGE])
        if "?" in path:
            return self.answer([])
        row = self.issues[int(path.rsplit("/", 1)[1]) - 1]
        if method != "GET":
            sent: object = json.loads(given)
            row.update(_block(sent))
            self.writes.append((path, given))
        return self.answer(row)

    @staticmethod
    def answer(value: object) -> tuple[int, str, str]:
        return 0, "HTTP/2.0 200 OK\r\nServer: h\r\n\r\n" + json.dumps(value), ""


def self_test() -> int:
    failed: list[str] = []

    def check(what: str, held: bool) -> None:
        print(f"  {'ok  ' if held else 'FAIL'} {what}")
        if not held:
            failed.append(what)

    def refused(act: Callable[[], int]) -> str:
        try:
            act()
        except Refused as problem:
            return str(problem)
        return ""

    with tempfile.TemporaryDirectory() as base:
        place = Path(base) / "kept"
        world = Planted()
        host = Host("o/r", world.client, world.sleep)
        code = fetch(host, place)
        kept = _block(_read(place / "texts.json"))
        counts = _block(kept["counts"])
        check("every page of every kind is read", code == 0 and counts == {
            "issue": 100, "pull request": 30, "review": 1})
        check("a refusal is waited out for the time it names", world.slept == [37])
        check("a text telling of another project is matched, and a plain one is not",
              len(matches("It took 9 s in another project.")) == 1 and not matches("a body"))
        world.total = 131
        check("⛔ a list shorter than the host states is unread", fetch(host, place) == 1)
        world.total, world.broken = 130, "pulls/comments"
        check("⛔ a kind the host does not answer for is unread, and named",
              fetch(host, place) == 1
              and "review comment" in json.dumps(_read(place / "texts.json")))
        world.broken, world.left = "", 10
        check("⛔ a short allowance stops it before the first list",
              "are left" in refused(lambda: fetch(host, place)))

        def proposal(number: int, new: str) -> Entry:
            return {"kind": "issue", "at": str(number), "field": "body", "reason": "a figure",
                    "old": world.issues[number - 1]["body"], "new": new}

        proposals = [proposal(5, "It is slow."), proposal(6, "b"), proposal(7, "c")]
        _write(place / "proposals.json", proposals)
        show(place)
        check("⛔ nothing is written without a recorded yes",
              "no recorded yes" in refused(lambda: apply(host, place)) and not world.writes)
        bound = _proposals(place)[1]
        check("⛔ a yes to other proposals is not recorded",
              "not the ones" in refused(lambda: agree(place, "0" * 16, "yes")))
        agree(place, bound, "yes")
        _write(place / "proposals.json", [proposal(5, "Something else."), *proposals[1:]])
        check("⛔ a proposal changed after the yes writes nothing",
              "no recorded yes" in refused(lambda: apply(host, place)) and not world.writes)
        _write(place / "proposals.json", proposals)
        world.issues[5]["body"] = "somebody's later edit"
        world.slept.clear()
        first = apply(host, place, 1, world.now)
        check("it stops where it is told to", first == 1 and len(world.writes) == 1)
        check("⛔ a text changed since it was read is left alone and named",
              apply(host, place, 0, world.now) == 1
              and world.issues[5]["body"] == "somebody's later edit")
        check("and it goes on from where it stopped, each text written once",
              [path[-2:] for path, _ in world.writes] == ["/5", "/7"])
        check("two writes are at least a second apart", world.slept == [APART])
        world.slept.clear()
        _pace(host, [world.clock - 30.0] * A_MINUTE, world.now)
        _pace(host, [world.clock - 1800.0] * AN_HOUR, world.now)
        check("the minute's and the hour's limits are waited for", world.slept == [31, 1801])
    print(f"\n{len(failed)} case(s) failed." if failed else "\nEvery case held.")
    return 1 if failed else 0


class _Asked(argparse.Namespace):
    self_test: bool = False
    command: str = ""
    mark: str = ""
    said: str = ""
    at_most: int = 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="The texts this repository has published.")
    parser.add_argument("--self-test", action="store_true")
    commands = parser.add_subparsers(dest="command")
    for name in ("fetch", "scan", "show"):
        commands.add_parser(name)
    yes = commands.add_parser("agree")
    yes.add_argument("--mark", required=True)
    yes.add_argument("--said", required=True)
    commands.add_parser("apply").add_argument("--at-most", type=int, default=0)
    given = parser.parse_args(argv, namespace=_Asked())
    if given.self_test:
        return self_test()
    common = subprocess.run(["git", "-C", os.fspath(ROOT), "rev-parse", "--path-format=absolute",
                             "--git-common-dir"], capture_output=True, text=True, check=True)
    place = Path(common.stdout.strip()) / PLACE
    command = given.command
    try:
        if command == "scan":
            return scan(place, ROOT)
        if command == "show":
            return show(place)
        if command == "agree":
            return agree(place, given.mark, given.said)
        if command not in ("fetch", "apply"):
            parser.print_help()
            return 2
        manifest = _block(_read(ROOT / "plugins/mjolnir/.claude-plugin/plugin.json"))
        host = Host("/".join(_text(manifest.get("repository")).split("/")[-2:]))
        return (fetch(host, place) if command == "fetch"
                else apply(host, place, given.at_most))
    except (Refused, Unread) as problem:
        print(f"⛔ {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

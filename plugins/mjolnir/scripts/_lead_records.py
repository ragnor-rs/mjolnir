from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import stat
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run_log  # noqa: E402
from _hand_backs import ARMS  # noqa: E402
from _log_store import Record, _block, _list, _text  # noqa: E402

FAILURES, REFUSALS, HANDBACKS = "failures", "refusals", "handbacks"
LENGTH = "length"
GUARDS = (REFUSALS, HANDBACKS)
CITATION = "schema § 14 → No figure and no description of another project leaves its machine"
KEEP_MONTHS = 6
FILE_LIMIT = 4 * 1024 * 1024
NOTE = "note"
NOTE_LONGEST = 4000
MONTH = re.compile(r"^\d{4}-\d{2}\.jsonl$")
VERSION = re.compile(r"^\d+\.\d+\.\d+(?:-[a-z0-9.]+)?(?:\+[0-9a-f]{8})?$")
FIGURES = ("figure", "before", "calls", "calls_before", "hits", "judged", "wrong", "no_issue")
STATED = ("kind", "name", "reason", "versions")
KINDS = (*GUARDS, FAILURES, LENGTH, NOTE)


class Refused(Exception):
    pass


class Unread(Exception):
    pass


def shipped(name: str) -> bool:
    words = name.split(" ")
    hooks = {" ".join((script, *given)) for _event, script, given
             in run_log.registered(run_log.CARRIER)}
    if name in hooks:
        return True
    path = HERE / words[0]
    return (words[0] == os.path.basename(words[0]) and words[0].endswith(".py") and path.is_file()
            and run_log._script_name(os.fspath(path), words[1:]) == name)


def _named(kind: str, name: str) -> bool:
    if kind == HANDBACKS:
        return name in ARMS
    if kind == NOTE:
        return not name or shipped(name)
    return kind in KINDS and shipped(name)


def _ruled(reason: str) -> bool:
    headings, numbers = run_log._headings()
    return (not reason or reason == run_log.UNNAMED or reason in headings
            or (reason.startswith("§ ") and reason[2:] in numbers))


def entry(one: Mapping[str, object]) -> Record:
    kind, name, reason = (_text(one.get(each)) for each in ("kind", "name", "reason"))
    versions = [_text(each) for each in _list(one.get("versions"))]
    if (not _named(kind, name) or not _ruled(reason) or not versions
            or not all(map(VERSION.match, versions))):
        raise Refused("the finding carries a name, a reason or a version Mjolnir does not ship, so "
                      "it is not kept")
    kept: Record = {"kind": kind, "name": name, "reason": reason, "versions": versions}
    for each in FIGURES:
        value = one.get(each)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise Refused(f"the finding's `{each}` is no number, so it is not kept")
        kept[each] = value
    if kind == NOTE:
        said = _text(one.get(NOTE))
        if not said.strip() or len(said) > NOTE_LONGEST:
            raise Refused(f"a note holds 1 to {NOTE_LONGEST} characters of the person's own words")
        kept[NOTE] = said
    return kept


def _checked(loaded: object) -> Record:
    one = _block(loaded)
    if not one or set(one) - {*STATED, *FIGURES, NOTE}:
        raise Refused("a field the file does not take")
    if (NOTE in one) != (one.get("kind") == NOTE):
        raise Refused("a note where none belongs")
    return entry(one)


def _foreign(loaded: object) -> Record:
    one = _block(loaded)
    versions = [_text(each) for each in _list(one.get("versions"))]
    if (set(one) - {*STATED, *FIGURES} or one.get("kind") not in KINDS or not versions
            or not all(map(VERSION.match, versions)) or run_log.version() in versions):
        return {}
    try:
        return entry({**one, "kind": LENGTH, "name": "leads.py",
                      "reason": ""})
    except Refused:
        return {}


def lead_id(one: Mapping[str, object]) -> str:
    key = "|".join(_text(one.get(each)) for each in ("kind", "name", "reason", NOTE))
    return f"lead-{hashlib.sha256(key.encode('utf-8')).hexdigest()[:8]}"


@dataclass
class Reading:
    leads: list[Record] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)
    foreign: list[Record] = field(default_factory=list)


def place() -> Path:
    stated = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
    base = Path(stated).expanduser() if stated else Path.home() / ".claude"
    return base / "mjolnir" / "leads"


def _owner() -> int:
    return os.getuid()


def _fault(found: os.stat_result, directory: bool) -> str:
    what = "the private file's directory" if directory else "the private file"
    if stat.S_ISLNK(found.st_mode):
        return f"{what} is a symbolic link"
    if directory != stat.S_ISDIR(found.st_mode) or not (
            directory or stat.S_ISREG(found.st_mode)):
        return f"{what} is of another kind"
    if found.st_uid != _owner():
        return f"{what} belongs to another user"
    if found.st_mode & 0o077:
        return f"{what} is open to other users"
    return ""


def _in_a_repository(where: Path) -> bool:
    here = Path(os.path.realpath(where))
    return any(os.path.lexists(one / ".git") for one in (here, *here.parents))


def _place_fault(where: Path) -> str:
    if _in_a_repository(where):
        return "the private file's place is inside a repository"
    return _fault(os.lstat(where), True)


def _opened(path: Path, flags: int) -> int:
    handle = os.open(path, flags | os.O_NOFOLLOW, 0o600)
    fault = _fault(os.fstat(handle), False)
    if fault:
        os.close(handle)
        raise Unread(fault)
    return handle


def _months(where: Path) -> tuple[list[Path], list[Path]]:
    now = run_log._now()
    first = now.year * 12 + now.month - KEEP_MONTHS
    held: tuple[list[Path], list[Path]] = ([], [])
    for one in sorted(where.iterdir()):
        if MONTH.match(one.name):
            held[int(one.name[:4]) * 12 + int(one.name[5:7]) <= first].append(one)
    return held


def _lines(path: Path) -> list[str]:
    try:
        handle = _opened(path, os.O_RDONLY)
    except Unread:
        raise
    except OSError as error:
        raise Unread("the private file is a symbolic link" if path.is_symlink()
                     else f"the private file does not open ({type(error).__name__})") from None
    with os.fdopen(handle, "rb") as held:
        data = held.read(FILE_LIMIT + 1)
    if len(data) > FILE_LIMIT:
        raise Unread("the private file is longer than this reads")
    try:
        return data.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        raise Unread("the private file is damaged") from None


def read() -> Reading:
    where, found = place(), Reading()
    try:
        os.lstat(where)
    except (FileNotFoundError, NotADirectoryError):
        return found
    except OSError as error:
        return Reading(unread=[f"the private file's directory does not read "
                               f"({type(error).__name__})"])
    try:
        fault = _place_fault(where)
        if fault:
            return Reading(unread=[fault])
        months, _expired = _months(where)
    except OSError as error:
        return Reading(unread=[f"the private file's directory does not read "
                               f"({type(error).__name__})"])
    for path in months:
        try:
            lines = _lines(path)
        except Unread as why:
            found.unread.append(str(why))
            continue
        broken = 0
        for line in lines:
            if not line.strip():
                continue
            try:
                loaded: object = json.loads(line)
            except ValueError:
                broken += 1
                continue
            try:
                found.leads.append(_checked(loaded))
            except Refused:
                foreign = _foreign(loaded)
                if foreign:
                    found.foreign.append(foreign)
                else:
                    broken += 1
        if broken:
            found.unread.append(f"the private file is damaged: {broken} of its entries do not read")
    return found


@dataclass
class Lead:
    id: str
    kind: str
    name: str
    reason: str
    versions: list[str]
    entries: list[Record]


def joined(leads: Sequence[Record]) -> dict[str, Lead]:
    found: dict[str, Lead] = {}
    for one in leads:
        name = lead_id(one)
        held = found.setdefault(name, Lead(name, _text(one["kind"]), _text(one["name"]),
                                           _text(one["reason"]), [], []))
        held.entries.append(one)
        held.versions = sorted({*held.versions, *(_text(each) for each in _list(one["versions"]))})
    return found


_NUMBER = re.compile(r"(?<![\w.#])(?:\d+(?:[,\u00a0\u202f_' ]\d{3}(?!\d))*(?:\.\d+)?|\.\d+)"
                     r"(?![\w]*\.\d)")
LONGEST_NUMBER = 20
_SCALES = tuple(map(Decimal, ("1", "100", "0.01", "1000", "0.001")))
_FLAT = re.compile(r"[,\u00a0\u202f_' ]")


def _significant(number: str) -> int:
    whole, _, part = number.partition(".")
    digits = (whole + part).lstrip("0")
    return len(digits if part else digits.rstrip("0"))


def _distinct(number: str) -> bool:
    significant = _significant(number)
    return significant >= 3 or (significant == 2 and len(number.partition(".")[0]) >= 4)


def _numbers(text: str) -> set[str]:
    found: set[str] = set()
    for one in _NUMBER.finditer(text):
        whole = one.group(0)
        for number in {_FLAT.sub("", whole), *_FLAT.split(whole)}:
            if _distinct(number):
                found.add(number)
    return found


def _rounded(value: Decimal, like: str) -> Decimal:
    whole, _, part = like.partition(".")
    round_tens = not part and _significant(like) >= 3
    zeros = len(whole) - len(whole.rstrip("0")) if round_tens else 0
    places = Decimal(1).scaleb(zeros - len(part))
    return value.quantize(places, rounding=ROUND_HALF_UP)


def _is_a_form_of(number: str, figure: Decimal) -> bool:
    stated = Decimal(number)
    if len(number) > LONGEST_NUMBER:
        return any(figure * scale == stated for scale in _SCALES)
    return any(_rounded(figure * scale, number) == stated for scale in _SCALES
               if figure * scale < Decimal(10) ** 15)


def figures_of(one: Record) -> list[Decimal]:
    found = [Decimal(repr(one[each])) for each in FIGURES if each in one]
    found += [Decimal(number) for number in sorted(_numbers(_text(one.get(NOTE))))]
    return [each for each in found if each.is_finite() and each > 0]


def _escape(one: re.Match[str]) -> str:
    return chr(int(run_log._group(one, 1), 16))


def _decoded(text: str) -> str:
    import base64  # noqa: PLC0415
    import binascii  # noqa: PLC0415
    import html  # noqa: PLC0415
    from urllib.parse import unquote  # noqa: PLC0415

    forms = [text]
    for other in (html.unescape(text), unquote(text),
                  re.sub(r"\\u([0-9a-fA-F]{4})", _escape, text)):
        if other != text:
            forms.append(other)
    for one in re.finditer(r"(?<![\w+/=-])[\w+/-]{6,}={0,2}(?![\w+/=-])", text):
        coded = one.group(0).replace("-", "+").replace("_", "/")
        with contextlib.suppress(ValueError, binascii.Error):
            said = base64.b64decode(coded + "=" * (-len(coded) % 4), validate=True)
            forms.append(said.decode("utf-8"))
    return "\n".join(forms)


def _names(lead: Lead) -> re.Pattern[str]:
    word = lead.name.split(" ", 1)[0]
    if not word:
        stems = "|".join(sorted({re.escape(one.stem) for one in HERE.glob("[a-z]*.py")}))
        return re.compile(r"mjolnir|(?<![\w.-])[a-z_]+\.py(?![\w-])"
                          rf"|(?<![\w-])(?:{stems}|hook|guard|script|skill)s?(?![\w-])",
                          re.IGNORECASE)
    if lead.kind == HANDBACKS:
        return re.compile(rf"(?<![\w-]){re.escape(lead.name)}(?![\w-])", re.IGNORECASE)
    stem = re.escape(word[:-len(".py")])
    given = "|".join([r"(?:script|hook|guard|check)\b", *(
        rf"{re.escape(one)}(?![\w-])" for one in lead.name.split(" ", 1)[1:])])
    return re.compile(rf"(?<![\w-]){stem}(?:\.py(?![\w-])|`|\s+(?:{given}))", re.IGNORECASE)


@dataclass
class Held:
    names: list[str] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)


def _carried(lead: Lead, text: str) -> bool:
    if not _names(lead).search(text):
        return False
    numbers = _numbers(text)
    return any(_is_a_form_of(number, figure) for number in numbers
               for one in lead.entries for figure in figures_of(one))


def _called(lead: Lead) -> str:
    if lead.name:
        return f"`{lead.name}`"
    return "a fault the person described" if lead.kind == NOTE else "a fault another version kept"


def held(texts: Sequence[str], reading: Reading | None = None) -> Held:
    found = reading if reading is not None else read()
    answer = Held(unread=list(found.unread))
    leads = list(joined(found.leads).values())
    if found.foreign:
        leads.append(Lead("", LENGTH, "", "", [], found.foreign))
    if not leads:
        return answer
    for text in texts:
        whole = _decoded(text)
        for lead in leads:
            if _called(lead) not in answer.names and _carried(lead, whole):
                answer.names.append(_called(lead))
    return answer


def refusal(found: Held, mjolnir: bool) -> str:
    if found.names:
        return (f"The text names {' and '.join(found.names)} beside a figure kept privately from "
                f"another project, and no figure is printed here ({CITATION}). Take the figure "
                "out: an issue carries what a case of invented values showed in Mjolnir's own "
                "repository, and that repository's own figures.")
    if found.unread and mjolnir:
        return (f"What another project's review kept privately could not be read: "
                f"{'; '.join(sorted(set(found.unread)))}. ⛔ A text for Mjolnir's own tracker is "
                f"refused until it reads, because what it might carry is not known ({CITATION}). "
                f"The file's directory is `{_shown_place()}`.")
    return ""


def _shown_place() -> str:
    where = os.fspath(place())
    home = os.path.expanduser("~")
    return "~" + where[len(home):] if where.startswith(home + os.sep) else where

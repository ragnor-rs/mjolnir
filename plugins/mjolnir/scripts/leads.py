#!/usr/bin/env python3
"""Keep a fault of Mjolnir's that showed in another project, privately, as a lead to reproduce.

The rule is `schema.md § 14 → No figure and no description of another project leaves its machine`,
cited and not restated. A lead is kept in one private file of this user, outside every repository.

Usage:
    leads.py note --text WORDS [--name SCRIPT]
                                       keep what the person typed about a fault, as a lead
    leads.py list [--root DIR]         the open leads, by name, reason and version, never a figure
    leads.py figures --lead ID         a lead's figures and note, in the person's own terminal only
    leads.py reproduce --lead ID --case FILE [--root DIR]
                                       run a case of invented values in Mjolnir's checkout
    leads.py offer --lead ID --file TEXT [--root DIR]
                                       the question carrying the whole text of the issue
    leads.py --self-test

Exit status: 0 done, 1 refused, 2 the call was not one of the above, 3 there is no open lead or the
case did not show the fault, 4 something is unread and is named.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import TextIO

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _retro_readings as readings  # noqa: E402
import run_log  # noqa: E402
import stop_log  # noqa: E402
from run_log import Record, _block, _list, _text  # noqa: E402

CARRIER_CLASS = "utility"

CITATION = "schema § 14 → No figure and no description of another project leaves its machine"
DONE, REFUSED, NOTHING, UNREAD = 0, 1, 3, 4
KEEP_MONTHS = 6
LOCK_SECONDS = 2.0
FILE_LIMIT = 4 * 1024 * 1024
NOTE = "note"
NOTE_LONGEST = 4000
MONTH = re.compile(r"^\d{4}-\d{2}\.jsonl$")
VERSION = re.compile(r"^\d+\.\d+\.\d+(?:-[a-z0-9.]+)?(?:\+[0-9a-f]{8})?$")
FIGURES = ("figure", "before", "calls", "calls_before", "hits", "judged", "wrong", "no_issue")
STATED = ("kind", "name", "reason", "versions")
KINDS = (*readings.GUARDS, readings.FAILURES, readings.LENGTH, NOTE)
SESSION_MARKS = ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID")
REPRODUCED, NOT_SHOWN, NOT_RUN = "reproduced", "not reproduced", "could not run"
CASE_SECONDS = 60
RECORD = "leads.json"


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
    if kind == readings.HANDBACKS:
        return name in stop_log.ARMS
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
        return entry({**one, "kind": readings.LENGTH, "name": "leads.py",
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


@contextlib.contextmanager
def _locked(path: Path) -> Iterator[None]:
    import fcntl  # noqa: PLC0415 -- a platform without it keeps no lead

    handle = _opened(path, os.O_CREAT | os.O_RDWR)
    try:
        deadline = time.monotonic() + LOCK_SECONDS
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise Unread("another session is writing the private file") from None
                time.sleep(0.02)
        yield
    finally:
        os.close(handle)


def keep(one: Mapping[str, object]) -> str:
    held, where = entry(one), place()
    if _in_a_repository(where):
        raise Unread("the private file's place is inside a repository, so nothing is written")
    try:
        where.mkdir(mode=0o700, parents=True, exist_ok=True)
        fault = _place_fault(where)
        if fault:
            raise Unread(fault)
        with _locked(where / ".lock"):
            month = f"{run_log._now():%Y-%m}.jsonl"
            for old in _months(where)[1]:
                old.unlink()
            handle = _opened(where / month, os.O_APPEND | os.O_CREAT | os.O_RDWR)
            try:
                size = os.fstat(handle).st_size
                torn = size > 0 and os.pread(handle, 1, size - 1) != b"\n"
                os.write(handle, (("\n" if torn else "") + json.dumps(held, sort_keys=True)
                                  + "\n").encode("utf-8"))
            finally:
                os.close(handle)
    except OSError as error:
        raise Unread(f"the private file could not be written ({type(error).__name__})") from None
    return lead_id(held)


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
    if lead.kind == readings.HANDBACKS:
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
        leads.append(Lead("", readings.LENGTH, "", "", [], found.foreign))
    if not leads:
        return answer
    for text in texts:
        whole = _decoded(text)
        for lead in leads:
            if _called(lead) not in answer.names and _carried(lead, whole):
                answer.names.append(_called(lead))
    return answer


def blocks(added: str) -> list[str]:
    found: list[str] = []
    parts: list[str] = re.split(r"\n\s*\n", added)
    for one in parts:
        rows = one.splitlines()
        found += [row for row in rows if row.lstrip().startswith("|")]
        rest = "\n".join(row for row in rows if not row.lstrip().startswith("|"))
        if rest.strip():
            found.append(rest)
    return found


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


def _command(*words: str) -> str:
    return " ".join(("python3", f'"{HERE / "leads.py"}"', *words))


def figures(name: str) -> int:
    in_session = any(bool(os.environ.get(each)) for each in SESSION_MARKS)
    out: TextIO = sys.stdout
    if in_session or not out.isatty():
        raise Refused("a lead's figures and note are shown to a person, never to a session or into "
                      f"a file ({CITATION}). In a terminal of your own: "
                      + _command("figures", "--lead", name))
    lead = _found(name)
    for one in lead.entries:
        shown: Record = {"name": lead.name, "reason": lead.reason, "versions": one["versions"]}
        shown.update({key: value for key, value in one.items() if key not in STATED})
        print(json.dumps(shown, indent=2, ensure_ascii=False))
    return DONE


def note(text: str, name: str) -> tuple[Record, int]:
    import found_work  # noqa: PLC0415

    session = os.environ.get("CLAUDE_CODE_SESSION_ID", "").strip()
    records = found_work.read_transcript(
        found_work.transcript_of(session)) if session else None
    if records is None:
        raise Refused("what the person typed in this session could not be read, and only their own "
                      "words are kept as a note")
    if not found_work.stands_in(text, found_work.typed_prompts(records)):
        raise Refused("the words passed as `--text` stand in no prompt the person typed in this "
                      "session, and only their own words are kept as a note")
    kept = keep({"kind": NOTE, "name": name, "reason": "", "versions": [run_log.version()],
                 NOTE: text})
    return {"lead": kept, "kept": "privately on this machine. Nothing is filed or sent. A session "
            "opened on Mjolnir's own repository reproduces it and files it"}, DONE


def _own(root: str) -> tuple[Path, Path]:
    here = Path(os.path.realpath(root))
    top = next((one for one in (here, *here.parents) if (one / ".git").exists()), None)
    places = run_log.git_directories(top) if top is not None else None
    if top is None or places is None or not run_log.own_repository(top):
        raise Refused("a lead is reproduced and filed from Mjolnir's own repository only")
    return top, places[1] / "mjolnir" / "records" / "retro"


def _recorded(where: Path) -> Record:
    try:
        loaded: object = json.loads((where / RECORD).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise Unread(f"what was reproduced here is unread ({type(error).__name__})") from None
    if not isinstance(loaded, dict):
        raise Unread("what was reproduced here is unread")
    return _block(loaded)


def _write(where: Path, name: str, **more: object) -> None:
    where.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _locked(where / ".leads.lock"):
        whole = _recorded(where)
        whole[name] = {**_block(whole.get(name)), **more}
        run_log._replace(where / RECORD, whole)


def _answered(lead: Lead, record: Record) -> bool:
    return bool(record.get("decision")) and set(lead.versions) <= {
        _text(one) for one in _list(record.get("versions"))}


def open_leads(where: Path) -> tuple[list[Lead], Record, list[str]]:
    found = read()
    unread = sorted(set(found.unread))
    if found.foreign:
        unread.append(f"{len(found.foreign)} of the leads were kept by another version and name "
                      "what this one does not ship, so they are not shown")
    try:
        recorded = _recorded(where)
    except Unread as why:
        recorded = {}
        unread.append(str(why))
    leads = [one for one in joined(found.leads).values()
             if not _answered(one, _block(recorded.get(one.id)))]
    return leads, recorded, unread


def shown(lead: Lead, recorded: Record) -> Record:
    said: Record = {"lead": lead.id, "name": lead.name or "none stated", "reason": lead.reason,
                    "versions": list(lead.versions),
                    "reproduction": _text(_block(recorded.get(lead.id)).get("outcome"))
                    or "not tried"}
    said["figures"] = ("A note is kept, not shown here. " if lead.kind == NOTE
                       else "Figures are kept, not shown here. ") + (
        "In a terminal of your own: " + _command("figures", "--lead", lead.id))
    return said


def _found(name: str) -> Lead:
    reading = read()
    lead = joined(reading.leads).get(name)
    if lead is None:
        raise Refused("no lead carries that id" + (
            f". Unread: {'; '.join(sorted(set(reading.unread)))}" if reading.unread else ""))
    return lead


def _case(path: str) -> tuple[Record, str]:
    text = Path(path).read_text(encoding="utf-8")
    try:
        loaded: object = json.loads(text)
    except ValueError:
        raise Refused("the case is no JSON") from None
    case = _block(loaded)
    fault = _block(case.get("fault"))
    says, ends = fault.get("says", []), fault.get("exit", 0)
    if (not isinstance(says, list) or not all(isinstance(one, str) and one.strip() for one in says)
            or isinstance(ends, bool) or not isinstance(ends, int)):
        raise Refused("a case's `says` is a list of words the output holds, and its `exit` a "
                      "number")
    if (set(case) - {"script", "arguments", "input", "files", "repository", "fault"}
            or not _text(case.get("script")) or set(fault) - {"exit", "says"}
            or not (says or "exit" in fault)):
        raise Refused("a case is `script`, `arguments`, `input`, `files`, `repository` and `fault`, "
                      "whose `exit` or `says` states what the fault looks like")
    return case, text


def _planted(case: Record, where: Path) -> None:
    for name, content in _block(case.get("files")).items():
        path = where / name
        if os.path.isabs(name) or not Path(os.path.realpath(path)).is_relative_to(
                os.path.realpath(where)):
            raise Refused("a file of the case stands outside its directory")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_text(content), encoding="utf-8")
    if case.get("repository") is True:
        subprocess.run(["git", "init", "-q", "-b", "main", os.fspath(where)], check=True)


def _ran(case: Record, script: Path) -> str:
    fault = _block(case.get("fault"))
    with tempfile.TemporaryDirectory(prefix="lead-") as raw:
        where = Path(raw) / "case"
        where.mkdir()
        _planted(case, where)
        env = {"PATH": os.environ.get("PATH", ""), "HOME": raw, "TMPDIR": raw,
               "CLAUDE_CONFIG_DIR": os.path.join(raw, "store"), run_log.SUITE: "1"}
        try:
            done = subprocess.run(
                [sys.executable, os.fspath(script), *map(_text, _list(case.get("arguments")))],
                input=_text(case.get("input")), capture_output=True, text=True, env=env,
                cwd=where, timeout=CASE_SECONDS, check=False)
        except (OSError, subprocess.SubprocessError):
            return NOT_RUN
    said = done.stdout + done.stderr
    if "Traceback (most recent call last)" in said and not any(
            "Traceback" in _text(one) for one in _list(fault.get("says"))):
        return NOT_RUN
    shows = all(_text(one) in said for one in _list(fault.get("says")))
    return REPRODUCED if shows and fault.get("exit") in (None, done.returncode) else NOT_SHOWN


def reproduce(name: str, path: str, root: str) -> tuple[Record, int]:
    top, where = _own(root)
    lead = _found(name)
    case, text = _case(path)
    script = _text(case["script"])
    source = top / "plugins" / "mjolnir" / "scripts" / script
    if script != os.path.basename(script) or not source.is_file():
        raise Refused("the case names no script of this checkout")
    if lead.name.endswith(".py") or ".py " in lead.name:
        if script != lead.name.split(" ", 1)[0]:
            raise Refused("the case runs another script than the lead names")
    strange = held([f"{lead.name}\n{script}\n{text}"])
    why = refusal(strange, True)
    if why:
        raise Refused(f"the case is not one of invented values. {why}")
    outcome = _ran(case, source)
    _write(where, name, outcome=outcome, case=hashlib.sha256(text.encode("utf-8")).hexdigest(),
           commit=run_log._commit(top), at=run_log._stamp(run_log._now()), offered="")
    return {"lead": name, "outcome": outcome}, DONE if outcome == REPRODUCED else NOTHING


TELLS = re.compile(
    r"\b(?:another|other|adopting|adopter'?s?|different|someone else's|client'?s?)\s+"
    r"(?:projects?|repositor(?:y|ies)|codebases?|clones?)\b|\badopters?\b|\belsewhere\b"
    r"|\blead-[0-9a-f]{8}\b|\b(?:private|kept)\s+leads?\b", re.IGNORECASE)


def _is_reproduced(name: str, where: Path) -> Record:
    try:
        record = _block(_recorded(where).get(name))
    except Unread as why:
        raise Refused(f"{why}, so the lead is not filed") from None
    if record.get("outcome") != REPRODUCED:
        said = _text(record.get("outcome")) or "not tried"
        raise Refused(f"the lead has no recorded reproduction ({said}), so it is not filed and "
                      f"stays private ({CITATION})")
    return record


def _split(text: str) -> tuple[str, str]:
    title, _, body = text.strip().partition("\n")
    if not title.strip() or not body.strip():
        raise Refused("the text is a title on its first line and the issue's body below it")
    return title.strip(), body.strip()


def offer(name: str, path: str, root: str) -> tuple[Record, int]:
    _top, where = _own(root)
    lead = _found(name)
    _is_reproduced(name, where)
    title, body = _split(Path(path).read_text(encoding="utf-8"))
    whole = f"{title}\n\n{body}"
    why = refusal(held([f"{lead.name}\n{whole}"]), True)
    if why:
        raise Refused(why)
    if TELLS.search(whole):
        raise Refused("the text says where the fault was met. An issue states what the case showed "
                      f"in Mjolnir's own repository, and nothing about another project ({CITATION})")
    _write(where, name, offered=hashlib.sha256(whole.encode("utf-8")).hexdigest(), title=title,
           text=body)
    options: list[object] = [
        {"label": "File it", "description": "This text is filed as an issue in Mjolnir's public "
         "tracker."},
        {"label": "Keep it private", "description": "Nothing is filed, and it is not asked again."}]
    asked: Record = {"header": "Lead", "question": f"File this issue in Mjolnir's public tracker?"
                     f"\n\n{whole}", "options": options, "multiSelect": False}
    return {"lead": name, "question": asked}, DONE


def answer(name: str, accepted: bool, root: str) -> tuple[Record, int]:
    top, where = _own(root)
    lead = _found(name)
    said: Record = {"finding": name, "decision": "accepted" if accepted else "declined"}
    if accepted:
        record = _is_reproduced(name, where)
        title, body = _text(record.get("title")), _text(record.get("text"))
        digest = hashlib.sha256(f"{title}\n\n{body}".encode("utf-8")).hexdigest()
        if not title or record.get("offered") != digest:
            raise Refused("the issue's text was not shown to the person as it stands: "
                          "`leads.py offer` prints the question that shows it")
        said.update({"file at": os.fspath(top), "title": title, "text": body})
    else:
        _write(where, name, decision="declined", versions=lead.versions)
    return said, DONE


def filed(name: str, item: str, root: str) -> tuple[Record, int]:
    _top, where = _own(root)
    lead = _found(name)
    _is_reproduced(name, where)
    _write(where, name, decision="filed" if item else "nowhere", item=item, versions=lead.versions)
    return {"finding": name, "item": item or None}, DONE


class _Asked(argparse.Namespace):
    self_test: bool = False
    command: str | None = None
    root: str = "."
    lead: str = ""
    file: str = ""
    case: str = ""
    text: str = ""
    name: str = ""


def _parsed(argv: Sequence[str]) -> tuple[argparse.ArgumentParser, _Asked]:
    parser = argparse.ArgumentParser(prog="leads.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true")
    commands = parser.add_subparsers(dest="command")
    for name in ("note", "list", "figures", "reproduce", "offer"):
        one = commands.add_parser(name)
        if name == "note":
            one.add_argument("--text", required=True)
            one.add_argument("--name", default="")
        elif name != "list":
            one.add_argument("--lead", required=True)
        if name in ("list", "reproduce", "offer"):
            one.add_argument("--root", default=".")
        if name == "reproduce":
            one.add_argument("--case", required=True)
        if name == "offer":
            one.add_argument("--file", required=True)
    return parser, parser.parse_args(argv, namespace=_Asked())


def _listed(root: str) -> tuple[Record, int]:
    leads, recorded, unread = open_leads(_own(root)[1])
    said: Record = {}
    if leads:
        said["leads"] = [shown(one, recorded) for one in leads]
    if unread:
        said["unread"] = unread
    return said, DONE if leads else UNREAD if unread else NOTHING


def main(argv: Sequence[str]) -> int:
    parser, asked = _parsed(argv)
    if asked.self_test:
        import _leads_suite  # noqa: PLC0415 -- its plants load on no other path

        return _leads_suite.self_test()
    try:
        if asked.command == "figures":
            return figures(asked.lead)
        if asked.command == "note":
            said, code = note(asked.text, asked.name)
        elif asked.command == "list":
            said, code = _listed(asked.root)
        elif asked.command == "reproduce":
            said, code = reproduce(asked.lead, asked.case, asked.root)
        elif asked.command == "offer":
            said, code = offer(asked.lead, asked.file, asked.root)
        else:
            parser.error("name one of the commands")
    except Refused as why:
        print(f"refused: {why}", file=sys.stderr)
        return REFUSED
    except (Unread, OSError) as why:
        said, code = {"unread": [str(why) if isinstance(why, Unread) else type(why).__name__]}, UNREAD
    print(json.dumps(said, indent=2, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))

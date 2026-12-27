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
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import TextIO

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run_log  # noqa: E402
from _log_store import Record, _block, _list, _text  # noqa: E402
from _lead_records import (  # noqa: E402
    CITATION, Held as Held, Lead, NOTE, Reading as Reading, Refused as Refused, STATED,
    Unread as Unread, _in_a_repository, _months, _opened, _owner as _owner, _place_fault,
    entry as entry, figures_of as figures_of, held as held, joined, lead_id as lead_id, place,
    read as read, refusal as refusal,
)

CARRIER_CLASS = "utility"


DONE, REFUSED, NOTHING, UNREAD = 0, 1, 3, 4
LOCK_SECONDS = 2.0
SESSION_MARKS = ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID")
REPRODUCED, NOT_SHOWN, NOT_RUN = "reproduced", "not reproduced", "could not run"
CASE_SECONDS = 60
RECORD = "leads.json"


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

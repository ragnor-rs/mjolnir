#!/usr/bin/env python3
"""Hold the filing role's verdict on whether a request fits the project's design.

The rule is `plugins/mjolnir/config/schema.md § 52`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never reads the design or the code.** Whether a request fits is
a reading only the role can take. What is here is the part a carrier can hold:
whether the step runs, which files its sources resolve to, whether a verdict
cites something real or well formed where it turns a request down or reshapes
it, and what the role does next.

⛔ **It performs nothing.** No item is filed, closed, reopened or rewritten from
here, and a verdict that records an act is refused.

Usage:
    fit.py decide                  whether the step runs, and the files its
                                   sources resolve to (exit 3 where it does not)
    fit.py check --file F          read a verdict, refuse a shape § 52 refuses,
                                   and print what the role does and asks
    fit.py form                    the verdict's format and fields
    fit.py --self-test             plant each refused shape and assert the refusal

Exit status: 0 the answer was produced, 1 the verdict or a source was refused,
2 the configuration or the file could not be read, 3 the step does not run.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser

PROCEED, RESHAPE, REJECT = "proceed", "reshape", "reject"
VERDICTS = (PROCEED, RESHAPE, REJECT)
FILE, ASK = "file", "ask"
AT_FILING = "at_filing"
CORPUS_READ = "read"
QUESTION_OPTIONS = ["file as asked", "file reshaped", "do not file"]

# The verdict's form. ⛔ Each field's meaning is § 52's; what is written here is
# only the spelling a role writes and this module reads.
FORM = {
    "request": "the request judged, in one line",
    "read": "every design source and code path read, repository-relative",
    "verdict": "proceed | reshape | reject",
    "cites": "a list of one-key mappings: {path | section | ruling | item: value}",
    "change": "reshape only: the request as it would read after the change",
    "conflicts_with": "reject only: the source the request conflicts with",
    "would_change": "reject only: the decision that would have to change to admit it",
}
REQUIRED = ("request", "read", "verdict")
OWED = {
    PROCEED: (),
    RESHAPE: ("change",),
    REJECT: ("conflicts_with", "would_change"),
}
CITE_KINDS = ("path", "section", "ruling", "item")
SECTION_SHAPE = re.compile(r"^(§ ?\d+(\.\d+)?|[^\s#]+#\S+)$")
RULING_SHAPE = re.compile(r"^\S(.*\S)?$")
ITEM_SHAPE = re.compile(r"^(#\d+|https?://\S+)$")
LINE_SUFFIX = re.compile(r"^(.*?):(\d+)(?:-(\d+))?$")


class FitError(Exception):
    """A verdict or a source § 52 refuses, named so the role can fix it."""


# --- where the step runs ----------------------------------------------------


def decide(resolved: reader.Config, root: str) -> reader.Block:
    """Whether the step runs, and the files each source resolves to."""
    runs = resolved.get(reader.FIT_CHECK_RUNS) == AT_FILING
    corpus = resolved.get(reader.FIT_CHECK_CORPUS) == CORPUS_READ
    if not runs:
        return {
            "runs": False,
            "sources": [],
            "corpus": False,
            "reason": "`fit_check.runs` is `never`, so the filing role runs no fit step "
            "and its reply mentions none (§ 52).",
        }
    resolved_sources: list[reader.Block] = []
    for pattern in reader.as_texts(resolved.get(reader.FIT_CHECK_SOURCES) or []):
        matched = sorted(
            os.path.relpath(path, root)
            for path in glob.glob(os.path.join(root, pattern), recursive=True)
            if os.path.isfile(path)
        )
        if not matched:
            raise FitError(
                f"the source `{pattern}` matches no file under {root}, so the step would "
                "read nothing for it (§ 52). Correct the glob or take it out."
            )
        resolved_sources.append({"glob": pattern, "files": [*matched]})
    return {
        "runs": True,
        "sources": [*resolved_sources],
        "corpus": corpus,
        "reason": "`fit_check.runs` is `at_filing`, so the filing role judges each request "
        "against these sources"
        + (" and the corpus copy § 39 resolved" if corpus else "")
        + " and the code before anything is written (§ 52).",
    }


# --- the verdict ------------------------------------------------------------


def _check_path(root: str, value: str) -> str:
    path, first, last = value, None, None
    match = LINE_SUFFIX.match(value)
    if match:
        path, first = match.group(1), int(match.group(2))
        last = int(match.group(3)) if match.group(3) else None
    if os.path.isabs(path) or os.path.normpath(path).split(os.sep)[0] == "..":
        raise FitError(f"the path `{value}` is not inside the tree; it is repository-relative (§ 52).")
    full = os.path.join(root, path)
    if not os.path.exists(full):
        raise FitError(f"the path `{path}` does not exist in the tree, so it names nothing (§ 52).")
    if first is not None:
        if not os.path.isfile(full):
            raise FitError(f"`{value}` names a line in `{path}`, which is not a file (§ 52).")
        with open(full, encoding="utf-8", errors="replace") as handle:
            count = sum(1 for _ in handle)
        top = last if last is not None else first
        if first < 1 or top < first or top > count:
            raise FitError(f"`{value}` names lines `{path}` does not have; it has {count} (§ 52).")
    return f"path {value}"


def _check_cite(root: str, where: str, cite: reader.Value) -> str:
    if not isinstance(cite, dict) or len(cite) != 1 or next(iter(cite)) not in CITE_KINDS:
        raise FitError(
            f"{where} is {cite!r}; a citation is one of {' | '.join(CITE_KINDS)}, written as a "
            "one-key mapping (§ 52)."
        )
    kind, value = next(iter(cite.items()))
    if not isinstance(value, str) or not value.strip():
        raise FitError(f"{where} names an empty {kind} (§ 52).")
    if kind == "path":
        return _check_path(root, value)
    shape = {"section": SECTION_SHAPE, "ruling": RULING_SHAPE, "item": ITEM_SHAPE}[kind]
    if not shape.match(value):
        forms = {
            "section": "`§ <number>` or `<path>#<heading>`",
            "ruling": "the identifier its record gives it",
            "item": "`#<number>` or an address",
        }
        raise FitError(f"{where}: the {kind} `{value}` is not {forms[kind]} (§ 52).")
    return f"{kind} {value}"


def check(verdict: reader.Value, root: str) -> reader.Block:
    """Refuse a shape § 52 refuses; otherwise what the role does and asks."""
    if not isinstance(verdict, dict):
        raise FitError("the verdict is not a mapping of the form's fields (§ 52).")
    if "performed" in verdict:
        raise FitError(
            "the verdict records an act it performed; the step files, closes, reopens and "
            "rewrites nothing (§ 52)."
        )
    extra = set(verdict) - set(FORM)
    if extra:
        raise FitError(f"the verdict carries {sorted(extra)}, which the form does not (§ 52).")
    missing = [field for field in REQUIRED if field not in verdict]
    if missing:
        raise FitError(f"the verdict does not carry {missing} (§ 52).")
    request = verdict["request"]
    if not isinstance(request, str) or not request.strip():
        raise FitError("the verdict names no request (§ 52).")
    said = verdict["verdict"]
    if not isinstance(said, str) or said not in VERDICTS:
        raise FitError(f"the verdict {said!r} is not one of {' | '.join(VERDICTS)} (§ 52).")
    read = verdict["read"]
    if not isinstance(read, list) or not read:
        raise FitError(
            "the verdict names nothing read; a verdict that read nothing is a guess (§ 52)."
        )
    for index, path in enumerate(read):
        if not isinstance(path, str) or not path.strip():
            raise FitError(f"read entry {index + 1} is not a path (§ 52).")
        _check_path(root, path)

    owed = OWED[said]
    for field in owed:
        value = verdict.get(field)
        if not isinstance(value, str) or not value.strip():
            raise FitError(f"a `{said}` verdict does not state `{field}`: {FORM[field]} (§ 52).")
    stray = [f for f in ("change", "conflicts_with", "would_change") if f in verdict and f not in owed]
    if stray:
        raise FitError(f"a `{said}` verdict carries {stray}, which it does not owe (§ 52).")

    raw_cites = verdict.get("cites", [])
    if not isinstance(raw_cites, list):
        raise FitError("`cites` is not a list of citations (§ 52).")
    if said != PROCEED and not raw_cites:
        raise FitError(
            f"a `{said}` verdict cites nothing; turning a request down or reshaping it names "
            "where the design says so (§ 52)."
        )
    cites = [_check_cite(root, f"citation {i + 1}", c) for i, c in enumerate(raw_cites)]

    answer: reader.Block = {
        "holds": True,
        "request": request,
        "verdict": said,
        "cites": [*cites],
        "performed": "nothing",
    }
    if said == PROCEED:
        answer["does"] = FILE
        answer["question"] = None
        return answer
    detail: reader.Block = (
        {"change": verdict["change"]}
        if said == RESHAPE
        else {"conflicts_with": verdict["conflicts_with"], "would_change": verdict["would_change"]}
    )
    answer["does"] = ASK
    answer["question"] = {
        "put": "one question, before anything is written",
        "options": [*QUESTION_OPTIONS],
        "carries": {"verdict": said, "cites": [*cites], **detail},
        "unreachable": "a run that cannot reach a person stops here and answers nothing (§ 52)",
    }
    return answer


# --- the command ------------------------------------------------------------


def form() -> reader.Block:
    return {
        "format": "one JSON object carrying these fields",
        "fields": {**FORM},
        "required": [*REQUIRED],
        "owed_per_verdict": {k: [*v] for k, v in OWED.items()},
        "cites": [*CITE_KINDS],
    }


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    decide_parser = sub.add_parser("decide")
    decide_parser.add_argument("--root", help="the tree the sources resolve in; the code root where unstated")
    check_parser = sub.add_parser("check")
    check_parser.add_argument("--file", required=True)
    check_parser.add_argument("--root", help="the tree a path is read in; the code root where unstated")
    sub.add_parser("form")
    args = parser.parse_args(argv)

    self_testing: object = args.self_test
    if self_testing:
        return self_test()
    command: object = args.command
    if command == "form":
        print(json.dumps(form(), indent=2, ensure_ascii=False))
        return 0
    if command not in ("decide", "check"):
        parser.print_usage(sys.stderr)
        return 2
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    root = _arg(args, "root") or resolved.code_root
    try:
        if command == "decide":
            answer = decide(resolved, root)
            print(json.dumps(answer, indent=2, ensure_ascii=False))
            return 0 if answer["runs"] else 3
        try:
            with open(_arg(args, "file") or "", encoding="utf-8") as handle:
                loaded: object = json.load(handle)
        except (OSError, ValueError) as error:
            print(f"the verdict could not be read: {error}", file=sys.stderr)
            return 2
        answer = check(reader.as_value(loaded), root)
    except FitError as error:
        refusal: reader.Block = {"holds": False, "refused": str(error)}
        print(json.dumps(refusal, indent=2, ensure_ascii=False))
        return 1
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return 0


# --- the suite --------------------------------------------------------------


def _resolved(block: str | None) -> reader.Config:
    """The none example, with § 52's block replaced by `block` where one is given."""
    example = os.path.join(HERE, "..", "config", "examples", "none.yaml")
    with open(example, encoding="utf-8") as handle:
        text = handle.read()
    text = re.sub(r"(?m)^fit_check:\n(?:  .*\n)*", "", text)
    if block is not None:
        text += "\n" + block
    return reader.load_text(text, os.path.dirname(example), check_paths=False)


def self_test() -> int:
    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused(verdict: reader.Value, root: str, fragment: str) -> tuple[bool, str]:
        try:
            answer = check(verdict, root)
        except FitError as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, "docs"))
        os.makedirs(os.path.join(root, "src"))
        with open(os.path.join(root, "docs", "rulings.md"), "w", encoding="utf-8") as handle:
            handle.write("# Rulings\n\n51. No role writes a specification.\n")
        with open(os.path.join(root, "src", "app.py"), "w", encoding="utf-8") as handle:
            handle.write("def app():\n    return 1\n")

        print("Whether the step runs:")
        unstated = _resolved(None)
        check_that("an unstated block runs no step", decide(unstated, root)["runs"] is False)
        never = _resolved("fit_check:\n  runs: never\n  sources: [\"docs/*.md\"]\n")
        check_that("`never` runs no step, whatever sources it lists",
                   decide(never, root)["runs"] is False)
        on = _resolved("fit_check:\n  runs: at_filing\n  sources: [\"docs/*.md\"]\n")
        answer = decide(on, root)
        check_that("`at_filing` runs and resolves each source to its files",
                   answer["runs"] is True
                   and answer["sources"] == [{"glob": "docs/*.md", "files": ["docs/rulings.md"]}],
                   f"{answer}")
        check_that("and reads no corpus unless `corpus: read` says so", answer["corpus"] is False)
        dead = _resolved("fit_check:\n  runs: at_filing\n  sources: [\"design/*.md\"]\n")
        try:
            decide(dead, root)
            check_that("a source matching no file is refused when the step runs", False, "held")
        except FitError as error:
            check_that("a source matching no file is refused when the step runs",
                       "matches no file" in str(error), str(error))
        for name, block in (
            ("a step that runs with nothing to read",
             "fit_check:\n  runs: at_filing\n  sources: []\n  corpus: skip\n"),
            ("a corpus read where the project keeps none",
             "fit_check:\n  runs: at_filing\n  corpus: read\n"),
        ):
            try:
                _resolved(block)
                check_that(f"the reader refuses {name}", False, "loaded")
            except reader.ConfigError:
                check_that(f"the reader refuses {name}", True)

        def verdict(**over: reader.Value) -> reader.Block:
            base: reader.Block = {
                "request": "a role that writes the specification",
                "read": ["docs/rulings.md", "src/app.py"],
                "verdict": REJECT,
                "cites": [{"path": "docs/rulings.md:3"}, {"section": "§ 36"},
                          {"ruling": "51"}, {"item": "#428"}],
                "conflicts_with": "ruling 51",
                "would_change": "ruling 51's refusal of a specification role",
            }
            base.update(over)
            return {k: v for k, v in base.items() if v is not None}

        check_that("the form names the format `check` reads",
                   "JSON" in reader.as_text(form()["format"]))

        print("\nThe green side:")
        answer = check(verdict(), root)
        check_that("a cited reject holds and asks one question with the three options",
                   answer["does"] == ASK
                   and reader.as_block(answer["question"])["options"] == QUESTION_OPTIONS,
                   f"{answer}")
        reshaped = check(verdict(verdict=RESHAPE, conflicts_with=None, would_change=None,
                                 change="file it as a revisit of ruling 51"), root)
        check_that("a cited reshape holds and asks", reshaped["does"] == ASK, f"{reshaped}")
        proceed = check(verdict(verdict=PROCEED, cites=[], conflicts_with=None,
                                would_change=None), root)
        check_that("a proceed with no citation holds and files without asking",
                   proceed["does"] == FILE and proceed["question"] is None, f"{proceed}")
        check_that("⛔ nothing is performed by any of them",
                   all(a["performed"] == "nothing" for a in (answer, reshaped, proceed)))

        print("\nEach shape § 52 refuses, planted:")
        planted: list[tuple[str, reader.Block, str]] = [
            ("a reject citing nothing", verdict(cites=[]), "cites nothing"),
            ("a reject with no citation key", verdict(cites=None), "cites nothing"),
            ("a reshape citing nothing",
             verdict(verdict=RESHAPE, cites=[], conflicts_with=None, would_change=None,
                     change="x"), "cites nothing"),
            ("a reshape stating no change",
             verdict(verdict=RESHAPE, conflicts_with=None, would_change=None),
             "does not state `change`"),
            ("a reject naming no conflict", verdict(conflicts_with=None),
             "does not state `conflicts_with`"),
            ("a reject naming no decision to change", verdict(would_change=" "),
             "does not state `would_change`"),
            ("a proceed carrying a reject's fields",
             verdict(verdict=PROCEED, cites=[]), "does not owe"),
            ("a verdict outside the three", verdict(verdict="defer"), "not one of"),
            ("a verdict that read nothing", verdict(read=[]), "a guess"),
            ("a read path that does not exist", verdict(read=["docs/missing.md"]),
             "does not exist"),
            ("a cited path that does not exist", verdict(cites=[{"path": "src/gone.py"}]),
             "does not exist"),
            ("a cited path outside the tree", verdict(cites=[{"path": "../x.md"}]),
             "not inside the tree"),
            ("a cited line the file does not have", verdict(cites=[{"path": "src/app.py:9"}]),
             "does not have"),
            ("a section in no form", verdict(cites=[{"section": "the bit about roles"}]),
             "is not"),
            ("an item in no form", verdict(cites=[{"item": "that one"}]), "is not"),
            ("a citation of an unknown kind", verdict(cites=[{"memory": "I recall"}]),
             "a citation is one of"),
            ("a verdict recording an act", {**verdict(), "performed": ["filed #9"]},
             "records an act"),
            ("a field outside the form", {**verdict(), "tier": "high"}, "the form does not"),
            ("a verdict naming no request", verdict(request=" "), "names no request"),
        ]
        for name, planted_verdict, fragment in planted:
            ok, said = refused(planted_verdict, root, fragment)
            check_that(f"{name} is refused", ok, said)

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

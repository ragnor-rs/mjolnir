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
# ⛔ The fit ask is a design question (§ The loop → A design question carries an option rejecting
# every proposal): its kind is declared in the header and the rejection is listed last, once. It
# offers to file nothing, so the header ends with the ending question's mark (§ The loop → A
# question that can end the work is put alone, and before the rest).
QUESTION_HEADER = "Design: go?"
REJECT_ALL = "none of these: look further before anything is filed"
REJECT_ALL_DESCRIPTION = (
    "Take none of the three. Nothing is filed yet: the role reads further and asks again, which "
    "costs a further round before anything is filed, and sends web searches about the request off "
    "the machine, because that round dispatches the web reader."
)

# The verdict's form. ⛔ Each field's meaning is § 52's; what is written here is
# only the spelling a role writes and this module reads.
FORM = {
    "request": "the request judged, in one line",
    "read": "every file read, repository-relative: at least one design source `decide` listed "
    "(where it listed any) and at least one file of the code",
    "corpus": "where the project reads the corpus: the ref of the copy read; required where "
    "`decide` listed no source file",
    "verdict": "proceed | reshape | reject",
    "cites": "a list of one-key mappings: {path | section | ruling | item: value}",
    "change": "reshape only: the request as it would read after the change",
    "conflicts_with": "reject only: the source the request conflicts with, naming one of the "
    "verdict's own citations",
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
RULING_SHAPE = re.compile(r"^(?P<path>[^\s#]+)#(?P<id>\S(.*\S)?)$")
ITEM_SHAPE = re.compile(r"^(#\d+|[A-Za-z][A-Za-z0-9_]*-\d+|https?://\S+)$")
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
    if not os.path.isfile(full):
        raise FitError(
            f"the path `{path}` is a directory; a file read or cited is a file, and naming a "
            "directory names everything in it unread (§ 52)."
        )
    if first is not None:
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
    if kind == "ruling":
        ruling = RULING_SHAPE.match(value)
        if not ruling:
            raise FitError(
                f"{where}: the ruling `{value}` is not `<path>#<identifier>`, the record it is "
                "kept in and the identifier that record gives it (§ 52)."
            )
        record, identifier = ruling.group("path"), ruling.group("id")
        _check_path(root, record)
        with open(os.path.join(root, record), encoding="utf-8", errors="replace") as handle:
            if identifier not in handle.read():
                raise FitError(
                    f"{where}: `{record}` carries no `{identifier}`, so the ruling names nothing "
                    "(§ 52)."
                )
        return f"ruling {value}"
    shape = {"section": SECTION_SHAPE, "item": ITEM_SHAPE}[kind]
    if not shape.match(value):
        forms = {
            "section": "`§ <number>` or `<path>#<heading>`",
            "item": "`#<number>`, a tracker key `<KEY>-<number>`, or an address",
        }
        raise FitError(f"{where}: the {kind} `{value}` is not {forms[kind]} (§ 52).")
    return f"{kind} {value}"


def check(verdict: reader.Value, root: str, decided: reader.Block) -> reader.Block:
    """Refuse a shape § 52 refuses; otherwise what the role does and asks.

    `decided` is what `decide` answered for this project, so a verdict is held to
    the sources this project names rather than to any file at all.
    """
    if not decided.get("runs"):
        raise FitError(
            "the project runs no fit step, so a verdict nobody configured is not handed to "
            "the filing role (§ 52)."
        )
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
    design = {
        reader.as_text(name)
        for entry in reader.as_blocks(decided.get("sources") or [])
        for name in reader.as_texts(entry.get("files") or [])
    }
    paths = {os.path.normpath(reader.as_text(path)) for path in read}
    if design and not paths & design:
        raise FitError(
            "the verdict read none of the design sources this project names, so it judged the "
            f"design unread; it reads at least one of {sorted(design)} (§ 52)."
        )
    if not paths - design:
        raise FitError(
            "the verdict read no file of the code; the request is judged against the code as "
            "well as the design (§ 52)."
        )
    corpus_ref = verdict.get("corpus")
    if "corpus" in verdict and not decided.get("corpus"):
        raise FitError("the verdict names a corpus copy, and this project reads no corpus (§ 52).")
    if decided.get("corpus") and not design and (
        not isinstance(corpus_ref, str) or not corpus_ref.strip()
    ):
        raise FitError(
            "the project's only design source is the corpus, and the verdict names no copy of "
            "it read (§ 52)."
        )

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
    if said == REJECT:
        named = [reader.as_text(next(iter(reader.as_block(c).values()))) for c in raw_cites]
        conflict = reader.as_text(verdict["conflicts_with"])
        if not any(value in conflict for value in named):
            raise FitError(
                "a `reject` names a conflicting source that is none of its citations; "
                "`conflicts_with` names the cited source it rests on (§ 52)."
            )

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
        "header": QUESTION_HEADER,
        "options": [*QUESTION_OPTIONS, REJECT_ALL],
        "descriptions": {REJECT_ALL: REJECT_ALL_DESCRIPTION},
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
        answer = check(reader.as_value(loaded), root, decide(resolved, root))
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

    def refused(verdict: reader.Value, root: str, decided: reader.Block,
                fragment: str) -> tuple[bool, str]:
        try:
            answer = check(verdict, root, decided)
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
                          {"ruling": "docs/rulings.md#51."}, {"item": "#428"}],
                "conflicts_with": "the ruling at docs/rulings.md#51.",
                "would_change": "ruling 51's refusal of a specification role",
            }
            base.update(over)
            return {k: v for k, v in base.items() if v is not None}

        check_that("the form names the format `check` reads",
                   "JSON" in reader.as_text(form()["format"]))

        print("\nThe green side:")
        decided = decide(on, root)
        answer = check(verdict(), root, decided)
        asked = reader.as_block(answer["question"])
        check_that("a cited reject holds and asks one question with the three options, "
                   "then the rejection last",
                   answer["does"] == ASK
                   and asked.get("options") == [*QUESTION_OPTIONS, REJECT_ALL], f"{answer}")
        rejection = str(reader.as_block(asked.get("descriptions")).get(REJECT_ALL, ""))
        check_that("the rejection's description states its cost and the off-machine searches",
                   "further round" in rejection and "off the machine" in rejection, f"{answer}")
        check_that("the fit ask declares its kind: its header opens with Design, in 12 characters",
                   str(asked.get("header", "")).startswith("Design")
                   and len(str(asked.get("header", ""))) <= 12, f"{answer}")
        check_that("and that it can end the work: its header ends with the mark `go?`",
                   str(asked.get("header", "")).endswith(" go?"), f"{answer}")
        import named_work  # noqa: PLC0415 -- the hook the fit ask is put through
        put = {"header": asked.get("header"),
               "options": [{"label": one} for one in reader.as_list(asked.get("options"))]}
        check_that("the question hook reads the fit ask as a design question carrying its "
                   "rejection", named_work.declared_design(put)
                   and named_work.carries_rejection(put) is True, f"{answer}")
        reshaped = check(verdict(verdict=RESHAPE, conflicts_with=None, would_change=None,
                                 change="file it as a revisit of ruling 51"), root, decided)
        check_that("a cited reshape holds and asks", reshaped["does"] == ASK, f"{reshaped}")
        proceed = check(verdict(verdict=PROCEED, cites=[], conflicts_with=None,
                                would_change=None), root, decided)
        check_that("a proceed with no citation holds and files without asking",
                   proceed["does"] == FILE and proceed["question"] is None, f"{proceed}")
        tracker_key = "-".join(("KEY", "12"))
        keyed = check(verdict(cites=[{"item": tracker_key}], conflicts_with=tracker_key),
                      root, decided)
        check_that("an item cited by a tracker key holds", keyed["does"] == ASK, f"{keyed}")
        corpus_only: reader.Block = {"runs": True, "sources": [], "corpus": True}
        with_copy = check(verdict(read=["src/app.py"], corpus="release/1.2"), root, corpus_only)
        check_that("a corpus-only project's verdict naming the copy read holds",
                   with_copy["does"] == ASK, f"{with_copy}")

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
        planted += [
            ("a reject reading no design source", verdict(read=["src/app.py"]),
             "read none of the design sources"),
            ("a verdict reading no code", verdict(read=["docs/rulings.md"]), "no file of the code"),
            ("a reject whose conflict is none of its citations",
             verdict(conflicts_with="something else"), "none of its citations"),
            ("a ruling with no record", verdict(cites=[{"ruling": "I recall something like this"}]),
             "is not `<path>#<identifier>`"),
            ("a ruling its record does not carry",
             verdict(cites=[{"ruling": "docs/rulings.md#99."}]), "carries no"),
            ("a directory read", verdict(read=["docs/rulings.md", "src"]), "is a directory"),
            ("a directory cited", verdict(cites=[{"path": "."}]), "is a directory"),
            ("a corpus copy where the project reads none", verdict(corpus="main"),
             "reads no corpus"),
        ]
        for name, planted_verdict, fragment in planted:
            ok, said = refused(planted_verdict, root, decided, fragment)
            check_that(f"{name} is refused", ok, said)
        ok, said = refused(verdict(read=["src/app.py"]), root, corpus_only, "names no copy")
        check_that("a corpus-only project's verdict naming no copy is refused", ok, said)
        ok, said = refused(verdict(), root, decide(never, root), "runs no fit step")
        check_that("a verdict where the project runs no step is refused", ok, said)

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures or os.environ.get("GITHUB_ACTIONS") else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))

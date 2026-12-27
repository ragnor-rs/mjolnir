from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from typing import Callable, Optional

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config  # noqa: E402
from _version_files import _entry_heading  # noqa: E402
from release import (  # noqa: E402
    Plan, VERSION_CAPTURE, _NO_VERSION, _Releasing, _read, _report, apply, develop, plan,
)


def _a_tree(files: dict[str, str]) -> str:
    """A tree carrying the files named, for a plant to be taken against."""
    root = tempfile.mkdtemp(prefix="mjolnir-release-")
    for name, text in files.items():
        full = os.path.join(root, name)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
    return root


class _Stated:
    """A project's stated facet and code root, with no configuration file.

    ⛔ A stand-in at the accessor seam rather than at the reader's: what this
    module reads is `release()` and `code_root`, so a fake answering those two
    replaces exactly what it has to and leaves every rule the reader performs --
    the capture, the per-kind keys, the booleans -- where it is. ⚠️ Which is why
    the suite below also loads each planted facet **through the reader**, in the
    arm that asserts a configuration this module accepts is one the reader does,
    and drives `plan` and `apply` against a configuration the reader resolved.
    """

    def __init__(self, root: str, **facet: config.Value) -> None:
        self._root = root
        self._facet: config.Block = facet

    def release(self) -> config.Block | None:
        return dict(self._facet) if self._facet else None

    # ⛔ A property, because the reader's is one: a fake answering a call where
    # the reader answers an attribute let every arm here pass while `plan` and
    # `apply` raised on the first real configuration they were given.
    @property
    def code_root(self) -> str:
        return self._root

    def unavailable(self) -> list[str]:
        return []

    # A grouping with no `ref_prefix`: no version here has a branch of its own (§ 34).
    def grouping_ref(self, value: str, name: str | None = None) -> str | None:
        return None


def self_test() -> int:
    failures: list[str] = []

    def check(label: str, held: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + (
            "" if held else f": {detail}"))
        if not held:
            failures.append(label)

    def planned(configuration: _Releasing, version: str) -> Plan:
        answered = plan(configuration, version)
        if answered is None:
            raise AssertionError("no plan came back for a stated facet")
        return answered

    def applied_to(configuration: _Releasing, version: str) -> Plan:
        answered = apply(configuration, version)
        if answered is None:
            raise AssertionError("no plan came back for a stated facet")
        return answered

    def a_facet(**overrides: config.Value) -> config.Block:
        facet: config.Block = {
            "files": [{
                "path": "build.txt",
                "kind": "regex",
                "pattern": f'version = "(?P<{VERSION_CAPTURE}>[0-9.]+)"',
                "replace": 'version = "{version}"',
            }],
            "publishes_packages": False,
            "changelog_ci_owned": False,
        }
        facet.update(overrides)
        return facet

    print("What a version is read out of, and the one thing this module learns:")
    root = _a_tree({"build.txt": 'name = "a"\nversion = "1.2.3"\n'})
    answer = planned(_Stated(root, **a_facet()), "1.3.0")
    check("the plan holds for a file the pattern matches", answer["holds"],
          f"reported {answer['report']!r}")
    check("and it reads the version the file carries now",
          answer["files"][0]["current"] == "1.2.3",
          f"read {answer['files'][0]['current']!r}")
    check("nothing is written by a plan",
          _read(os.path.join(root, "build.txt")) == 'name = "a"\nversion = "1.2.3"\n',
          "the plan wrote the file")

    applied = applied_to(_Stated(root, **a_facet()), "1.3.0")
    check("applying it writes the version handed in", applied["holds"]
          and _read(os.path.join(root, "build.txt")) == 'name = "a"\nversion = "1.3.0"\n',
          f"left {_read(os.path.join(root, 'build.txt'))!r}")
    check("and the report names every file it wrote",
          applied["written"] == ["build.txt"], f"named {applied['written']!r}")

    # ⛔ The replacement is a project's own string and may carry a brace or a
    # backslash. Both are planted, each having a mechanism that would eat it: a
    # format call reads the first as a field, and `re.sub` reads the second as a
    # group reference.
    root = _a_tree({"build.txt": 'v = "1.0.0"\n'})
    applied = applied_to(_Stated(root, **a_facet(files=[{
        "path": "build.txt",
        "kind": "regex",
        "pattern": f'v = "(?P<{VERSION_CAPTURE}>[0-9.]+)"',
        "replace": 'v = "{version}" # {"a": 1} \\1',
    }])), "2.0.0")
    check("a replacement carrying a brace and a backslash is written literally",
          _read(os.path.join(root, "build.txt")) == 'v = "2.0.0" # {"a": 1} \\1\n',
          f"left {_read(os.path.join(root, 'build.txt'))!r}")

    print("\nThe file marked optional, which is the arm the flag exists for:")
    root = _a_tree({"build.txt": 'version = "1.0.0"\n'})
    optional_file: list[config.Value] = [
        {"path": "README.md", "kind": "regex",
         "pattern": f"v(?P<{VERSION_CAPTURE}>[0-9.]+)",
         "replace": "v{version}", "optional": True},
    ]
    facet = a_facet(files=config.as_list(a_facet()["files"]) + optional_file)
    answer = planned(_Stated(root, **facet), "1.1.0")
    check("a file marked optional and missing does not stop the plan",
          answer["holds"], f"reported {answer['report']!r}")
    check("and it is reported as skipped rather than as written",
          answer["files"][1].get("skipped") is True,
          f"reported {answer['files'][1]!r}")
    applied = applied_to(_Stated(root, **facet), "1.1.0")
    check("applying writes the files that are there and no others",
          applied["written"] == ["build.txt"], f"named {applied['written']!r}")

    # ⛔ The other direction, which is what makes the flag a decision rather than
    # a tolerance: a file that is not marked and is not there is a stop.
    root = _a_tree({"build.txt": 'version = "1.0.0"\n'})
    unmarked_file: list[config.Value] = [
        {"path": "README.md", "kind": "regex",
         "pattern": f"v(?P<{VERSION_CAPTURE}>[0-9.]+)", "replace": "v{version}"},
    ]
    strict = a_facet(files=config.as_list(a_facet()["files"]) + unmarked_file)
    answer = planned(_Stated(root, **strict), "1.1.0")
    check("a file not marked optional and missing stops the plan",
          not answer["holds"], "the plan held")
    check("and the refusal names the file rather than the facet",
          any("README.md" in line for line in answer["report"]),
          f"said {answer['report']!r}")

    print("\nNothing is written unless every edit holds:")
    root = _a_tree({"build.txt": 'version = "1.0.0"\n'})
    before = _read(os.path.join(root, "build.txt"))
    applied = applied_to(_Stated(root, **strict), "1.1.0")
    check("a plan that does not hold writes no file at all",
          _read(os.path.join(root, "build.txt")) == before,
          f"left {_read(os.path.join(root, 'build.txt'))!r}")
    check("and the report says so first, before the file that blocked it",
          applied["written"] == [] and "Nothing was written" in applied["report"][0],
          f"said {applied['report']!r}")

    # ⛔ The same arm with the *first* file blocking and the second writable,
    # which is the ordering a loop that wrote as it went would get wrong in the
    # other direction.
    root = _a_tree({"second.txt": 'version = "1.0.0"\n'})
    answer = applied_to(_Stated(root, **a_facet(files=[
        {"path": "first.txt", "kind": "regex",
         "pattern": f"v(?P<{VERSION_CAPTURE}>[0-9.]+)", "replace": "v{version}"},
        {"path": "second.txt", "kind": "regex",
         "pattern": f'version = "(?P<{VERSION_CAPTURE}>[0-9.]+)"',
         "replace": 'version = "{version}"'},
    ])), "1.1.0")
    check("a writable file after a blocked one is still not written",
          _read(os.path.join(root, "second.txt")) == 'version = "1.0.0"\n',
          f"left {_read(os.path.join(root, 'second.txt'))!r}")

    print("\nA pattern that does not answer, in each of the two ways:")
    root = _a_tree({"build.txt": "nothing like a version here\n"})
    answer = planned(_Stated(root, **a_facet()), "1.1.0")
    check("a pattern matching nothing stops the plan", not answer["holds"],
          "the plan held")
    check("and says the pattern matched nothing rather than the file was missing",
          "matches nothing" in (answer["files"][0]["because"] or ""),
          f"said {answer['files'][0]['because']!r}")

    root = _a_tree({"build.txt": 'version = "1.0.0"\nversion = "2.0.0"\n'})
    answer = planned(_Stated(root, **a_facet()), "3.0.0")
    check("one file carrying two different versions stops the plan",
          not answer["holds"], "the plan held")
    check("and the refusal names both, there being no one version to replace",
          "1.0.0" in (answer["files"][0]["because"] or "")
          and "2.0.0" in (answer["files"][0]["because"] or ""),
          f"said {answer['files'][0]['because']!r}")

    # ⚠️ Two spans carrying the *same* version is the green side of that arm, and
    # it has to load: a build file naming its own version twice is ordinary.
    root = _a_tree({"build.txt": 'version = "1.0.0"\nversion = "1.0.0"\n'})
    applied = applied_to(_Stated(root, **a_facet()), "1.1.0")
    check("one version written twice is one version, and both spans move",
          _read(os.path.join(root, "build.txt"))
          == 'version = "1.1.0"\nversion = "1.1.0"\n',
          f"left {_read(os.path.join(root, 'build.txt'))!r}")

    print("\nThe changelog, and the project whose CI owns it:")
    root = _a_tree({"CHANGELOG.md": "# Changelog\n\n## 1.0.0\n\nthe first one\n"})
    log = a_facet(files=[{"path": "CHANGELOG.md", "kind": "changelog"}])
    answer = planned(_Stated(root, **log), "1.1.0")
    check("a changelog plan holds and reads the newest entry it carries",
          answer["holds"] and answer["files"][0]["current"] == "1.0.0",
          f"read {answer['files'][0]!r}")
    apply(_Stated(root, **log), "1.1.0")
    check("the entry is inserted above the entries and below what precedes them",
          _read(os.path.join(root, "CHANGELOG.md"))
          == "# Changelog\n\n## 1.1.0\n\n## 1.0.0\n\nthe first one\n",
          f"left {_read(os.path.join(root, 'CHANGELOG.md'))!r}")

    # ⛔ A changelog with no entry yet, which is where the positional insert has
    # no line to go above: the entry goes after the preamble, with a blank line
    # between. ⚠️ The blank line is the rule and not tidiness -- a heading
    # abutting the line above it is a heading markdown does not render as one.
    root = _a_tree({"CHANGELOG.md": "# Changelog\n"})
    apply(_Stated(root, **log), "1.0.0")
    check("a changelog with no entries yet gets one after its preamble",
          _read(os.path.join(root, "CHANGELOG.md")) == "# Changelog\n\n## 1.0.0\n\n",
          f"left {_read(os.path.join(root, 'CHANGELOG.md'))!r}")

    # ⛔ The same file with no trailing newline, which is the measured defect this
    # arm exists for: the inserted heading ran into the line above it and the
    # file came out carrying `# Changelog## 1.0.0`. ⚠️ A file with no final
    # newline is ordinary rather than exotic, and nothing in the facet lets a
    # project say which kind it has.
    root = _a_tree({"CHANGELOG.md": "# Changelog"})
    apply(_Stated(root, **log), "1.0.0")
    check("a changelog with no final newline is not run into by the new entry",
          _read(os.path.join(root, "CHANGELOG.md")) == "# Changelog\n\n## 1.0.0\n\n",
          f"left {_read(os.path.join(root, 'CHANGELOG.md'))!r}")

    # ⚠️ And the two edges where there is no preamble to separate from: an empty
    # file, and a file whose very first line is already an entry.
    root = _a_tree({"CHANGELOG.md": ""})
    apply(_Stated(root, **log), "1.0.0")
    check("an empty changelog gets the entry and no leading blank line",
          _read(os.path.join(root, "CHANGELOG.md")) == "## 1.0.0\n\n",
          f"left {_read(os.path.join(root, 'CHANGELOG.md'))!r}")

    root = _a_tree({"CHANGELOG.md": "## 1.0.0\n\nthe first one\n"})
    apply(_Stated(root, **log), "1.1.0")
    check("a changelog opening on an entry gets the new one above it",
          _read(os.path.join(root, "CHANGELOG.md"))
          == "## 1.1.0\n\n## 1.0.0\n\nthe first one\n",
          f"left {_read(os.path.join(root, 'CHANGELOG.md'))!r}")

    root = _a_tree({"CHANGELOG.md": "# Changelog\n\n## 1.1.0\n\nalready here\n"})
    answer = planned(_Stated(root, **log), "1.1.0")
    check("a changelog already carrying this version stops rather than merging",
          not answer["holds"], "the plan held")
    check("and says a release was started rather than that the file was wrong",
          "somebody started" in (answer["files"][0]["because"] or ""),
          f"said {answer['files'][0]['because']!r}")

    # ⛔ The inversion: where CI owns the changelog the role writes none, and the
    # report **says so**. A run whose report did not mention it would read as a
    # run that wrote one.
    root = _a_tree({"build.txt": 'version = "1.0.0"\n'})
    answer = planned(_Stated(root, **a_facet(changelog_ci_owned=True)), "1.1.0")
    check("a project whose CI owns the changelog is told so in the report",
          any("CI owns the changelog" in line for line in answer["report"]),
          f"said {answer['report']!r}")
    check("and the plan still holds for the files that are not the changelog",
          answer["holds"], f"reported {answer['report']!r}")

    print("\nWhat the report reads, and the version it must not treat as a finding:")
    # ⛔ The arm against this module's own measured defect: the report walks the
    # same patterns the plan does, and asked what a file carries *now* there is
    # no version being cut -- so a changelog already holding whatever string the
    # report hands the walk must not read back as unreadable. ⚠️ Planted on a
    # changelog carrying the stand-in itself, which is the only value that can
    # reach the arm at all.
    root = _a_tree({
        "CHANGELOG.md": f"# Changelog\n\n{_entry_heading(_NO_VERSION)}\n\nodd but legal\n",
    })
    read_back = _report(_Stated(root, **log))["release"]
    first = read_back["files"][0] if read_back is not None else None
    check("a changelog carrying the report's own stand-in still reads back",
          first is not None and first["readable"],
          f"read {first!r}")
    check("and the version it reads back is the entry the file carries",
          first is not None and first["current"] == _NO_VERSION,
          f"read {first['current'] if first is not None else None!r}")
    # ⚠️ The other direction, which is what keeps the mode from being a blanket
    # exemption: a *plan* against a version the changelog already carries is
    # still the stop it was.
    check("while a plan against a version already there is still refused",
          not planned(_Stated(root, **log), _NO_VERSION)["holds"], "the plan held")

    print("\nThe development version a cut is followed by (§ 34's `development`):")
    # A pattern whose capture accepts the suffix, which is the form § 34 states,
    # and the facet's files: two pattern files and a changelog.
    suffixed = f'version = "(?P<{VERSION_CAPTURE}>[0-9]+\\.[0-9]+\\.[0-9]+(?:-dev)?)"'
    dev_files: list[config.Value] = [
        {"path": "build.txt", "kind": "regex", "pattern": suffixed,
         "replace": 'version = "{version}"'},
        {"path": "manifest.txt", "kind": "regex", "pattern": suffixed,
         "replace": 'version = "{version}"'},
        {"path": "CHANGELOG.md", "kind": "changelog"},
    ]
    minor = a_facet(files=dev_files, development={"suffix": "-dev", "next": "minor"})

    def dev_tree(version: str) -> str:
        return _a_tree({
            "build.txt": f'version = "{version}"\n',
            "manifest.txt": f'name = "m"\nversion = "{version}"\n',
            "CHANGELOG.md": "# Changelog\n\n## 0.1.0\n",
        })

    def carried(root: str) -> tuple[str | None, str | None, str | None]:
        return (_read(os.path.join(root, "build.txt")),
                _read(os.path.join(root, "manifest.txt")),
                _read(os.path.join(root, "CHANGELOG.md")))

    # ⛔ The absent key first: a cut does exactly what it did before the key, and
    # the step writes nothing.
    root = dev_tree("0.1.0")
    plain = a_facet(files=dev_files)
    applied_to(_Stated(root, **plain), "0.2.0")
    check("with no development step a cut writes the version cut and nothing else",
          carried(root) == ('version = "0.2.0"\n', 'name = "m"\nversion = "0.2.0"\n',
                            "# Changelog\n\n## 0.2.0\n\n## 0.1.0\n"),
          f"left {carried(root)!r}")
    before_step = carried(root)
    developed = develop(_Stated(root, **plain), None)
    check("and the step, asked anyway, holds nothing and writes nothing",
          developed is not None and not developed["holds"]
          and carried(root) == before_step
          and any("states no development step" in line for line in developed["report"]),
          f"answered {developed!r}")

    # ⛔ The cut read off a tree between two releases: the current version is the
    # development one, and the cut writes the release with no suffix left.
    root = dev_tree("0.2.0-dev")
    answer = planned(_Stated(root, **minor), "0.2.0")
    check("a plan over files carrying 0.2.0-dev reports that as the current version",
          answer["holds"] and [entry["current"] for entry in answer["files"][:2]]
          == ["0.2.0-dev", "0.2.0-dev"], f"read {answer['files']!r}")
    applied_to(_Stated(root, **minor), "0.2.0")
    build, manifest, logged = carried(root)
    check("and the cut writes 0.2.0 over it, the suffix dropped",
          build == 'version = "0.2.0"\n' and manifest == 'name = "m"\nversion = "0.2.0"\n',
          f"left {carried(root)!r}")
    developed = develop(_Stated(root, **minor), None)
    build, manifest, _ = carried(root)
    check("the step after the cut writes 0.3.0-dev in every pattern file",
          developed is not None and developed["holds"]
          and build == 'version = "0.3.0-dev"\n'
          and manifest == 'name = "m"\nversion = "0.3.0-dev"\n'
          and developed["written"] == ["build.txt", "manifest.txt"],
          f"left {carried(root)!r}, answered {developed!r}")
    check("and the changelog gains no entry for it",
          carried(root)[2] == logged, f"left {carried(root)[2]!r}")
    check("and the report names the rule that produced the version",
          developed is not None
          and any("the project's rule `next: minor`" in line for line in developed["report"]),
          f"said {developed['report'] if developed else None!r}")

    root = dev_tree("0.2.0")
    developed = develop(_Stated(root, **minor), "1.0.0")
    check("a version handed in is written whatever the rule states, and named as handed in",
          developed is not None and developed["holds"]
          and carried(root)[0] == 'version = "1.0.0-dev"\n'
          and any("handed in on the invocation" in line for line in developed["report"]),
          f"left {carried(root)!r}, answered {developed!r}")

    # ⛔ The step on the default after a version is branched (§ 34): the files carry the branched
    # version's development version, and the next one is produced from the branched version.
    root = dev_tree("0.2.0-dev")
    developed = develop(_Stated(root, **minor), None, branched="0.2.0")
    check("after branching 0.2.0 the default's files move from 0.2.0-dev to 0.3.0-dev",
          developed is not None and developed["holds"]
          and carried(root)[0] == 'version = "0.3.0-dev"\n'
          and carried(root)[1] == 'name = "m"\nversion = "0.3.0-dev"\n',
          f"left {carried(root)!r}, answered {developed!r}")
    before_step = carried(root)
    developed = develop(_Stated(root, **minor), None, branched="0.2.0")
    check("and asked again over 0.3.0-dev it stops and writes nothing",
          developed is not None and not developed["holds"] and carried(root) == before_step
          and any("not 0.2.0-dev" in line for line in developed["report"]),
          f"answered {developed!r}")

    # The stops, each writing nothing.
    for label, facet_used, version, given in (
        ("a `next: given` project handing in no version",
         a_facet(files=dev_files, development={"suffix": "-dev", "next": "given"}),
         "0.2.0", None),
        ("a version handed in that is not after the one the files carry",
         minor, "0.2.0", "0.1.9"),
        ("files already carrying a development version", minor, "0.2.0-dev", None),
        ("a version handed in that already carries the suffix", minor, "0.2.0", "0.3.0-dev"),
        ("an increment rule over a version that is not three dotted numbers",
         a_facet(files=[{"path": "build.txt", "kind": "regex",
                         "pattern": f'version = "(?P<{VERSION_CAPTURE}>[^"]+)"',
                         "replace": 'version = "{version}"'}],
                 development={"suffix": "-dev", "next": "patch"}),
         "2026.12", None),
    ):
        root = dev_tree(version)
        before_step = carried(root)
        developed = develop(_Stated(root, **facet_used), given)
        check(f"{label} stops and writes nothing",
              developed is not None and not developed["holds"]
              and carried(root) == before_step
              and developed["report"][0].startswith("Nothing was written"),
              f"answered {developed!r}")

    # ⛔ A post-cut write that fails on one file leaves every file unchanged, in
    # both ways it can fail: the second file's capture would not read the suffix
    # back, or the second file is not there.
    narrow: list[config.Value] = [
        dict(config.as_block(dev_files[0])),
        {"path": "manifest.txt", "kind": "regex",
         "pattern": f'version = "(?P<{VERSION_CAPTURE}>[0-9.]+)"',
         "replace": 'version = "{version}"'},
    ]
    root = dev_tree("0.2.0")
    before_step = carried(root)
    developed = develop(_Stated(root, **a_facet(
        files=narrow, development={"suffix": "-dev", "next": "minor"})), None)
    check("a capture that would not read the suffix back stops before any file is written",
          developed is not None and not developed["holds"]
          and carried(root) == before_step
          and "manifest.txt" in developed["report"][0],
          f"answered {developed!r}")
    root = dev_tree("0.2.0")
    os.remove(os.path.join(root, "manifest.txt"))
    before_step = carried(root)
    developed = develop(_Stated(root, **minor), None)
    check("a pattern file missing stops the step with the first file unwritten",
          developed is not None and not developed["holds"]
          and carried(root) == before_step,
          f"answered {developed!r}")
    # ⛔ The third way: a file that reads and cannot be written, which only the
    # write loop meets. ⚠️ A user that writes read-only files anyway has no such
    # file to plant, which the arm reports as a failure rather than a pass.
    root = dev_tree("0.2.0")
    locked = os.path.join(root, "manifest.txt")
    os.chmod(locked, 0o444)
    before_step = carried(root)
    developed = develop(_Stated(root, **minor), None)
    os.chmod(locked, 0o644)
    check("a pattern file that cannot be written stops the step with no file rewritten",
          developed is not None and not developed["holds"]
          and carried(root) == before_step
          and "manifest.txt" in developed["report"][0],
          f"answered {developed!r}")

    # ⚠️ An ordering nothing here can read is said, never passed over: a scheme
    # other than three dotted numbers is written, and the report names the
    # unanswered comparison.
    root = _a_tree({"build.txt": 'version = "2026.12"\n'})
    calendar = a_facet(files=[{"path": "build.txt", "kind": "regex",
                               "pattern": f'version = "(?P<{VERSION_CAPTURE}>[^"]+)"',
                               "replace": 'version = "{version}"'}],
                       development={"suffix": "-dev", "next": "given"})
    developed = develop(_Stated(root, **calendar), "2025.01")
    check("an ordering of another scheme is reported as not established",
          developed is not None
          and any("is not established" in line for line in developed["report"]),
          f"answered {developed!r}")

    print("\nWhat a publishing project is told, and what the facet's absence is:")
    root = _a_tree({"build.txt": 'version = "1.0.0"\n'})
    answer = planned(_Stated(root, **a_facet(publishes_packages=True)), "1.1.0")
    check("a publishing project is told the go is the person's, for this release",
          any("spent for ever" in line for line in answer["report"]),
          f"said {answer['report']!r}")

    # ⛔ The stated absence, and it is `None` rather than an empty plan: a caller
    # reading an empty plan would see a release that had nothing to do, where
    # what the project said is that it is not versioned at all.
    check("a project stating no file reads back as no plan rather than an empty one",
          plan(_Stated(_a_tree({})), "1.0.0") is None, "an empty plan came back")
    check("and apply answers the same way rather than writing nothing quietly",
          apply(_Stated(_a_tree({})), "1.0.0") is None, "an empty answer came back")

    print("\nEvery planted facet, through the reader this module reads the surface with:")
    # ⛔ The arm that keeps the fake above honest: a facet this module accepts
    # must be one the reader accepts, or the suite is asserting against a shape
    # no configuration can have. ⚠️ Each is loaded whole rather than validated in
    # part, which is the only reading the reader offers.
    for label, facet in (
        ("the regex facet the arms above use", a_facet()),
        ("the changelog facet", log),
        ("a facet with an optional file", facet_with_optional := a_facet(files=[
            {"path": "README.md", "kind": "regex",
             "pattern": f"v(?P<{VERSION_CAPTURE}>[0-9.]+)",
             "replace": "v{version}", "optional": True},
        ])),
        ("a facet whose CI owns the changelog", a_facet(changelog_ci_owned=True)),
        ("a facet that publishes packages", a_facet(publishes_packages=True)),
        ("a facet stating a development step",
         a_facet(development={"suffix": "-dev", "next": "minor"})),
    ):
        refusal = None
        try:
            config.load_text(
                _a_configuration_stating(facet), config.EXAMPLES, check_paths=False
            )
        except config.ConfigError as refused:
            refusal = str(refused)
        check(f"{label} loads through the reader", refusal is None,
              f"refused with {refusal!r}")
    del facet_with_optional

    print("\nA shipped example, resolved by the reader and driven through this module:")
    # ⛔ The arm that keeps the stand-in's *seam* honest, where the loop above
    # keeps its facet honest: every accessor this module reads is read here off
    # the reader's own `Config`, so a call the reader would refuse reddens it.
    for name in sorted(os.listdir(config.EXAMPLES)):
        if not name.endswith((".yaml", ".yml")):
            continue
        with open(os.path.join(config.EXAMPLES, name), encoding="utf-8") as handle:
            text = handle.read()
        resolved = config.load_text(text, config.EXAMPLES, check_paths=False)
        if resolved.release() is None:
            continue
        acts: tuple[tuple[str, Callable[[_Releasing, str], Optional[Plan]]], ...] = (
            ("plan", plan), ("apply", apply),
        )
        for label, act in acts:
            acted: Plan | None
            raised: str | None
            try:
                acted, raised = act(resolved, "9.9.9"), None
            except Exception as exc:  # noqa: BLE001 -- the arm reports any raise
                acted, raised = None, f"{type(exc).__name__}: {exc}"
            check(f"{name}: `{label}` runs against the reader's configuration",
                  raised is None and acted is not None, f"raised {raised!r}")
            if acted is not None:
                check(f"{name}: `{label}` reads the code root the reader states",
                      acted["code_root"] == resolved.code_root,
                      f"read {acted['code_root']!r}")
                # ⚠️ The example's paths are placeholders, so its files are
                # absent: what is asserted is that the plan was read rather than
                # raised, and that it refuses to write rather than writing half.
                check(f"{name}: `{label}` holds nothing for files that are not there",
                      not acted["holds"] and not acted.get("written"),
                      f"answered {acted!r}")
        break
    else:
        check("a shipped example states a file that carries a version", False,
              "no example states `release.carrier: list`, so nothing was driven")

    print("\nThis project's own answer:")
    # ⚠️ This repository's own root rather than the directory this module sits
    # in, which is the reader's own constant: a skills root is where a project
    # states its facts, and `scripts/` is not one.
    try:
        configuration = config.load(config.REPO_ROOT)
    except (config.ConfigError, OSError) as exc:
        check("this project's configuration loads", False, str(exc))
    else:
        own = _report(configuration)
        check("this project states whether any file carries a version",
              own["release"] is not None or bool(own["report"]),
              f"answered {own!r}")
        for line in own["report"]:
            print(f"        {line}")

    print()
    if failures:
        print(f"{len(failures)} failed: " + "; ".join(failures))
        return 1
    print("\nA release without its full test suite (§ 56):")
    import _release_runs_suite  # noqa: PLC0415

    def held_there(label: str, held: bool, detail: object = "", /) -> None:
        check(label, held, repr(detail))

    _release_runs_suite.hold_the_cut(held_there)
    if failures:
        print(f"{len(failures)} did not hold: {'; '.join(failures)}")
        return 1
    print("all held")
    return 0


def _a_configuration_stating(facet: config.Block) -> str:
    """An example's text with its `release` block replaced by this facet.

    ⛔ Composed off a shipped example rather than written here, for the reason
    every fixture in the reader beside this module is composed that way: a
    configuration written out in full would stop asserting the moment a key
    became required elsewhere, and the half of it that is a *fixture* would be
    invisible.
    """
    import yaml

    for name in sorted(os.listdir(config.EXAMPLES)):
        if not name.endswith((".yaml", ".yml")):
            continue
        with open(os.path.join(config.EXAMPLES, name), encoding="utf-8") as handle:
            loaded: object = yaml.safe_load(handle.read())
        data = config.as_block(config.as_value(loaded))
        if config.as_block(data.get("release")).get("carrier") == "list":
            placed: config.Block = {"carrier": "list"}
            placed.update(facet)
            data["release"] = placed
            written: str = yaml.safe_dump(data, allow_unicode=True)
            return written
    raise config.ConfigError(
        "release.carrier",
        "no example states a file that carries a version, so this suite has no "
        "configuration to place a planted facet into and would assert nothing.",
    )


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))

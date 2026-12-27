#!/usr/bin/env python3
from __future__ import annotations

import concurrent.futures
import contextlib
import dataclasses
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Protocol, runtime_checkable
from unittest import mock

import _planted_configs as planted_configs  # noqa: E402
import _test_transcripts as shapes  # noqa: E402
import announce
import config as reader
import named_work

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "announce.py"
SLUG = "an-owner/a-repository"
ADDRESS = f"https://a-host/{SLUG}"
VERSION, TAG = "1.10.0", "v1.10.0"
PICTURE = '<svg xmlns="http://www.w3.org/2000/svg"><title>A list</title></svg>\n'
README = ("# A tool\n\nWhat it is.\n\n<!-- mjolnir:whats-new -->\n<!-- /mjolnir:whats-new -->\n\n"
          "## Use\n\nHow to use it.\n")
CHANGES = "# Changelog\n\n## 1.10.0\n\n- Lists can be exported.\n\n### Fixed\n\n- A crash.\n\n## 1.9.0\n\n- Older.\n"
SECTION = "- Lists can be exported.\n- A crash is gone."
CAPTIONS: reader.Block = {"list.svg": "A list with an export button"}
IMAGES = """\
import os, pathlib, sys
version = pathlib.Path("VERSION").read_text().strip()
out = pathlib.Path(os.environ["MJOLNIR_OUT"])
assert not list(out.iterdir())
mode = pathlib.Path(os.environ["MJOLNIR_CODE_ROOT"], "mode")
mode = mode.read_text().strip() if mode.exists() else ""
pathlib.Path(os.environ["MJOLNIR_CODE_ROOT"], "seen").write_text(repr(sorted(os.environ.items())) + repr(sys.argv))
print("drawing a list")
if mode == "slow":
    import time
    time.sleep(60)
if mode == "text":
    (out / "notes.txt").write_text("no picture")
elif mode != "none":
    (out / ("list.png" if mode == "misnamed" else "list.svg")).write_text(os.environ.get("PICTURE", "%s"))
if mode == "broken":
    (out / "chart.png").write_text("")
if mode == "other":
    version = "1.9.0"
if mode != "silent":
    print("captured: " + version)
if mode == "twice":
    print("captured: 1.9.0")
sys.exit(3 if mode == "fails" else 0)
""" % PICTURE.replace('"', '\\"').replace("\n", "\\n")

Check = Callable[[str, bool, str], None]


@contextlib.contextmanager
def _held(**names: str) -> Iterator[None]:
    os.environ.update(names)
    try:
        yield
    finally:
        for name in names:
            del os.environ[name]


@runtime_checkable
class _Carrier(Protocol):
    def main(self, argv: list[str]) -> int: ...
    def release_of(self, resolved: reader.Config, version: str) -> announce.Release: ...
    def capture(self, release: announce.Release, seconds: float) -> dict[str, object]: ...
    def compose(self, release: announce.Release, section: str, captions: reader.Block,
                host: announce.HostRun) -> dict[str, object]: ...
    def record(self, release: announce.Release, by: str,
               records: announce.Records | None) -> dict[str, object]: ...
    def apply(self, release: announce.Release, tree: str) -> dict[str, object]: ...
    def held(self, release: announce.Release, commit: str) -> dict[str, object]: ...
    def page(self, release: announce.Release, commit: str,
             host: announce.HostRun) -> dict[str, object]: ...
    def image_suffixes(self, data: bytes) -> tuple[str, ...]: ...
    def entry_of(self, text: str, version: str) -> str: ...


class _Host:
    def __init__(self, root: str) -> None:
        self.root = root
        self.pages: dict[str, dict[str, str]] = {}
        self.drafts: set[str] = set()
        self.calls: list[list[str]] = []
        self.down = False
        self.dies = False
        self.loses = False
        self.writes_before = 0

    @property
    def writes(self) -> list[list[str]]:
        return [one for one in self.calls if one[1] == "release" and one[2] != "view"]

    def __call__(self, args: list[str], _seconds: int) -> tuple[int, str]:
        self.calls.append(args)
        if self.down:
            return 1, "no answer"
        if args[1:3] == ["repo", "view"]:
            return 0, '{"url": "' + ADDRESS + '"}'
        tag = args[3]
        if args[2] == "view":
            found = self.pages.get(tag)
            answer: reader.Block = {"isDraft": tag in self.drafts}
            answer.update(found or {})
            return (0, json.dumps(answer)) if found else (1, "release not found")
        if self.loses:
            return 124, "stopped at its bound"
        if "--draft=false" in args:
            self.drafts.discard(tag)
        if "--verify-tag" not in args:
            _run(self.root, "push", "--quiet", "origin", f"HEAD:refs/tags/{tag}")
        body = Path(args[args.index("--notes-file") + 1]).read_text(encoding="utf-8")
        self.pages[tag] = {"name": args[args.index("--title") + 1],
                           "body": body.replace("\n", "\r\n"), "url": f"{ADDRESS}/releases/{tag}"}
        return (124, "stopped at its bound") if self.dies else (0, self.pages[tag]["url"])


def _run(root: str, *args: str) -> str:
    done = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _stated(**over: reader.Value) -> reader.Block:
    whole: reader.Block = {"tag": "v{version}", "readme": "README.md", "page": True,
                           "images": {"command": f"{sys.executable} images.py", "dir": "docs/images"}}
    whole.update(over)
    return {key: value for key, value in whole.items() if value is not None}


class _World:
    def __init__(self, module: _Carrier, where: str) -> None:
        self.module = module
        self.root = os.path.join(where, "clone")
        self.remote = os.path.join(where, "remote")
        self.host = _Host(self.root)
        subprocess.run(["git", "init", "--quiet", "--bare", "-b", "main", self.remote], check=True)
        subprocess.run(["git", "clone", "--quiet", self.remote, self.root], capture_output=True,
                       check=True)
        for key, value in (("user.email", "one"), ("user.name", "One"),
                           ("commit.gpgsign", "false"), ("tag.gpgsign", "false")):
            _run(self.root, "config", key, value)
        _run(self.root, "checkout", "--quiet", "-B", "main")
        self.write("README.md", README)
        self.write("CHANGELOG.md", CHANGES)
        self.write("images.py", IMAGES)
        self.write(".gitignore", "mode\nseen\n.claude/\n")
        self.state(_stated())
        self.release(VERSION)

    def write(self, name: str, text: str) -> None:
        path = Path(self.root, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def text(self, name: str) -> str:
        return Path(self.root, name).read_text(encoding="utf-8")

    def state(self, stated: reader.Block | None, ci_owned: bool = False,
              kind: str = "github", slug: str = SLUG, live: str = "") -> None:
        data = planted_configs._a_valid_example()
        files: list[reader.Value] = [{"path": "VERSION", "kind": "regex", "replace": "{version}",
                                      "pattern": r"(?P<version>\d+\.\d+\.\d+)"}]
        if not ci_owned:
            files.append({"path": "CHANGELOG.md", "kind": "changelog"})
        release: reader.Block = {"carrier": "list", "files": files, "publishes_packages": False,
                                 "changelog_ci_owned": ci_owned}
        if stated is not None:
            release["announce"] = stated
        data["release"] = release
        host = reader.as_block(data["host"])
        data["host"] = {**host, "repo": slug, "kind": kind}
        data["environment"] = {"inherits": ["PATH", "HOME", "A_LIVE_TOKEN"]}
        if live:
            data["deploy"] = [{"name": "production", "command": live, "not_live": False,
                               "invoke": "command", "advances": "terminal",
                               "batch": "a-batch", "grouping": "none", "requires_role": "none",
                               "publishes": False}]
        self.write(".claude/mjolnir.yaml", reader._dump_yaml(data))

    def land(self, message: str) -> str:
        _run(self.root, "add", "--all")
        _run(self.root, "commit", "--quiet", "--allow-empty", "-m", message)
        _run(self.root, "push", "--quiet", "origin", "HEAD:main")
        return _run(self.root, "rev-parse", "HEAD")

    def release(self, version: str, push: bool = True) -> None:
        self.write("VERSION", version + "\n")
        self.land(f"release {version}")
        _run(self.root, "tag", f"v{version}")
        if push:
            _run(self.root, "push", "--quiet", "origin", f"v{version}")

    def of(self, version: str = VERSION) -> announce.Release:
        return self.module.release_of(reader.load(self.root), version)

    def capture(self, version: str = VERSION, seconds: float = 30.0) -> dict[str, object]:
        return self.module.capture(self.of(version), seconds)

    def compose(self, version: str = VERSION, section: str = SECTION,
                captions: reader.Block | None = None) -> dict[str, object]:
        return self.module.compose(
            self.of(version), section, CAPTIONS if captions is None else captions, self.host)

    def answer(self, put: Mapping[str, object], value: str, version: str = VERSION,
               decision: str = "accept", source: str = "user_temporary",
               **more: object) -> dict[str, object]:
        asked = _block(put["question"])
        records = [shapes.put_question(asked, "o1"),
                   shapes.answered(asked, value, "o1", decision=decision, source=source, **more)]
        return self.module.record(self.of(version), "a-person", records)

    def approve(self, version: str = VERSION, pick: str = announce.PUBLISH) -> dict[str, object]:
        self.capture(version)
        put = self.compose(version)
        self.answer(put, pick, version)
        return put

    def apply(self, version: str = VERSION) -> dict[str, object]:
        _run(self.root, "checkout", "--quiet", "-B", "a-branch")
        return self.module.apply(self.of(version), self.root)

    def merge(self, version: str = VERSION) -> str:
        self.apply(version)
        commit = self.land(f"announce {version}")
        _run(self.root, "checkout", "--quiet", "-B", "main")
        return commit

    def page(self, commit: str = "", version: str = VERSION) -> dict[str, object]:
        return self.module.page(self.of(version), commit, self.host)

    def stops(self, act: Callable[[], object]) -> str:
        try:
            act()
        except Exception as error:  # noqa: BLE001
            return f"{type(error).__name__}: {error}"
        return ""


def _block(value: object) -> dict[str, object]:
    if isinstance(value, dict):
        pairs: dict[str, object] = value
        return pairs
    return {}


def _changed_text(put: Mapping[str, object], old: str, new: str) -> dict[str, object]:
    loaded: object = json.loads(json.dumps(put).replace(old, new))
    return _block(loaded)


def _asked(put: Mapping[str, object]) -> tuple[str, str, list[str]]:
    listed = _block(put["question"])["questions"]
    one = _block(listed[0]) if isinstance(listed, list) else {}
    options = one["options"]
    labels = [str(_block(option)["label"]) for option in options] if isinstance(options, list) else []
    return str(one["question"]), str(one["header"]), labels


@contextlib.contextmanager
def _world(module: _Carrier) -> Iterator[_World]:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as where:
        yield _World(module, os.path.realpath(where))


def _unstated(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.state(None)
        before = sorted(str(one) for one in Path(world.root).rglob("*") if "logs" not in one.parts)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = module.main(["--skills-root", world.root, "capture", "--version", VERSION])
        after = sorted(str(one) for one in Path(world.root).rglob("*") if "logs" not in one.parts)
        check("c1: a release that states no announcement owes nothing, asks nothing and leaves no "
              "file", code == announce.NOTHING and before == after and "question" not in out.getvalue()
              and not world.host.calls, f"{code} {out.getvalue()} {set(after) ^ set(before)}")


def _spending(_resolved: reader.Config) -> list[reader.Block]:
    return [{"command": "claude", "reason": "it spends"}]


def _captures(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        made = world.capture()
        check("an image command that works is captured, with the entry at the tag",
              made["entry"] == "- Lists can be exported.\n\n### Fixed\n\n- A crash."
              and len(made["images"] if isinstance(made["images"], list) else []) == 1, str(made))
        with _held(A_LIVE_TOKEN="made-up", UNSTATED="made-up"):
            world.capture()
        seen = world.text("seen")
        check("c3: the command is not told the version being released",
              VERSION not in seen and "MJOLNIR_OUT" in seen, seen)
        check("and is handed no credential and no variable the project does not state",
              "made-up" not in seen and "'PATH'" in seen, seen)
        for mode, wanted in (("fails", "exited 3"), ("none", "left no image"),
                             ("text", "left no image"), ("slow", "was ended after"),
                             ("other", "reported 1.9.0"), ("silent", "reported no version"),
                             ("twice", "reported 1.10.0, 1.9.0"), ("misnamed", "'list.png' is refused"),
                             ("broken", "left 'chart.png', which holds no image")):
            world.write("mode", "")
            world.capture()
            world.write("mode", mode)
            said = world.stops(lambda: world.capture(seconds=2.0 if mode == "slow" else 30.0))
            told = mode == "misnamed" or ("images.py" in said and "drawing a list" in said) or mode == "slow"
            versions = mode not in ("other", "silent", "twice") or f"the release is {VERSION}" in said
            check(f"c2, c3: a command that {mode} stops the step, naming it and what it printed",
                  said.startswith("Stop") and wanted in said and told and versions, said)
            check(f"c2: and after one that {mode}, the images made before cannot be approved",
                  "run `capture` first" in world.stops(world.compose), world.stops(world.compose))
        os.remove(os.path.join(world.root, "mode"))
        check("c2: the tag stands and the host was not written to",
              _run(world.root, "ls-remote", "origin", f"refs/tags/{TAG}") != ""
              and not world.host.writes, "")
        world.write("VERSION", "9.9.9\n")
        world.write("images.py", "raise SystemExit(9)\n")
        check("the images are made from the tagged code and not from the checkout",
              world.stops(world.capture) == "", world.stops(world.capture))
        check("and the clean copy is gone afterwards",
              len(_run(world.root, "worktree", "list").splitlines()) == 1, "")
        world.state(_stated(images={"command": "claude -p draw", "dir": "docs/images"}))
        with mock.patch.object(module, "_run_images", side_effect=AssertionError("it ran")):
            with mock.patch("spend.entries", new=_spending):
                said = world.stops(world.capture)
        check("a command that spends is refused before it runs", "spends money" in said, said)
        world.state(_stated(images={"command": "put-it-live now", "dir": "docs/images"}),
                    live="put-it-live now")
        with mock.patch.object(module, "_run_images", side_effect=AssertionError("it ran")):
            said = world.stops(world.capture)
        check("and one that reaches a live environment", "was not run: the command runs deploy" in said,
              said)


def _approvals(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.capture()
        put = world.compose()
        text, header, labels = _asked(put)
        check("the question carries both texts, each image and the ask to look in it",
              header == "Public: go?" and SECTION in text and "### Fixed" in text
              and "list.svg" in text and "private names, paths and data" in text
              and text.endswith("?") and labels == [announce.PUBLISH, announce.PRIVATE], text)
        for label, value, more in (
            ("declined", announce.PRIVATE, {}),
            ("dismissed", "", {"decision": "reject", "source": "user_reject"}),
            ("answered in words", "fine I guess", {}),
            ("supplied by a hook", announce.PUBLISH, {"source": "config"}),
        ):
            said = world.stops(lambda: world.answer(put, value, **more))
            check(f"c4: a question {label} records no approval", said.startswith("NothingOwed"), said)
        said = world.stops(lambda: world.answer(put, announce.PUBLISH, afkTimeoutMs=60000))
        check("c4: a question nobody answered records none", said.startswith("NothingOwed"), said)
        reworded = _changed_text(put, "right to make public", "fine")
        said = world.stops(lambda: world.answer(reworded, announce.PUBLISH))
        check("c4: a reworded question records none", said.startswith("NothingOwed"), said)
        said = world.stops(lambda: module.record(world.of(), "a-person", None))
        check("c4: a transcript that cannot be read is unread", said.startswith("Unread"), said)
        head, heads = _run(world.root, "rev-parse", "HEAD"), _run(world.root, "ls-remote", "origin")
        for name, act in (("apply", lambda: world.apply()), ("page", lambda: world.page(head)),
                          ("held", lambda: module.held(world.of(), head))):
            said = world.stops(act)
            check(f"c4: with no approval `{name}` is refused", "no approval is recorded" in said, said)
        check("c4: and nothing changed: the readme, the remote's branches, the host",
              world.text("README.md") == README and not world.host.writes
              and _run(world.root, "ls-remote", "origin") == heads, "")
        world.answer(put, announce.PUBLISH)
        world.stops(lambda: world.answer(put, announce.PRIVATE))
        check("c4: a later no takes back an earlier yes", "no approval" in world.stops(world.apply), "")
        other = world.compose(section="- Another text.")
        world.compose()
        asked, again = _block(put["question"]), _block(other["question"])
        records = [shapes.put_question(asked, "o1"),
                   shapes.answered(asked, announce.PUBLISH, "o1"),
                   shapes.put_question(again, "o2"),
                   shapes.answered(again, announce.PRIVATE, "o2")]
        said = world.stops(lambda: module.record(world.of(), "a-person", records))
        check("c4: and so does a later no to another text, once the first is composed again",
              said.startswith("NothingOwed"), said)


def _changed(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.approve()
        store = Path(world.of().store)
        for name, old, new in (("bundle.json", "A crash is gone.", "A crash is gone!"),
                               ("bundle.json", "### Fixed", "### Fixes"),
                               ("images/list.svg", "A list", "B list")):
            kept = (store / name).read_text(encoding="utf-8")
            assert old in kept
            (store / name).write_text(kept.replace(old, new, 1), encoding="utf-8")
            said = world.stops(world.apply)
            check(f"c5: {old!r} changed after the approval is asked about again",
                  "after the person approved it" in said and "ask the person again" in said, said)
            (store / name).write_text(kept, encoding="utf-8")
        world.state(_stated(), slug="an-owner/another")
        said = world.stops(world.apply)
        check("c5: an approval for one repository is none for another",
              "an-owner/another" in said and "ask the person again" in said, said)
        world.state(_stated())
        commit = world.merge()
        check("a commit carrying what was approved is held",
              world.stops(lambda: module.held(world.of(), commit)) == "",
              world.stops(lambda: module.held(world.of(), commit)))
        for name, old, new in (("README.md", "A crash is gone.", "A crash is gone!"),
                               (f"docs/images/{VERSION}/list.svg", "A list", "B list")):
            kept = world.text(name)
            world.write(name, kept.replace(old, new, 1))
            other = world.land("another text")
            for act in (lambda: module.held(world.of(), other), lambda: world.page(other)):
                said = world.stops(act)
                check(f"c5: a commit whose {name} differs is refused",
                      "does not carry what the person approved" in said, said)
            world.write(name, kept)
            world.land("the text again")
        check("c5: and the host was not written to", not world.host.writes, str(world.host.writes))


def _again(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.approve()
        commit = world.merge()
        first = world.text("README.md")
        check("c6: the section stands between the marks, with the text around it unchanged",
              first.startswith("# A tool\n\nWhat it is.\n\n<!-- mjolnir:whats-new 1.10.0 -->\n")
              and first.endswith("<!-- /mjolnir:whats-new -->\n\n## Use\n\nHow to use it.\n")
              and f"![A list with an export button](docs/images/{VERSION}/list.svg)" in first, first)
        shown = world.page(commit)
        body = world.host.pages[TAG]["body"]
        check("the page is published with the entry and the image at the merged commit",
              shown["published"] is True and "### Fixed" in body
              and f"{ADDRESS}/raw/{commit}/docs/images/{VERSION}/list.svg" in body, body)
        again = world.page(commit)
        check("c6: publishing twice leaves one page", len(world.host.writes) == 1
              and again["published"] is True, str(world.host.writes))
        world.capture()
        put = world.compose()
        text, _, labels = _asked(put)
        check("c6: a page already there is named in the question, with its own option",
              f"{ADDRESS}/releases/{TAG}" in text
              and labels == [announce.REPLACE, announce.KEEP_PAGE, announce.PRIVATE], text)
        world.answer(put, announce.KEEP_PAGE)
        later = world.merge()
        check("c6: a second run leaves one section", world.text("README.md") == first,
              world.text("README.md"))
        kept = world.page(later)
        check("c6: the page is left as it is without an approval to replace it",
              kept["published"] is False and len(world.host.writes) == 1, str(kept))
        world.answer(put, announce.REPLACE)
        world.host.pages[TAG]["body"] += "\r\nA line of the person's own."
        said = world.stops(lambda: world.page(later))
        check("c6: a page that changed after the approval is not overwritten",
              "changed on the host" in said and len(world.host.writes) == 1, said)
        world.capture()
        world.answer(world.compose(), announce.REPLACE)
        world.page(later)
        check("c6: and one approved is replaced, not added to",
              world.host.writes[-1][2] == "edit" and len(world.host.pages) == 1
              and "person's own" not in world.host.pages[TAG]["body"], str(world.host.writes))
        world.host.drafts.add(TAG)
        world.capture()
        put = world.compose()
        world.answer(put, announce.KEEP_PAGE)
        shown = world.page(later)
        check("a draft is called one in the question, and is never reported as published",
              "a draft of a release page" in _asked(put)[0] and shown["published"] is False, str(shown))
        world.answer(put, announce.REPLACE)
        check("and one approved to be replaced is published",
              world.page(later)["published"] is True and not world.host.drafts, "")
        for label, text in (("no marks", "# A tool\n"),
                            ("half a pair", "<!-- mjolnir:whats-new -->\n"),
                            ("two pairs", README + README),
                            ("a pair the wrong way round",
                             "<!-- /mjolnir:whats-new -->\n<!-- mjolnir:whats-new -->\n")):
            world.write("README.md", text)
            world.land(label)
            said = world.stops(world.compose)
            check(f"c6: a readme with {label} stops the step", "needs one" in said, said)


def _unsure(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.approve()
        commit = world.merge()
        world.host.dies = True
        shown = world.page(commit)
        check("a call that died after the host took it is read back and not sent again",
              shown["published"] is True and len(world.host.writes) == 1, str(shown))
        world.host.dies, world.host.loses = False, True
        world.host.pages.clear()
        said = world.stops(lambda: world.page(commit))
        check("a call ended before it answered, with no page to see, is unknown and not a refusal",
              said.startswith("Unread") and "is unknown" in said, said)
        world.host.writes_before = len(world.host.writes)
        world.host.down = True
        said = world.stops(lambda: world.page(commit))
        check("a host that does not answer is unread, never a page that is missing",
              said.startswith("Unread") and len(world.host.writes) == world.host.writes_before, said)


def _older(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.approve()
        commit = world.merge()
        world.page(commit)
        announced = world.text("README.md")
        world.write("CHANGELOG.md", CHANGES + "\n## 1.2.4\n\n- A fix.\n")
        world.release("1.2.4")
        world.capture("1.2.4")
        put = world.compose("1.2.4")
        check("c7: a fix release of an older version leaves a newer one's section, compared as "
              "numbers", "which is newer than 1.2.4" in str(put["report"]), str(put["report"]))
        world.answer(put, announce.PUBLISH, "1.2.4")
        fix = world.merge("1.2.4")
        check("c7: and lands its images beside the newer version's",
              world.text("README.md") == announced
              and Path(world.root, "docs/images", VERSION, "list.svg").exists(), "")
        world.page(fix, "1.2.4")
        check("c7: and its page is not marked the latest, which the question says",
              "--latest=false" in world.host.writes[-1] and announce.NOT_LATEST in _asked(put)[0],
              str(world.host.writes[-1]))
        world.write("CHANGELOG.md", CHANGES + "\n## 2026-spring\n\n- A name.\n")
        world.release("2026-spring")
        world.write("VERSION", "2026-spring\n")
        world.capture("2026-spring")
        put = world.compose("2026-spring")
        check("c7: a version whose order cannot be told is reported, and the section is left",
              "is not established" in str(put["report"]), str(put["report"]))


def _later(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.approve()
        commit = world.merge()
        world.page(commit)
        world.write("CHANGELOG.md", CHANGES.replace("## 1.10.0", "## 1.11.0\n\n- New.\n\n## 1.10.0"))
        world.release("1.11.0")
        world.approve("1.11.0")
        world.merge("1.11.0")
        check("c8: a later release replaces the section and removes the images before it",
              "1.10.0" not in world.text("README.md")
              and not Path(world.root, "docs/images", VERSION).exists(), world.text("README.md"))
        at = world.host.pages[TAG]["body"].split("/raw/")[1].split("/")[0]
        check("c8: and the earlier page's image still names a commit holding the same bytes",
              _run(world.root, "show", f"{at}:docs/images/{VERSION}/list.svg") == PICTURE.strip(), at)
        for name in ("main", commit[:8], ""):
            said = world.stops(lambda: world.page(name, "1.11.0"))
            check(f"c8: an address at {name or 'no commit'!r} is refused", said.startswith("Stop"), said)
        _run(world.root, "checkout", "--quiet", "-B", "aside", "main")
        world.write("aside", "x")
        _run(world.root, "add", "--all")
        _run(world.root, "commit", "--quiet", "-m", "aside")
        aside = _run(world.root, "rev-parse", "HEAD")
        said = world.stops(lambda: world.page(aside, "1.11.0"))
        check("c8: a commit that is not on the default branch is refused",
              "not on the default branch" in said, said)


def _files(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.approve()
        world.merge()
        mine = f"docs/images/{VERSION}/guide.md"
        world.write(mine, "a person's own")
        world.write("CHANGELOG.md", CHANGES.replace("## 1.10.0", "## 1.11.0\n\n- New.\n\n## 1.10.0"))
        world.release("1.11.0")
        world.approve("1.11.0")
        shown = world.apply("1.11.0")
        check("only the images the replaced section showed are removed, and each is named",
              shown["removed"] == [f"docs/images/{VERSION}/list.svg"]
              and Path(world.root, mine).exists(), str(shown))
        said = world.stops(lambda: module.apply(world.of("1.11.0"), world.root))
        check("applying twice leaves the same files", said == "", said)
    with _world(module) as world:
        path = Path(world.root, "README.md")
        path.write_bytes(README.replace("\n", "\r\n").encode())
        world.land("line endings of another system")
        world.approve()
        commit = world.merge()
        data = path.read_bytes()
        check("a readme's line endings stay as they are, and the commit is held",
              data.count(b"\r\n") == data.count(b"\n")
              and world.stops(lambda: module.held(world.of(), commit)) == "", "")
    with _world(module) as world:
        version = "1.11.0"
        for name, text in (("README.md", README), ("CHANGELOG.md", CHANGES.replace(VERSION, version)),
                           ("images.py", IMAGES), ("VERSION", version + "\n")):
            world.write("app/" + name, text)
        world.release(version)
        inner = dataclasses.replace(world.of(version), root=os.path.join(world.root, "app"))
        module.capture(inner, 30.0)
        world.answer(module.compose(inner, SECTION, CAPTIONS, world.host), announce.PUBLISH, version)
        _run(world.root, "checkout", "--quiet", "-B", "a-branch")
        module.apply(inner, world.root)
        check("a code root below the top of the repository is the one written in",
              version in world.text("app/README.md") and world.text("README.md") == README
              and Path(world.root, "app/docs/images", version, "list.svg").exists(), "")


def _moved(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.capture()
        Path(world.of().store, "images", "list.svg").write_text("<svg></svg>", encoding="utf-8")
        said = world.stops(world.compose)
        check("an image changed since the capture is not composed", "changed since the capture" in said,
              said)
        world.approve()
        commit = world.merge()

        def moved() -> None:
            _run(world.root, "tag", "--force", TAG, commit)
            _run(world.root, "push", "--quiet", "--force", "origin", TAG)

        moved()
        said = world.stops(lambda: world.page(commit))
        check("a tag moved after the approval stops the page", "moved after the approval" in said
              and not world.host.writes, said)
        said = world.stops(world.compose)
        check("and one moved since the capture stops the question", "moved since the capture" in said,
              said)
        world.capture()
        world.answer(world.compose(), announce.PUBLISH)
        newer = world.text("README.md").replace("whats-new 1.10.0", "whats-new 1.12.0")
        world.write("README.md", newer)
        said = world.stops(world.apply)
        check("a section that moved to a newer version after the approval is not replaced",
              "moved on since the approval" in said and world.text("README.md") == newer, said)


def _outward(module: _Carrier, check: Check) -> None:
    secret = "ghp_" + "a1B2" * 9
    with _world(module) as world:
        world.state(_stated(readme=None))
        world.write("images.py", IMAGES.replace("A list", secret))
        world.release("1.9.0")
        world.capture("1.9.0")
        said = world.stops(lambda: world.compose("1.9.0"))
        check("an SVG that holds a credential is refused", said.startswith("Stop") and "Refused. Credential" in said
              and "list.svg" in said, said)
        world.write("images.py", IMAGES)
        world.write("CHANGELOG.md", f"# Changelog\n\n## 1.8.0\n\n- The token {secret}.\n")
        world.release("1.8.0")
        world.capture("1.8.0")
        said = world.stops(lambda: world.compose("1.8.0"))
        check("and a changelog entry that holds one", said.startswith("Stop") and "Refused. Credential" in said
              and "release page" in said, said)


def _untagged(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.write("CHANGELOG.md", CHANGES.replace("## 1.10.0", "## 1.11.0\n\n- New.\n\n## 1.10.0"))
        world.release("1.11.0", push=False)
        said = world.stops(lambda: world.capture("1.11.0"))
        check("c9: a tag missing on the remote stops the step at its start",
              "the tag `v1.11.0` is missing" in said, said)
        world.approve()
        commit = world.merge()
        _run(world.root, "push", "--quiet", "origin", f":refs/tags/{TAG}")
        said = world.stops(lambda: world.page(commit))
        check("c9: and again at the publishing, and none is created",
              f"the tag `{TAG}` is missing" in said and not world.host.writes
              and _run(world.root, "ls-remote", "--tags", "origin") == "", said)
        _run(world.root, "push", "--quiet", "origin", TAG)
        world.page(commit)
        check("c9: the create carries the option that refuses a missing tag",
              "--verify-tag" in world.host.writes[0], str(world.host.writes))
        _run(world.root, "tag", "--force", TAG, commit)
        check("a tag that differs from the remote's stops the step",
              f"the tag `{TAG}` is on {commit} here" in world.stops(world.capture), "")


def _pageless(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.state(_stated(), kind="a-forge")
        world.capture()
        put = world.compose()
        world.answer(put, announce.PUBLISH)
        commit = world.merge()
        shown = world.page(commit)
        check("c10: on a host with no release pages the section and images are written",
              SECTION in world.text("README.md")
              and Path(world.root, "docs/images", VERSION, "list.svg").exists(), "")
        check("c10: and it says that no page was published, naming the kind of host",
              shown["published"] is False and "`a-forge`" in str(shown["why"])
              and "`a-forge`" in str(put["report"]) and not world.host.calls, str(shown))


def _ci_owned(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.state(_stated(changelog="CHANGELOG.md", images=None), ci_owned=True)
        without = CHANGES.replace("## 1.10.0", "## 1.10.0-rc.1")
        world.write("CHANGELOG.md", without)
        world.land("no entry yet")
        said = world.stops(world.capture)
        check("c11: a changelog CI writes with no entry yet stops the step, and is not written",
              "no entry for 1.10.0" in said and "CI writes it" in said
              and world.text("CHANGELOG.md") == without, said)
        world.write("CHANGELOG.md", without.replace("# Changelog\n", "# Changelog\n\n## [1.10.0] - a day\n\n- By CI.\n"))
        world.land("CI writes it")
        check("c11: and once the entry is on the default branch it is the one used",
              world.capture()["entry"] == "- By CI.", str(world.capture()))


def _guarded(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.write("CHANGELOG.md", CHANGES.replace("exported.", "exported (#12)."))
        world.land("an entry naming an item by number")
        _run(world.root, "tag", "--force", TAG)
        _run(world.root, "push", "--quiet", "--force", "origin", TAG)
        world.capture()
        put = _block(world.compose()["question"])

        def said(tool_input: Mapping[str, object]) -> dict[str, object]:
            return named_work.answer({"tool_name": named_work.QUESTION_TOOL, "cwd": world.root,
                                      "tool_input": tool_input})

        check("the question guard lets this question through, an item's number in the entry included",
              said(put) == {}, str(said(put)))
        edited = _changed_text(put, "A crash is gone", "A crash went")
        check("and holds one that is not the one composed", said(edited) != {}, "")


def _parts(module: _Carrier, check: Check) -> None:
    with _world(module) as world:
        world.state(_stated(readme=None, images=None))
        world.capture()
        put = world.compose(section="", captions={})
        world.answer(put, announce.PUBLISH)
        check("with the page alone there is no change to land",
              "no change to land" in world.stops(world.apply), "")
        world.page()
        check("and the page is published from the approval", TAG in world.host.pages, "")
        world.state(_stated())
        world.capture()
        for label, act, wanted in (
            ("an image with no text alternative", lambda: world.compose(captions={}), "text alternative"),
            ("a caption for no image", lambda: world.compose(
                captions={**CAPTIONS, "x.svg": "x"}), "did not make"),
            ("a section with no text", lambda: world.compose(section=" "), "has no text"),
            ("a section that holds a mark", lambda: world.compose(section=announce.CLOSES), "marks where"),
            ("a section that holds a credential",
             lambda: world.compose(section="token " + "ghp_" + "a1B2" * 9), "Refused"),
        ):
            said = world.stops(act)
            check(f"{label} is refused", said.startswith("Stop") and wanted in said, said)
        world.answer(world.compose(), announce.REPLACE)
        _run(world.root, "checkout", "--quiet", "main")
        said = world.stops(lambda: module.apply(world.of(), world.root))
        check("the default branch itself is never written to", "a branch of its own" in said, said)
        _run(world.root, "checkout", "--quiet", "-B", "another-branch")
        other = README.replace("whats-new -->\n<!-- /", "whats-new 1.9.0 -->\n![x](images.py)\n<!-- /")
        world.write("README.md", other)
        shown = module.apply(world.of(), world.root)
        check("a file a section shows from anywhere else is never removed",
              shown["removed"] == [] and Path(world.root, "images.py").exists(), str(shown))
        long = world.compose(section="\n".join(f"- change {one} of many" for one in range(300)))
        text, before = _asked(long)[0], str(long.get("before"))
        check("a text too long for the question leaves no line of it there, and the images stay",
              len(text) <= 1900 and " of many" not in text and "### Fixed" not in text
              and "list.svg" in text and text.split("\n").count(announce.REST_BEFORE) == 1, text)
        check("it is owed whole before the question, with the page, and repeats nothing the question "
              "holds", all(f"- change {one} of many" in before for one in range(300))
              and "### Fixed" in before and " bytes)" not in before
              and not {one for one in text.split("\n") if one} & set(before.split("\n")), before[:400])
        said = world.stops(lambda: world.answer(long, announce.REPLACE))
        check("and the pick on a question shortened so is recorded", said == "", said)
        release = world.of()
        bundle = reader.as_block(announce._kept(release, "bundle.json").get("bundle"))
        pictures: list[reader.Value] = [{"name": f"picture-{one}.svg", "bytes": 9} for one in range(200)]
        many: reader.Block = {**bundle, "images": pictures}
        put, before = announce._question(release, many)
        text = _asked({"question": put})[0]
        check("images too many for the question are owed before it too, and it still asks to look in "
              "them", len(text) <= 1900 and "picture-" not in text
              and "private names, paths and data" in text and "picture-199.svg" in before
              and "change 299 of many" in before, text)
        section = reader.as_block(bundle["section"])
        few: reader.Block = {**many, "section": {**section, "text": "- one short line"}}
        put, before = announce._question(release, few)
        text = _asked({"question": put})[0]
        check("short texts stay in the question where the images alone are too many for it",
              "- one short line" in text and "- one short line" not in before
              and "### Fixed" in text and "picture-199.svg" in before and "picture-" not in text, text)
        try:
            world.of("../../x")
            said = ""
        except Exception as error:  # noqa: BLE001
            said = str(error)
        check("a version no directory can be named for is refused", "not a version" in said, said)


def _kinds(module: _Carrier, check: Check) -> None:
    for data, wanted in ((b"\x89PNG\r\n\x1a\n..", (".png",)), (b"\xff\xd8\xff..", (".jpg", ".jpeg")),
                         (b"GIF89a..", (".gif",)), (b"RIFF....WEBP", (".webp",)),
                         (b'<?xml version="1.0"?>\n<svg>', (".svg",)), (b"<html><svg>", ()),
                         (b"", ()), (b"\xff\xfe", ())):
        check(f"{data[:12]!r} is read as {wanted or 'no image'}",
              module.image_suffixes(data) == wanted, str(module.image_suffixes(data)))
    fenced = "## 2.0.0\n\n```\n## not a heading\n```\n\n- kept\n\n## 1.0.0\n\n- old\n"
    check("a heading inside a code block does not end an entry",
          str(module.entry_of(fenced, "2.0.0")).endswith("- kept"), str(module.entry_of(fenced, "2.0.0")))
    check("2.0.0 is not read as the entry of 2.0", module.entry_of(fenced, "2.0") == "", "")


GROUPS = (_unstated, _captures, _approvals, _changed, _again, _unsure, _older, _later, _files,
          _moved, _outward, _untagged,
          _pageless, _ci_owned, _guarded, _parts, _kinds)

REMOVED: tuple[tuple[str, str, Callable[[_Carrier, Check], None]], ...] = (
    ("if code != 0:\n            raise Stop(f\"the images'", "if False:\n            raise Stop(f\"the images'", _captures),
    ("if not made:", "if False:", _captures),
    ("if reported != [release.version]:", "if False:", _captures),
    ("    shutil.rmtree(release.store, ignore_errors=True)\n    commit", "    commit", _captures),
    ("if pick not in (APPROVED, REPLACING):", "if False:", _approvals),
    ("if not bundle or not approval:", "if False:", _approvals),
    ("if approval.get(\"digest\") != _digest(bundle):", "if False:", _changed),
    ("if wrong := _images_on_disk(release, bundle.get(\"images\")):", "if wrong := []:", _changed),
    ("if wrong := differences(release, bundle, commit):", "if wrong := []:", _changed),
    ("if len(opens) != 1 or len(closes) != 1 or closes[0] < opens[0][0]:", "if not opens or not closes:", _again),
    ("if (now.digest if now else None) != was.get(\"digest\"):", "if False:", _again),
    ("if was and not replace:", "if False:", _again),
    ("if there > ours else \"\"", "if standing > version else \"\"", _older),
    ("if not SHA.fullmatch(commit):", "if False:", _later),
    ("check=False).returncode != 0:\n            raise Stop(f\"{commit} is not on", "check=False).returncode > 9:\n            raise Stop(f\"{commit} is not on", _later),
    ("if commit is None:", "if commit is None and (commit := local_of(release, ref)) is None:", _untagged),
    ("\"--verify-tag\", ", "", _untagged),
    ("\"\" if kind == PAGED_KIND else (", "\"\" if kind else (", _pageless),
    ("    if not entry:\n", "    if False:\n", _ci_owned),
    ("if spend.matches(", "if False and spend.matches(", _captures),
    ("        test_results.refuse_live(release.resolved, command)", "        pass", _captures),
    ("**test_results.handed(release.resolved, dict(os.environ))", "**os.environ", _captures),
    ("if not suffixes and one.suffix.lower() in SUFFIXES:", "if False:", _captures),
    ("return \"another\" if", "return None if", _approvals),
    ("if (bundle.get(\"repository\"), bundle.get(\"tag\")) != (_slug(release), release.tag):",
     "if False:", _changed),
    ("read.get(\"isDraft\") is True)", "False)", _again),
    ("if code == TIMED_OUT:", "if False:", _unsure),
    ("if page[\"latest\"] is not True and not found:", "if False:", _older),
    ("if posixpath.dirname(name) == kept]", "if True or kept]", _parts),
    (".replace(\"\\n\", ending) + last]", " + last]", _files),
    ("tree = os.path.join(_git(tree, \"rev-parse\", \"--show-toplevel\").strip(), prefix)", "pass", _files),
    ("if commit != captured.get(\"tag_commit\"):", "if False:", _moved),
    ("if tag_commit(release) != bundle[\"tag_commit\"]:", "if False:", _moved),
    ("if wrong := _images_on_disk(release, captured.get(\"images\")):", "if wrong := []:", _moved),
    ("raise Stop(f\"the section in {path} moved on", "str(f\"the section in {path} moved on", _moved),
    ("    _hold_outward(release, whole, release.readme)\n", "", _parts),
    ("    _hold_outward(release, text, \"the release page\")\n", "", _outward),
    ("        if name.endswith(\".svg\"):", "        if False:", _outward),
    ("if not isinstance(said, str) or not said.strip():", "if not isinstance(said, str) and (said := name) is None:", _parts),
    ("if not same or branch in (\"HEAD\", default):", "if not same:", _parts),
    ("if local and local != commit:", "if False:", _untagged),
)
LOCAL_OF = ("\n\ndef local_of(release: Release, ref: str) -> str:\n"
            "    return git_refs.git(release.root, 'rev-parse', ref, check=False).stdout.strip()\n")


def _without(old: str, new: str) -> _Carrier:
    text = SOURCE.read_text(encoding="utf-8")
    if old not in text:
        raise AssertionError(f"no guard reads {old!r}")
    text = text.replace(old, new).replace("\n\nif __name__ ==", LOCAL_OF + "\n\nif __name__ ==")
    where = Path(tempfile.mkdtemp())
    try:
        (where / "without_a_guard.py").write_text(text, encoding="utf-8")
        sys.path.insert(0, str(where))
        module: object = importlib.import_module("without_a_guard")
        sys.path.remove(str(where))
        del sys.modules["without_a_guard"]
    finally:
        shutil.rmtree(where)
    if not isinstance(module, _Carrier):
        raise AssertionError("the module without a guard is not the carrier")
    return module


def _reddens(at: int) -> tuple[str, bool]:
    old, new, group = REMOVED[at]
    wrong: list[str] = []

    def check(label: str, good: bool, _detail: str) -> None:
        if not good:
            wrong.append(label)

    module = _without(old, new)
    try:
        group(module, check)
    except NameError:
        raise
    except Exception as error:  # noqa: BLE001
        wrong.append(str(error))
    return old.strip().splitlines()[0], bool(wrong)


def _group(at: int) -> list[tuple[str, bool, str]]:
    found: list[tuple[str, bool, str]] = []
    try:
        GROUPS[at](announce, lambda label, good, detail: found.append((label, good, detail)))
    except Exception:  # noqa: BLE001
        found.append((f"{GROUPS[at].__name__} ran to its end", False, traceback.format_exc()))
    return found


def self_test() -> int:
    if shutil.which("git") is None:
        print("git is not installed, so nothing was run.")
        return 1
    failures = 0
    with concurrent.futures.ProcessPoolExecutor(max_workers=min(6, os.cpu_count() or 1)) as pool:
        groups = pool.map(_group, range(len(GROUPS)))
        removed = pool.map(_reddens, range(len(REMOVED)))
        for label, good, detail in (one for found in groups for one in found):
            print(f"  {'ok  ' if good else 'FAIL'}  {label}" + ("" if good else f"\n        {detail}"))
            failures += not good
        print("\nc13: with each refusal removed in turn, the suite fails:")
        for name, red in removed:
            print(f"  {'ok  ' if red else 'FAIL'}  without `{name}`")
            failures += not red
    print(f"\n{failures} assertion(s) did not hold." if failures else "\nEvery assertion held.")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))

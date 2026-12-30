from __future__ import annotations

import contextlib
import datetime
import io
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Optional

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _deploy_checks as checks  # noqa: E402
import _held_lines  # noqa: E402
import _ports  # noqa: E402
import config  # noqa: E402
import deploy_check  # noqa: E402
import holder  # noqa: E402
import verify  # noqa: E402

FAIL, PASS = _held_lines.FAIL, _held_lines.PASS
TARGET, OTHER = "staging", "production"
SESSION = "session-a"
LADDER = (("Todo", "initial", "procedure"), ("In Progress", "in_flight", "procedure"),
          ("Merged", "code_landed", "automation"), ("Published", "deployed", "deploy"),
          ("Approved", "accepted", "orderer"), ("Done", "terminal", "deploy"))
PASSES = "echo 'executed 3'"
LOADS, SAVES = "the page loads", "the form saves"
UMBRELLA = "50"


class World:
    def __init__(self, where: Path, smoke: Optional[str] = PASSES,
                 **stated: config.Value) -> None:
        self.where = where
        self.root = where / "project"
        self.home = where / "home"
        self.items: dict[str, dict[str, object]] = {}
        self.comments: dict[str, list[dict[str, object]]] = {}
        self.moves: list[tuple[str, str]] = []
        self.created: list[str] = []
        self.login: Optional[str] = "builder"
        self.reads = True
        self.root.mkdir(parents=True)
        for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t"),
                     ("config", "user.name", "t")):
            self.git(*args)
        self.configure(smoke, **stated)
        self.asked: config.Block = {}
        self.run = ""
        self.serve(self.commit())

    def git(self, *args: str) -> str:
        done = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True,
                              check=True)
        return done.stdout.strip()

    def commit(self) -> str:
        self.git("commit", "-q", "--allow-empty", "-m", "c")
        return self.git("rev-parse", "HEAD")

    def configure(self, smoke: Optional[str], **stated: config.Value) -> None:
        shipped_at = os.path.join(config.EXAMPLES, "github-projects.yaml")
        with open(shipped_at, encoding="utf-8") as handle:
            data = config.as_block(config._load_yaml(handle.read(), shipped_at))
        data["statuses"] = [{"name": name, "role": role, "writer": writer}
                            for name, role, writer in LADDER]
        first: config.Block = {
            "name": TARGET, "not_live": bool(stated.pop("not_live", True)), "invoke": "command",
            "command": "echo ran >> deploys", "advances": stated.pop("advances", "deployed"), "grouping": "none",
            "requires_role": stated.pop("requires_role", "none"), "publishes": False,
            "batch": stated.pop("batch", "cat carried")}
        second: config.Block = {**first, "name": OTHER, "batch": "cat carried"}
        data["deploy"] = stated.pop("deploy", [
            {key: value for key, value in one.items() if value is not None}
            for one in (first, second)])
        tests: config.Block = {OTHER: {"command": "touch other-ran; echo 'executed 1'"}}
        if smoke is not None:
            tests[TARGET] = {"command": smoke, "credentials": stated.pop("credentials", [])}
        data["environment"] = {**config.as_block(data.get("environment")), "inherits": ["A_TOKEN"]}
        facet: config.Block = {
            "carrier": "list", "identity": {TARGET: "cat served", OTHER: "cat served"},
            "baseline": {"ref": "main", "harness": str(self.where / "harness")},
            "breakpoints": [], "smoke": tests}
        given = config.as_block(stated.pop("verify", {}))
        facet.update(given)
        data["verify"] = given if given.get("carrier") == "none" else facet
        at = self.root / config.CONFIG_PATH
        at.parent.mkdir(parents=True, exist_ok=True)
        at.write_text(config._dump_yaml(data), encoding="utf-8")

    def serve(self, commit: str) -> None:
        (self.root / "served").write_text(commit + "\n", encoding="utf-8")

    @property
    def served(self) -> str:
        return (self.root / "served").read_text(encoding="utf-8").strip()

    @property
    def deploys(self) -> int:
        at = self.root / "deploys"
        return len(at.read_text(encoding="utf-8").splitlines()) if at.exists() else 0

    def deployed(self, *items: str) -> None:
        (self.root / "carried").write_text("".join(f"{one}\n" for one in items), encoding="utf-8")

    def item(self, number: str, status: str = "Published", title: str = "") -> None:
        self.items[number] = {"number": int(number), "title": title or f"item {number}",
                              "status": status, "state": "open", "labels": []}

    def tracker(self) -> _ports.Port:
        def read_item(item: object) -> object:
            if str(item) not in self.items:
                raise _ports.HostUnavailable(f"no item {item}")
            return self.items[str(item)]

        def search_items(terms: object = None, *, labels: object = None, fields: object = None,
                         limit: int = 100) -> object:
            found = [one for one in self.items.values()
                     if not terms or str(terms) in str(one["title"])]
            return {"items": found, "at_limit": False, "limit": limit}

        def comment(item: object, body: object) -> object:
            self.comments.setdefault(str(item), []).append({"author": "builder", "body": body})
            return {"item": item}

        def read_comments(item: object) -> object:
            if not self.reads:
                raise _ports.HostUnavailable("planted")
            return {"comments": self.comments.get(str(item), [])}

        def read_identity() -> object:
            return {"login": self.login}

        def set_state(item: object, status: object) -> object:
            self.moves.append((str(item), str(status)))
            self.items[str(item)]["status"] = status
            return self.items[str(item)]

        def create_item(title: object, body: object = "", **_more: object) -> object:
            number = str(int(UMBRELLA) + len(self.created))
            self.item(number, "Todo", str(title))
            self.created.append(number)
            return self.items[number]

        return _ports.Port(config.load(str(self.root)), _ports.port_spec(), adapter=_ports.Adapter({
            "read_item": read_item, "search_items": search_items, "comment": comment,
            "read_comments": read_comments, "read_identity": read_identity,
            "set_state": set_state, "create_item": create_item}))

    def do(self, what: str, *more: str) -> tuple[int, config.Block]:
        said = io.StringIO()
        named = [] if what == "open" else ["--run", self.run]
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            code = deploy_check.main(["--root", str(self.root), what, *named, *more],
                                     self.tracker())
        try:
            loaded: object = json.loads(said.getvalue())
            answer = config.as_block(config.as_value(loaded))
        except ValueError:
            answer = {"printed": said.getvalue()}
        if what == "open" and code == 0:
            self.run = config.as_text(answer["run"])
        self.asked = config.as_block(answer.get("question"))
        return code, answer

    def open(self) -> config.Block:
        return self.do("open", "--target", TARGET)[1]

    def record(self, item: str, verdicts: Mapping[str, str], *, bucket: str = "on_target",
               commit: Optional[str] = None) -> str:
        now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=5)
        rows: list[config.Value] = []
        for criterion, verdict in verdicts.items():
            row: config.Block = {"criterion": criterion, "bucket": bucket}
            if bucket == "no_referent":
                row["owner"] = verdict
            else:
                row.update({"reading": f"seen as {verdict}", "environment": "the target",
                            "instrument": "a request", "at": now.isoformat()})
            if bucket == "on_target":
                row["verdict"] = verdict
            rows.append(row)
        made = verify.record(config.load(str(self.root)), TARGET, item, {
            "criteria": rows, "parity": {"baseline": 1, "subject": 1}})
        loaded: object = json.loads(json.dumps(made, default=str))
        written = config.as_block(config.as_value(loaded))
        if commit:
            written["commit"] = commit
        at = self.where / f"record-{item}.json"
        at.write_text(json.dumps(written), encoding="utf-8")
        return str(at)

    def read(self, item: str, verdicts: Mapping[str, str], *, bucket: str = "on_target",
             commit: Optional[str] = None) -> tuple[int, config.Block]:
        return self.do("reading", "--item", item, "--record",
                       self.record(item, verdicts, bucket=bucket, commit=commit))

    def round(self, failing: Sequence[tuple[str, str]] = (), *,
              smoke_cause: str = "") -> config.Block:
        begun = self.do("items")[1]
        self.do("smoke")
        if smoke_cause:
            self.do("cause", "--is", smoke_cause, "--shown", "the log of the target")
        for one in config.as_blocks(begun.get("items")):
            item = config.as_text(one["item"])
            self.read(item, {two: FAIL if (item, two) in failing else PASS
                             for two in (LOADS, SAVES)})
        return self.do("close-round")[1]

    def file(self) -> None:
        self.item(UMBRELLA, "Todo", checks.title_for(TARGET))
        self.created.append(UMBRELLA)
        checks.created(str(self.root), self.run, UMBRELLA, SESSION, None)

    def fix(self, deploy: bool = True, tried: str = "the handler was changed") -> str:
        if not checks.load(str(self.root), self.run).get("umbrella"):
            self.file()
        self.do("tell")
        commit = self.commit()
        self.do("fix", "--commit", commit, "--tried", tried)
        if deploy:
            self.do("redeploy")
            self.serve(commit)
            self.do("redeployed")
        return commit

    def bodies(self, item: str) -> str:
        return "\n".join(str(one["body"]) for one in self.comments.get(item, []))


@contextlib.contextmanager
def environment(**values: Optional[str]) -> Iterator[None]:
    before = {name: os.environ.get(name) for name in values}
    try:
        for name, value in values.items():
            os.environ.pop(name, None)
            if value is not None:
                os.environ[name] = value
        yield
    finally:
        for name, value in before.items():
            os.environ.pop(name, None)
            if value is not None:
                os.environ[name] = value


@contextlib.contextmanager
def world(smoke: Optional[str] = PASSES, **stated: config.Value) -> Iterator[World]:
    with tempfile.TemporaryDirectory() as raw, environment(**{holder.SESSION_ENV: SESSION}):
        made = World(Path(raw), smoke, **stated)
        made.item("1")
        made.item("2")
        made.item("3", "Approved")
        made.deployed("1", "2", "3")
        yield made

#!/usr/bin/env python3
"""Draw the images a release of this repository is announced with, from its own commands' output.

It runs the commands of the copy in the working directory over a demo project it makes in a
temporary directory, and draws them as still SVGs into `MJOLNIR_OUT`: the demo project's part of
the adoption check, and an issue's timeline down to its notes on what is not known. A drawing that
leaves out some of the output ends on a line holding `[...]`. Nothing is drawn where the output
names a path of this machine. The last line printed is `captured: <version>`, read from that copy's
own manifest.

Usage:
    release_images.py              draw the images
    release_images.py --self-test  assert what is drawn, over this repository's own copy

Exit status: 0 the images were drawn, 1 a command failed or the suite did.
"""

from __future__ import annotations

import html
import json
import os
import re
import site
import subprocess
import sys
import tempfile
import textwrap
import xml.etree.ElementTree as ElementTree
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = "MJOLNIR_OUT"
PLUGIN = Path("plugins", "mjolnir")
MANIFEST = PLUGIN / ".claude-plugin" / "plugin.json"
ADOPTION = PLUGIN / "skills" / "adoption" / "scripts" / "adoption.py"
RUN_LOG = PLUGIN / "scripts" / "run_log.py"
EXAMPLE = PLUGIN / "config" / "examples" / "github-issues.yaml"
PLUGIN_ID = "mjolnir@mjolnir"
SECONDS = 120

DEMO = "tea-shop"
ISSUE = "42"
SESSION = "5e55104a"
MONTH = "2026-01"
CARRIERS = {"pick-a-ticket": "start", "open-the-change": "finish", "ship-it": "deploy"}
CALLS: tuple[tuple[str, str, str, int, str, int, str], ...] = (
    ("09:00:04", "skill", "start", 0, "started", 0, ""),
    ("09:00:09", "script", "claim.py take", 6120, "passed", 0, ""),
    ("09:00:31", "skill", "implement", 0, "started", 0, ""),
    ("09:01:02", "script", "research.py read", 240, "passed", 0, ""),
    ("09:19:47", "script", "local_tests.py run", 48300, "failed", 2, ""),
    ("09:24:10", "script", "local_tests.py run", 47100, "passed", 0, ""),
    ("09:25:02", "skill", "finish", 0, "started", 0, ""),
    ("09:25:20", "script", "local_checks.py run", 93400, "passed", 0, ""),
    ("09:27:06", "script", "open_change.py", 3900, "passed", 0, ""),
    ("09:27:20", "skill", "review", 0, "started", 0, ""),
    ("09:31:44", "hook", "enforce.py guard", 210, "refused", 0, "§ 18"),
    ("09:35:15", "script", "land.py", 5200, "passed", 0, ""),
)

COLUMNS = 112
FONT, ADVANCE, LEADING, PAD, BAR = 14, 8.43, 21, 22, 40
FACE = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
INK, DIM, GOOD, BAD, GROUND, EDGE = "#e6edf3", "#8b949e", "#56d364", "#ff7b72", "#0d1117", "#30363d"
VERSION = re.compile(r'"version": "([^"]+)"')
CUT = "[...]"
PATHS = re.compile(r"(?:^|[\s`'\"(\[=])((?:~|/[^\s/]+)/[^\s/]\S*)")
WORDS = re.compile(r"\S+(?: \S+)*")
LABEL = re.compile(r"^( {2}\S.{0,23}?)( {2,})(?=\S)")


class Failed(Exception):
    pass


def _ran(argv: list[str], home: Path) -> str:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CLAUDE", "MJOLNIR"))}
    env.update({"HOME": str(home), "CLAUDE_CONFIG_DIR": str(home / ".claude"),
                "MJOLNIR_SUITE": "1",
                "PATH": f"{home / 'bin'}{os.pathsep}{os.environ.get('PATH', os.defpath)}",
                "PYTHONPATH": site.getusersitepackages()})
    done = subprocess.run([sys.executable, *argv], capture_output=True, text=True, env=env,
                          timeout=SECONDS, check=False, cwd=home)
    if done.returncode != 0:
        raise Failed(f"`{' '.join(argv)}` exited {done.returncode}:\n{done.stdout}{done.stderr}")
    return done.stdout


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _project(copy: Path, home: Path) -> Path:
    project = home / DEMO
    _write(project / ".claude" / "mjolnir.yaml", (copy / EXAMPLE).read_text(encoding="utf-8"))
    for name in CARRIERS:
        _write(project / ".claude" / "skills" / name / "SKILL.md", f"---\nname: {name}\n---\n")
    known: dict[str, dict[str, str]] = {"mjolnir": {"installLocation": str(copy)}}
    _write(home / ".claude" / "plugins" / "known_marketplaces.json", json.dumps(known))
    _write(home / ".claude" / "settings.json", '{"enabledPlugins": {"' + PLUGIN_ID + '": true}}')
    _write(home / "carriers.yaml", "carriers:\n" + "".join(
        f"  {name}: {{ role: {role} }}\n" for name, role in CARRIERS.items()))
    _write(home / "bin" / "npm", "#!/bin/sh\nexit 0\n")
    (home / "bin" / "npm").chmod(0o755)
    subprocess.run(["git", "init", "--quiet", str(project)], check=True)
    return project


def adoption(copy: Path, home: Path, project: Path) -> str:
    return _ran([str(copy / ADOPTION), str(project), "--carriers", str(home / "carriers.yaml"),
                 "--no-host"], home)


def _marked(kept: str, said: str) -> str:
    return kept if kept.split() == said.split() else f"{kept}\n{CUT}"


def verdict(said: str) -> str:
    blocks = [block for block in said.split("\n\n") if block.startswith(DEMO + "\n")]
    if len(blocks) != 1:
        raise Failed(f"the adoption check printed {len(blocks)} parts for the demo project")
    return _marked(blocks[0], said)


def opening(said: str) -> str:
    return _marked(said.split("\nNot known:")[0].rstrip(), said)


def timeline(copy: Path, home: Path, project: Path) -> str:
    kept = project / ".git" / "mjolnir" / "records" / "runs" / MONTH
    lines: list[str] = []
    for number, (at, kind, name, took, result, status, reason) in enumerate(CALLS, 1):
        record: dict[str, object] = {
            "n": number, "at": f"{MONTH}-15T{at}.000Z", "ms": took, "kind": kind, "name": name,
            "session": SESSION, "item": ISSUE, "result": result, "status": status,
            "reason": reason, "agent": "", "call": "",
            "event": "PreToolUse" if kind == "hook" else ""}
        lines.append(json.dumps(record))
    _write(kept / f"{SESSION}.jsonl", "\n".join(lines) + "\n")
    _write(kept / f"{SESSION}.counts.json", '{"lines": ' + str(len(lines)) + "}")
    return _ran([str(copy / RUN_LOG), "show", "--item", ISSUE, "--root", str(project)], home)


def rows(text: str) -> list[str]:
    found: list[str] = []
    for line in text.splitlines():
        label = LABEL.match(line)
        hang = " " * (label.end() if label else 4)
        found += textwrap.wrap(line, COLUMNS, subsequent_indent=hang, drop_whitespace=True,
                               break_on_hyphens=False) or [""]
    return found


def _coloured(row: str) -> list[tuple[str, str]]:
    if row.startswith("!"):
        return [(row, BAD)]
    label = LABEL.match(row)
    if label is None:
        return [(row, INK)]
    rest = row[label.end():]
    return [(label[0], DIM), (rest, GOOD if rest.startswith(("READY", "yes ")) else INK)]


def drawn(title: str, text: str) -> str:
    listed = rows(text)
    width = round(max(len(row) for row in [*listed, title]) * ADVANCE) + 2 * PAD
    height = BAR + PAD + len(listed) * LEADING + PAD // 2
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
        f'height="{height}" role="img" aria-labelledby="t">',
        f'<title id="t">{html.escape(title)}</title>',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" '
        f'fill="{GROUND}" stroke="{EDGE}"/>',
        *(f'<circle cx="{PAD + 18 * at}" cy="20" r="6" fill="{colour}"/>'
          for at, colour in enumerate(("#ff5f56", "#ffbd2e", "#27c93f"))),
        f'<g font-family="{FACE}" font-size="{FONT}">',
        f'<text class="title" x="{width // 2}" y="25" text-anchor="middle" fill="{DIM}">{html.escape(title)}'
        "</text>",
    ]
    for at, row in enumerate(listed):
        column = 0
        for said, colour in _coloured(row):
            parts += [f'<text x="{PAD + (column + one.start()) * ADVANCE:.1f}" '
                      f'y="{BAR + PAD + at * LEADING}" fill="{colour}">{html.escape(one[0])}</text>'
                      for one in WORDS.finditer(said)]
            column += len(said)
    return "\n".join([*parts, "</g>", "</svg>", ""])


def _version(copy: Path) -> str:
    stated = VERSION.search((copy / MANIFEST).read_text(encoding="utf-8"))
    if stated is None:
        raise Failed(f"{MANIFEST} states no version")
    return str(stated[1])


def draw(copy: Path, out: Path) -> str:
    with tempfile.TemporaryDirectory(prefix="mjolnir-demo-") as where:
        home = Path(os.path.realpath(where))
        project = _project(copy, home)
        images = {"adoption.svg": ("Can this project adopt the loop?",
                                   verdict(adoption(copy, home, project)))}
        if (copy / RUN_LOG).is_file():
            images["timeline.svg"] = ("What a session did for one issue",
                                      opening(timeline(copy, home, project)))
    for name, (_, text) in images.items():
        if found := PATHS.search(text):
            raise Failed(f"{name} would show a path of this machine, {str(found[1])!r}")
    for name, (title, text) in images.items():
        (out / name).write_text(drawn(title, text), encoding="utf-8")
    return _version(copy)


def _shown(path: Path) -> list[str]:
    root = ElementTree.fromstring(path.read_text(encoding="utf-8"))
    return ["".join(one.itertext()) for one in root.iter("{http://www.w3.org/2000/svg}text")
            if one.get("class") != "title"]


def _stated() -> tuple[object, object, object]:
    sys.path.insert(0, str(ROOT / PLUGIN / "scripts"))
    import config  # noqa: PLC0415

    facet = config.load(str(ROOT)).release()
    block = config.as_block(facet.get("announce")) if facet is not None else {}
    return (block.get("readme"), block.get("page"),
            config.as_block(block.get("images")).get("command"))


def _planted_copy(where: Path, version: str) -> Path:
    copy = where / "copy"
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", str(PLUGIN)],
                             capture_output=True, text=True, check=True).stdout.split("\0")
    for name in filter(None, tracked):
        (copy / name).parent.mkdir(parents=True, exist_ok=True)
        (copy / name).write_bytes((ROOT / name).read_bytes())
    manifest = copy / MANIFEST
    manifest.write_text(re.sub(r'"version": "[^"]+"', f'"version": "{version}"',
                               manifest.read_text(encoding="utf-8")), encoding="utf-8")
    return copy


def self_test() -> int:
    failures = 0

    def check(label: str, good: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if good else 'FAIL'}  {label}" + ("" if good else f"\n        {detail}"))
        failures += not good

    with tempfile.TemporaryDirectory(prefix="mjolnir-images-") as scratch:
        where = Path(os.path.realpath(scratch))
        copy, out = _planted_copy(where, "9.8.7"), where / "out"
        out.mkdir()
        env = {**os.environ, OUT: str(out)}

        def run(**more: str) -> tuple[int, str, str]:
            for one in out.iterdir():
                one.unlink()
            done = subprocess.run([sys.executable, str(Path(__file__).resolve())], cwd=copy,
                                  env={**env, **more}, capture_output=True, text=True, check=False)
            return done.returncode, done.stdout, done.stderr

        code, said, wrong = run()
        check("both images are drawn", code == 0 and sorted(one.name for one in out.iterdir())
              == ["adoption.svg", "timeline.svg"], said + wrong)
        check("c3: the version is the working directory's copy's, not this script's",
              said.splitlines()[-1:] == ["captured: 9.8.7"], said)
        home = where / "again"
        home.mkdir()
        project = _project(copy, home)
        for name, text, last in (
                ("adoption.svg", adoption(copy, home, project), "VERDICT READY"),
                ("timeline.svg", timeline(copy, home, project), "land.py")):
            shown = " ".join(" ".join(_shown(out / name)).split())
            kept = shown.removesuffix(f" {CUT}")
            check(f"{name} shows an unbroken part of what the command printed, and marks the cut",
                  kept != shown and kept in " ".join(text.split()) and last in kept, shown)
            drawing = (out / name).read_text(encoding="utf-8")
            check(f"{name} is still, titled, and names no path of this machine",
                  not re.search(r"<(script|animate|set|foreignObject|image)\b", drawing)
                  and "<title" in drawing
                  and not any(one in drawing for one in (scratch, str(where), str(ROOT),
                                                         os.path.expanduser("~"), "/var/", "/tmp/")),
                  drawing[:2000])
        check("the whole of an output is drawn without the mark",
              opening("one\n  two\n") == "one\n  two", opening("one\n  two\n"))
        first = (out / "adoption.svg").read_text(encoding="utf-8")
        code, said, wrong = run(PATH="/usr/bin:/bin")
        check("what is installed on this machine does not change the image",
              code == 0 and (out / "adoption.svg").read_text(encoding="utf-8") == first, said + wrong)
        under = where / "under"
        under.mkdir()
        (under / "CLAUDE.md").write_text("rules\n", encoding="utf-8")
        code, said, wrong = run(TMPDIR=str(under))
        check("an output naming a path of this machine draws nothing and names the path",
              code == 1 and str(under / "CLAUDE.md") in wrong and not list(out.iterdir()), said + wrong)
        (copy / RUN_LOG).unlink()
        (copy / ADOPTION).write_text(f"print('{DEMO}\\n  VERDICT  READY')\n", encoding="utf-8")
        code, said, wrong = run()
        check("a version with no timeline command gets the first image alone",
              code == 0 and [one.name for one in out.iterdir()] == ["adoption.svg"]
              and said.splitlines()[-1:] == ["captured: 9.8.7"], said + wrong)
        (copy / ADOPTION).write_text("raise SystemExit('a planted failure')\n", encoding="utf-8")
        code, said, wrong = run()
        check("a command that fails fails the script, which names it and draws nothing",
              code == 1 and "a planted failure" in wrong and "captured:" not in said
              and not list(out.iterdir()), said + wrong)

    stated = _stated()
    check("c12: this repository's configuration states the section, the images and the page",
          stated == ("README.md", True, 'python3 "$MJOLNIR_CODE_ROOT/tools/release_images.py"'),
          str(stated))
    print(f"\n{failures} assertion(s) did not hold." if failures else "\nEvery assertion held.")
    return 1 if failures else 0


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    out = os.environ.get(OUT, "")
    if argv or not out:
        print(__doc__, file=sys.stderr)
        return 1
    try:
        version = draw(Path.cwd(), Path(out))
    except (Failed, OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"captured: {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

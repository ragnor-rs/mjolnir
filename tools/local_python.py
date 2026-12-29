#!/usr/bin/env python3
"""Build the Python environment this repository's checks run in, and print its `bin` directory.

The interpreter is the version `.python-version` states, and the packages are the ones the
workflows install, read out of `.github/workflows`: each version stays stated there alone. The
environment is kept under `MJOLNIR_LOCAL_STORE`, or under the clone's own git directory where that
is unset, and built again only when the version, a pin or `_reads.py` changes, the module that
records what a check opens.

Usage:
    local_python.py              build it where it is not built, and print the directory
    local_python.py --self-test  assert how it is built, over planted repositories

Exit status: 0 the directory was printed, 1 the suite failed, 2 it could not be built, with why.
"""

from __future__ import annotations

import fcntl
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Callable, Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = "MJOLNIR_LOCAL_STORE"
MARKER = "installed"
OBSERVER = os.path.join("plugins", "mjolnir", "scripts", "_reads.py")
INSTALLS = re.compile(r"-m pip install\s+(?P<rest>.+)$", re.MULTILINE)
PIN = re.compile(r"[\"']?(?P<name>[A-Za-z0-9._-]+)==(?P<version>[A-Za-z0-9.+!_-]+)[\"']?")
VERSION = re.compile(r"^3\.\d+$")

Install = Callable[[str, str, List[str], str], None]


class CannotBuild(Exception):
    pass


def stated_version(root: str) -> str:
    try:
        with open(os.path.join(root, ".python-version"), encoding="utf-8") as handle:
            version = handle.read().strip()
    except OSError as error:
        raise CannotBuild(f".python-version could not be read: {error}") from error
    if not VERSION.match(version):
        raise CannotBuild(f".python-version states {version!r}, which is no 3.N version")
    return version


def stated_pins(root: str) -> List[str]:
    directory = os.path.join(root, ".github", "workflows")
    pins: Dict[str, str] = {}
    for name in sorted(os.listdir(directory)):
        if not name.endswith((".yml", ".yaml")):
            continue
        with open(os.path.join(directory, name), encoding="utf-8") as handle:
            text = handle.read()
        for line in INSTALLS.finditer(text):
            installed: str = line.group("rest")
            for pin in PIN.finditer(installed):
                name_said: str = pin.group("name")
                version: str = pin.group("version")
                package = name_said.lower()
                if pins.setdefault(package, version) != version:
                    raise CannotBuild(f"the workflows pin {package} at {pins[package]} and at "
                                      f"{version}, and one environment holds one of them")
    return [f"{package}=={pins[package]}" for package in sorted(pins)]


def interpreter(version: str) -> str:
    asks = "import sys; print('%d.%d' % sys.version_info[:2])"
    for name in (f"python{version}", "python3", "python"):
        found = shutil.which(name)
        if found is None:
            continue
        ran = subprocess.run([found, "-c", asks], capture_output=True, text=True, check=False)
        if ran.returncode == 0 and ran.stdout.strip() == version:
            return found
    raise CannotBuild(f"Python {version}, which .python-version states, is not installed on this "
                      f"machine: no `python{version}` or `python3` of that version is on PATH")


def _ran(*words: str) -> None:
    ran = subprocess.run(list(words), capture_output=True, text=True, check=False)
    if ran.returncode != 0:
        said = " ".join((ran.stderr.strip() or ran.stdout.strip()).split())
        raise CannotBuild(f"`{' '.join(words[:4])}` exited {ran.returncode}: {said[-400:]}")


def install(python: str, at: str, pins: List[str], observer: str) -> None:
    _ran(python, "-m", "venv", at)
    if pins:
        _ran(os.path.join(at, "bin", "python3"), "-m", "pip", "install", "--quiet",
             "--disable-pip-version-check", *pins)
    _ran(os.path.join(at, "bin", "python3"), observer, "--install")


def store_of(root: str) -> str:
    stated = os.environ.get(STORE)
    if stated:
        return stated
    ran = subprocess.run(["git", "-C", root, "rev-parse", "--git-common-dir"],
                         capture_output=True, text=True, check=False)
    if ran.returncode != 0:
        raise CannotBuild(f"{root} is in no git repository and {STORE} is unset")
    return os.path.join(os.path.abspath(os.path.join(root, ran.stdout.strip())), "mjolnir", "local")


def build(root: str, store: str, installs: Install = install) -> str:
    version, pins = stated_version(root), stated_pins(root)
    python = interpreter(version)
    observer = os.path.join(root, OBSERVER)
    try:
        with open(observer, "rb") as handle:
            recorded = hashlib.sha256(handle.read()).hexdigest()
    except OSError as error:
        raise CannotBuild(f"{OBSERVER} could not be read: {error}") from error
    key = hashlib.sha256("\n".join(
        [os.path.realpath(python), version, *pins, recorded]).encode("utf-8"))
    at = os.path.join(store, "python", f"{version}-{key.hexdigest()[:16]}")
    marker = os.path.join(at, MARKER)
    if not os.path.exists(marker):
        os.makedirs(os.path.dirname(at), exist_ok=True)
        with open(f"{at}.lock", "a", encoding="utf-8") as held:
            fcntl.flock(held.fileno(), fcntl.LOCK_EX)
            if not os.path.exists(marker):
                shutil.rmtree(at, ignore_errors=True)
                installs(python, at, pins, observer)
                with open(marker, "w", encoding="utf-8") as out:
                    out.write("\n".join(pins) + "\n")
    return os.path.join(at, "bin")


def self_test() -> int:
    failures = 0

    def check(name: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        failures += 0 if ok else 1

    def refused(root: str, store: str, fragment: str) -> bool:
        try:
            build(root, store, planted)
        except CannotBuild as error:
            return fragment in str(error)
        return False

    here = f"{sys.version_info.major}.{sys.version_info.minor}"
    with tempfile.TemporaryDirectory() as scratch:
        log = os.path.join(scratch, "installs")

        def planted(_python: str, at: str, pins: List[str], _observer: str) -> None:
            if os.path.exists(at):
                raise CannotBuild("a leftover directory was built over")
            os.makedirs(os.path.join(at, "bin"))
            time.sleep(0.3)
            with open(log, "a", encoding="utf-8") as out:
                out.write(" ".join(pins) + "\n")

        def installed() -> List[str]:
            with open(log, encoding="utf-8") as handle:
                return handle.read().splitlines()

        def a_repository(name: str, version: str, *pins: str) -> str:
            root = os.path.join(scratch, name)
            os.makedirs(os.path.join(root, ".github", "workflows"))
            with open(os.path.join(root, ".python-version"), "w", encoding="utf-8") as out:
                out.write(version + "\n")
            os.makedirs(os.path.dirname(os.path.join(root, OBSERVER)))
            with open(os.path.join(root, OBSERVER), "w", encoding="utf-8") as out:
                out.write("OBSERVER = 1\n")
            for number, pin in enumerate(pins):
                path = os.path.join(root, ".github", "workflows", f"{number}.yml")
                with open(path, "w", encoding="utf-8") as out:
                    out.write(f'        run: python3 -m pip install --quiet "{pin}"\n')
            return root

        root = a_repository("one", here, "a-checker==1.0", "a-parser==2.0", "a-parser==2.0")
        store = os.path.join(scratch, "store")
        bin_directory = build(root, store, planted)
        check("the pins of every workflow are installed, each once",
              installed() == ["a-checker==1.0 a-parser==2.0"], installed())
        check("the directory printed is the environment's own", os.path.isdir(bin_directory))
        build(root, store, planted)
        check("a built environment is not built again", len(installed()) == 1, installed())
        os.unlink(os.path.join(os.path.dirname(bin_directory), MARKER))
        build(root, store, planted)
        check("one left half built is cleared and built again", len(installed()) == 2, installed())
        moved = a_repository("moved", here, "a-checker==1.1", "a-parser==2.0")
        check("a changed pin gives another environment",
              build(moved, store, planted) != bin_directory)

        with open(os.path.join(root, OBSERVER), "a", encoding="utf-8") as out:
            out.write("OBSERVER = 2\n")
        check("a changed observer gives another environment",
              build(root, store, planted) != bin_directory)

        both = os.path.join(scratch, "both")
        before = len(installed())
        children: List[int] = []
        for _ in range(2):
            child = os.fork()
            if child == 0:
                try:
                    build(root, both, planted)
                    os._exit(0)
                except CannotBuild:
                    os._exit(1)
            children.append(child)
        ended = [os.waitpid(child, 0)[1] for child in children]
        check("two builders at once install once", ended == [0, 0]
              and len(installed()) == before + 1, (ended, installed()))

        check("a version this machine lacks is refused by name",
              refused(a_repository("absent", "3.999"), store, "Python 3.999"))
        check("two pins of one package are refused, naming both",
              refused(a_repository("torn", here, "a-checker==1.0", "a-checker==2.0"), store,
                      "1.0 and at 2.0"))
        check("a version file that states no version is refused",
              refused(a_repository("blank", "latest"), store, "no 3.N version"))
    top = os.path.dirname(HERE)
    pins = stated_pins(top)
    check("this repository's own workflows pin its type checker",
          any(pin.startswith("mypy==") for pin in pins), pins)
    print(f"{failures} failed" if failures else "every case holds")
    return 1 if failures else 0


def main(argv: List[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    if argv:
        print((__doc__ or "").strip(), file=sys.stderr)
        return 2
    try:
        root = os.path.dirname(HERE)
        print(build(root, store_of(root)))
    except (CannotBuild, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

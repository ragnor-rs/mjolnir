#!/usr/bin/env python3
"""Record what a Python program opens and starts, for the reuse of a passed check (schema.md § 18).

The Python a project's checks run in loads this module as it starts. With `MJOLNIR_READS` naming a
folder, each process writes there what it opens and which programs it starts; with it unset, the
module does nothing.

Usage:
    _reads.py --install   put it into the Python that runs this command
    _reads.py --identity  print what names that Python: its version, its packages and this module

Exit status: 0 done, 2 the usage was wrong or the file could not be written.
"""

from __future__ import annotations

import _thread
import os
import sys
import time

FOLDER = "MJOLNIR_READS"
MODULE = "_mjolnir_reads"
START, READ, WROTE, RUN, PYTHON, DOUBT = "start", "read", "wrote", "run", "python", "doubt"
LOADED, RAN = "loaded", "ran"
LOADERS = ("<frozen importlib", "<frozen zipimport", "<none>")
PYTHONS = ("python", "python2", "python3")
UNNAMED = ("<", "/dev/")
THIS_MACHINE = ("127.", "::1", "localhost")
BEGAN = "environment"


def is_python(program: str) -> bool:
    name = os.path.basename(program)
    return (name in PYTHONS or name.startswith("python3.") and name[8:].isdigit()
            or bool(sys.executable) and program == sys.executable)


class Watch:
    def __init__(self, folder: str) -> None:
        self.folder = folder
        self.token = os.urandom(6).hex()
        self.busy: set[int] = set()
        self.said: set[tuple[str, str]] = set()
        self.began = self._began()
        self.say(START, str(os.getppid()), sys.orig_argv if sys.version_info >= (3, 10) else [])

    def _began(self) -> set[str]:
        path = os.path.join(self.folder, BEGAN)
        try:
            number = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            with open(path, "rb") as handle:
                return set(os.fsdecode(handle.read()).split("\0"))
        given = [f"{key}={value}" for key, value in os.environ.items()]
        with open(number, "wb") as out:
            out.write(os.fsencode("\0".join(given)))
        return set(given)

    def say(self, *fact: object) -> None:
        path = os.path.join(self.folder, f"{os.getpid()}-{self.token}")
        number = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(number, (ascii((time.monotonic_ns(), *fact)) + "\n").encode("ascii"))
        finally:
            os.close(number)

    def opened(self, path: object, kind: str = READ) -> None:
        if not isinstance(path, (str, bytes, os.PathLike)):
            return
        said = os.fsdecode(path)
        if not said or said.startswith(UNNAMED):
            return
        fact = (kind, os.path.abspath(said))
        if fact not in self.said:
            self.said.add(fact)
            self.say(fact[0], os.path.realpath(fact[1]))

    def started(self, program: object, arguments: object, at: object, told: object) -> None:
        words = ([os.fsdecode(one) for one in arguments
                  if isinstance(one, (str, bytes, os.PathLike))]
                 if isinstance(arguments, (list, tuple)) else [str(arguments)])
        name = (os.fsdecode(program) if isinstance(program, (str, bytes, os.PathLike))
                else words[0] if words else "")
        directory = (os.path.abspath(os.fsdecode(at)) if isinstance(at, (str, bytes, os.PathLike))
                     else os.getcwd())
        given = {os.fsdecode(key): os.fsdecode(value) for key, value in told.items()
                 } if isinstance(told, dict) else dict(os.environ)
        if is_python(name):
            self.say(PYTHON, name)
            if given.get(FOLDER) != self.folder:
                self.say(DOUBT, f"`{name}` was started without the setting that records it")
            return
        added = sorted({f"{key}={value}" for key, value in given.items()} - self.began)
        self.say(RUN, name, words, os.path.realpath(directory), added)

    def heard(self, event: str, given: tuple[object, ...]) -> None:
        if event == "open":
            flags = given[2] if isinstance(given[2], int) else 0
            access = flags & os.O_ACCMODE
            made = access != os.O_RDONLY and bool(flags & (os.O_TRUNC | os.O_EXCL))
            if made or access != os.O_WRONLY:
                self.opened(given[0], WROTE if made else
                            LOADED if _caller().startswith(LOADERS) else READ)
        elif event == "exec":
            named: object = getattr(given[0], "co_filename", None)
            self.opened(named, LOADED)
        elif event == "cpython.run_file":
            self.opened(given[0], RAN)
        elif event in ("os.link", "os.symlink", "sqlite3.connect"):
            self.opened(given[0])
        elif event == "import":
            self.opened(given[1], LOADED)
        elif event == "ctypes.dlopen":
            if isinstance(given[0], (str, bytes)) and os.sep in os.fsdecode(given[0]):
                self.opened(given[0])
        elif event == "subprocess.Popen":
            self.started(given[0], given[1], given[2], given[3])
        elif event == "os.posix_spawn":
            caller = sys._getframe(2).f_code.co_filename  # noqa: SLF001
            if os.path.basename(caller) != "subprocess.py":
                self.started(given[0], given[1], None, given[2])
        elif event == "os.exec":
            self.started(given[0], given[1], None, given[2])
        elif event == "os.system":
            self.started("/bin/sh", ["/bin/sh", "-c", given[0]], None, None)
        elif event in ("socket.connect", "socket.sendto", "socket.sendmsg"):
            address: object = given[1]
            if isinstance(address, tuple) and not str(address[0]).startswith(THIS_MACHINE):
                self.say(DOUBT, "it reached another machine")

    def hook(self, event: str, given: tuple[object, ...]) -> None:
        if event not in HEARD:
            return
        thread = _thread.get_ident()
        if thread in self.busy:
            return
        self.busy.add(thread)
        try:
            self.heard(event, given)
        except Exception as error:  # noqa: BLE001
            self.say(DOUBT, f"{type(error).__name__} while recording {event}")
        finally:
            self.busy.discard(thread)


HEARD = frozenset(("open", "exec", "cpython.run_file", "os.link", "os.symlink", "sqlite3.connect",
                   "subprocess.Popen", "os.posix_spawn", "os.exec", "os.system",
                   "socket.connect", "socket.sendto", "socket.sendmsg", "import", "ctypes.dlopen"))


def _caller() -> str:
    try:
        return sys._getframe(3).f_code.co_filename  # noqa: SLF001
    except ValueError:
        return "<none>"


def _packages() -> str:
    import sysconfig  # noqa: PLC0415

    return sysconfig.get_paths()["purelib"]


def identity() -> str:
    import hashlib  # noqa: PLC0415
    import sysconfig  # noqa: PLC0415

    with open(__file__, "rb") as handle:
        observer = hashlib.sha256(handle.read()).hexdigest()
    packages = sorted(name for name in os.listdir(_packages()) if name.endswith(".dist-info"))
    library = [sysconfig.get_paths()[name] for name in ("stdlib", "platstdlib")]
    return ascii((sys.version, os.path.realpath(sys.executable), sys.prefix, sys.base_prefix,
                  *library, packages, observer))


def install() -> None:
    with open(__file__, "rb") as handle:
        source = handle.read()
    at = _packages()
    with open(os.path.join(at, f"{MODULE}.py"), "wb") as module:
        module.write(source)
    with open(os.path.join(at, f"{MODULE}.pth"), "w", encoding="utf-8") as start:
        start.write(f"import {MODULE}\n")


def main(argv: list[str]) -> int:
    if argv == ["--install"]:
        try:
            install()
        except OSError as error:
            print(str(error), file=sys.stderr)
            return 2
        return 0
    if argv == ["--identity"]:
        print(identity())
        return 0
    print((__doc__ or "").strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
elif __name__ == MODULE and os.environ.get(FOLDER):
    sys.addaudithook(Watch(os.environ[FOLDER]).hook)

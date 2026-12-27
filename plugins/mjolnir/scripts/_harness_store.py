from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config  # noqa: E402

# ⛔ **No path on anybody's machine is written here.** The store sits under the
# harness's own configuration directory, which is read out of the environment
# rather than spelled out: `CLAUDE_CONFIG_DIR` where the shell holds it -- the
# harness's own relocation of that directory -- and the home directory the
# project states it hands a role (§ 14) otherwise. ⚠️ What stays a literal is the
# harness's own two directory names, which are a convention like the slug rule
# below rather than a value belonging to a machine.
CONFIG_DIR = config.HARNESS_CONFIG_DIR
HOME = "HOME"
HARNESS_DIR = config.HARNESS_DIR
SESSIONS_UNDER = config.HARNESS_STORE


def harness_dir() -> Path | None:
    """The harness's own configuration directory, or None where neither name resolves."""
    stated = os.environ.get(CONFIG_DIR)
    if isinstance(stated, str) and stated.strip():
        return Path(stated.strip())
    home = os.environ.get(HOME)
    if isinstance(home, str) and home.strip():
        return Path(home.strip()) / HARNESS_DIR
    return None

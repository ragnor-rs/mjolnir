from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config as reader  # noqa: E402

# An agent id as the harness spells one: letters, digits, `-` and `_`. ⛔ Nothing
# wider, since the id names a file in the store the hook writes (§ 49).
AGENT_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def claims_digest(document: reader.Block) -> str:
    """A digest of what the critic itself wrote: its use, head, criterion, areas and findings.

    ⛔ Without what the dispatching role adds afterwards -- each finding's
    `reproduction` and the document's `agent` -- so the critic's own answer, as
    the harness saw it end, and the file the role kept of it answer the same
    digest (§ 49).
    """
    written: reader.Block = {key: document.get(key) for key in ("use", "head", "criterion", "areas")
                             if key in document}
    written["findings"] = [{key: value for key, value in finding.items() if key != "reproduction"}
                           for finding in _findings(document)]
    return hashlib.sha256(json.dumps(written, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def _findings(document: reader.Block) -> list[reader.Block]:
    return reader.as_blocks(document.get("findings"))

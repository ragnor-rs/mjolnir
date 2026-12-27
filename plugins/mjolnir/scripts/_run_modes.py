from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config as reader  # noqa: E402

CITATION = "§ 50"
ROLES: dict[str, str] = {"implement": "implement", "gate": "finish", "critics": "review"}
SKILL_CARRIER = "skill"


class OrchestrateError(Exception):
    """A request this carrier refuses."""


def _legs_enterable(data: reader.Block, why: str) -> None:
    """Refuse a running pipeline over a role no leg can enter.

    ⛔ A leg invokes its role's skill, so a role the project carries any other way -- a command
    or a hook of its own -- is one no leg can enter. Refused rather than replaced by the
    toolkit's skill: which carrier a leg runs through is `carriers`'s answer (§ 7).
    """
    carriers = reader.as_block(data.get("carriers"))
    for role in ROLES.values():
        stated = carriers.get(role)
        if stated is not None and stated != SKILL_CARRIER:
            raise OrchestrateError(
                f"{why}, and `carriers.{role}` is `{stated}`: a leg enters its role through the "
                f"role's skill, so a role carried as a `{stated}` is one no leg can enter. State "
                f"`orchestration.item: none`, or carry the role as a skill ({CITATION}).")


GROUPING_CITATION = "§ 51"
MODES: tuple[str, ...] = ("none", "workflow")
DEFAULT_MODE = "none"
MODE_PATH = "orchestration.milestone"
WIDTH_PATH = "orchestration.width"
DEFAULT_WIDTH = 1


class MilestoneError(Exception):
    """A request § 51 refuses, named so the role can fix it."""


def width(resolved: reader.Config) -> int:
    """How many item pipelines one link runs at once: one where the project states nothing."""
    stated = resolved.get(WIDTH_PATH)
    return stated if isinstance(stated, int) and not isinstance(stated, bool) else DEFAULT_WIDTH


def decide(resolved: reader.Config) -> reader.Block:
    """Whether the project runs a grouping's items as a set, through what, and how wide."""
    stated = resolved.get(MODE_PATH)
    held_back = [path for path in resolved.undeclared()
                 if path in ("orchestration", MODE_PATH)]
    if held_back:
        mode, why = DEFAULT_MODE, (f"`{held_back[0]}` is a key the surface declares nowhere yet, "
                                   "so it resolves nothing")
    elif stated in (None, DEFAULT_MODE):
        mode, why = DEFAULT_MODE, (f"the project states `{MODE_PATH}: none`" if stated else
                                   f"the project states no `{MODE_PATH}`")
    elif stated not in MODES:
        raise MilestoneError(f"`{MODE_PATH}` is {stated!r}, which is none of {', '.join(MODES)} "
                             f"({GROUPING_CITATION}).")
    else:
        mode, why = str(stated), f"the project states `{MODE_PATH}: {stated}`"
    if mode == DEFAULT_MODE:
        return {"mode": mode, "runs": False, "width": width(resolved),
                "reason": f"{why}; items are started one at a time, from the ordering (§ 12, "
                          f"{GROUPING_CITATION})."}
    if not resolved.groupings:
        raise MilestoneError(f"{why}, and the project plans its items into no grouping "
                             f"(`work_item.grouping.carrier: none`), so there is no set to run. "
                             f"State `{MODE_PATH}: none`, or carry a grouping (§ 4.8, {GROUPING_CITATION}).")
    try:
        _legs_enterable(resolved.data, why)
    except OrchestrateError as error:
        raise MilestoneError(str(error)) from error
    count = width(resolved)
    return {"mode": mode, "runs": True, "width": count,
            "reason": f"{why}; each link of the chain is one workflow running at most {count} "
                      f"item pipeline(s) side by side, and stops at every ask ({GROUPING_CITATION})."}

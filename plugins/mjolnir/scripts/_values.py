from __future__ import annotations

import sys
from datetime import date
from types import ModuleType
from typing import TypedDict, Union

# A configuration, a surface fence and every layer beside them arrive as YAML,
# and what the parser hands back is untyped. `Value` is the shape every such
# value has once `as_value` has walked it, and `Block` is a mapping of them --
# the shape of `Config.data` and of every block read out of it. A reader
# narrows a `Value` with `isinstance` where it reads one. ⚠️ `date` is in the
# union because YAML reads an unquoted ISO date as one and this reader has
# always passed it through untouched.
Value = Union[None, bool, int, float, str, date, "list[Value]", "dict[str, Value]"]
Block = dict[str, Value]


class Facts(TypedDict):
    """What `surface_facts` reads off the surface, keyed by the kind of marker."""

    defaults: dict[str, Value]
    enums: dict[str, list[str]]
    lists: dict[str, list[str]]
    required: dict[str, str]
    required_when: dict[tuple[str, str, str], str]
    absent_reason: dict[str, str]
    private: dict[str, str]
    private_blocks: dict[str, str]
    unread: dict[str, str]
    suggested: dict[str, Value]
    procedure: dict[str, str]
    ports: dict[str, tuple[str, str]]
    per_root: list[str]
    declared: set[str]


def as_value(loaded: object) -> Value:
    """A parsed YAML document as a `Value`: the same values, typed.

    ⚠️ Keys are handed on as the parser read them. Every path in this module
    addresses a key as text, and YAML reads a bare `on:`, `yes:` or a numeral as
    a boolean or a number: the validators refuse such a key by name, quoting it
    as Python prints it, so it is passed through rather than respelled here,
    where the refusal would lose the distinction. Anything the union does not
    hold -- a set, bytes, a tagged object -- is a ValueError naming its type,
    which a configuration never carries and a reader must not pass through as if
    it were a value.
    """
    if loaded is None or isinstance(loaded, (bool, int, float, str, date)):
        return loaded
    if isinstance(loaded, list):
        items: list[object] = loaded
        return [as_value(item) for item in items]
    if isinstance(loaded, dict):
        pairs: dict[str, object] = loaded
        return {key: as_value(item) for key, item in pairs.items()}
    raise ValueError(f"a parsed value of type {type(loaded).__name__} is not a configuration value")


def as_block(value: Value) -> Block:
    """`value` where it is a mapping, else an empty one -- for a read past validation."""
    return value if isinstance(value, dict) else {}


def as_list(value: Value) -> list[Value]:
    """`value` where it is a list, else an empty one -- for a read past validation."""
    return value if isinstance(value, list) else []


def as_text(value: Value) -> str:
    """`value` where it is a string, else an empty one -- for a read past validation."""
    return value if isinstance(value, str) else ""


def as_texts(value: Value) -> list[str]:
    """The strings in `value` where it is a list, in order; anything else reads as none."""
    return [item for item in as_list(value) if isinstance(item, str)]


def as_blocks(value: Value) -> list[Block]:
    """The mappings in `value` where it is a list, in order; anything else reads as none."""
    return [item for item in as_list(value) if isinstance(item, dict)]


def _yaml() -> ModuleType:
    """PyYAML, or a stop naming the install that is missing.

    ⛔ Reached through here rather than imported at module load, because one
    question `config.py` answers needs no parser at all: whether a project
    states a configuration is a path, and it is what every hook carrier asks
    before it does anything. A missing library stopping the interpreter as the
    reader is imported would make a carrier fall silent in a project that *is*
    configured -- the one answer that rule may never produce -- so the stop
    happens where a parse is actually needed.
    """
    try:
        import yaml  # noqa: PLC0415 -- deliberately not at module load; see above
    except ModuleNotFoundError:  # pragma: no cover - environment, not logic
        sys.exit(
            "config.py needs PyYAML to read a project's configuration.\n"
            "Install it with: python3 -m pip install pyyaml"
        )
    return yaml


class ConfigError(Exception):
    """A configuration this reader refuses, with the offending key named.

    `key` is the dotted path, so a caller can report the key without parsing
    the message back out of the string.
    """

    def __init__(self, key: str, message: str):
        self.key = key
        super().__init__(f"{key}: {message}")


def _parsed_yaml(text: str) -> object:
    _yaml()
    import yaml  # noqa: PLC0415 -- present, which `_yaml` has just established

    if hasattr(yaml, "CSafeLoader"):
        try:
            read: object = yaml.load(text, Loader=yaml.CSafeLoader)
            return read
        except (yaml.YAMLError, ValueError):
            pass
    loaded: object = yaml.safe_load(text)
    return loaded


def _load_yaml(text: str, where: str) -> Value:
    """Parse YAML, turning a parser error into the refusal this module promises.

    A one-space indentation slip is the likeliest thing to go wrong in a
    hand-written configuration, and a traceback out of the parser names no key
    and tells the person reading it nothing they can act on.
    """
    _yaml()
    import yaml  # noqa: PLC0415 -- present, which `_yaml` has just established

    try:
        loaded = _parsed_yaml(text)
    except yaml.YAMLError as error:
        detail = " ".join(str(error).split())
        raise ConfigError(where, f"is not valid YAML -- {detail}") from None
    try:
        return as_value(loaded)
    except ValueError as error:
        raise ConfigError(where, f"holds a value no configuration carries -- {error}") from None


def _must_block(value: Value) -> Block:
    """`value` where it is a mapping; a self-test fixture of any other shape is a TypeError."""
    if isinstance(value, dict):
        return value
    raise TypeError(f"expected a mapping, got {type(value).__name__}")


def _must_list(value: Value) -> list[Value]:
    """`value` where it is a list; a self-test fixture of any other shape is a TypeError."""
    if isinstance(value, list):
        return value
    raise TypeError(f"expected a list, got {type(value).__name__}")


def _must_text(value: Value) -> str:
    """`value` where it is a string; a self-test fixture of any other shape is a TypeError."""
    if isinstance(value, str):
        return value
    raise TypeError(f"expected a string, got {type(value).__name__}")


def _at(value: Value, *path: str | int) -> Value:
    """The value read down `path`, a key into each mapping and an index into each list.

    Every other step is the error indexing that value would raise.
    """
    for step in path:
        if isinstance(value, dict) and isinstance(step, str):
            value = value[step]
        elif isinstance(value, list) and isinstance(step, int):
            value = value[step]
        else:
            raise TypeError(f"{type(value).__name__} is not indexable by {step!r}")
    return value


def _block_at(value: Value, *path: str | int) -> Block:
    """The mapping `_at` reads down `path`."""
    return _must_block(_at(value, *path))


def _list_at(value: Value, *path: str | int) -> list[Value]:
    """The list `_at` reads down `path`."""
    return _must_list(_at(value, *path))


def _block_under(node: Block, *keys: str) -> Block:
    """The block at `keys` below `node`, each one created where absent.

    A value on the way that is not a block is a fixture planted against the wrong shape, and
    is a TypeError rather than written over.
    """
    for key in keys:
        node = _must_block(node.setdefault(key, {}))
    return node

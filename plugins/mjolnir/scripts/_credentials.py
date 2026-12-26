"""The shape of a credential in a text, and what only stands in for one."""

from __future__ import annotations

import re

# Each pattern is a published shape with a fixed prefix and a fixed length, or a
# structure that cannot be anything else. ⛔ Nothing here is matched by entropy:
# an entropy threshold reddens on a commit hash, a base64 asset and a UUID, and
# the three of those are in every pull request body this procedure writes.
#
# ⚠️ No pattern below matches its own text. A file carrying a literal of the
# shape it forbids is a secret committed to a repository by the check that exists
# to stop that, and the host's own push protection would refuse the push -- which
# is why `--self-test` assembles every plant from pieces at run time.
CREDENTIALS = [
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}"), "a code-host personal access token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}"), "a code-host fine-grained token"),
    (re.compile(r"\bsk-(?:[A-Za-z]+-)?[A-Za-z0-9]{20,}"), "a provider API key"),
    (re.compile(r"\bA(?:KIA|SIA|GPA|IDA|ROA|NPA|NVA)[0-9A-Z]{16}\b"),
     "a cloud access key id"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "a cloud API key"),
    (re.compile(r"\bxox[abprs]-[0-9A-Za-z-]{10,}"), "a chat platform token"),
    (re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}"), "a code-host project token"),
    (re.compile(r"-----BEGIN(?:\s[A-Z]+)*\sPRIVATE KEY-----"), "a private key block"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
     "a signed token"),
    (re.compile(r"\b[Bb]earer\s+[A-Za-z0-9._~+/-]{20,}=*"), "a bearer authorisation header"),
]

# A credential named by the key it is assigned to. ⚠️ This is the one arm with a
# real false-positive surface, so what it excludes is as load-bearing as what it
# matches: a reference to a variable is not a value, and a placeholder is not a
# value either. Both exclusions are planted in `--self-test` on the green side.
ASSIGNED = re.compile(
    r"\b(?P<name>[A-Za-z0-9_.-]*(?:secret|token|password|passwd|api[_-]?key|private[_-]?key"
    r"|access[_-]?key|credential|auth)[A-Za-z0-9_.-]*)\s*[:=]\s*"
    r"(?P<quote>[\"']?)(?P<value>[A-Za-z0-9/+_=~.-]{12,})(?P=quote)",
    re.I,
)

# A value that is a reference, not a secret. The shell forms a role actually
# writes, plus the two other platforms' spellings, because a hook reads whatever
# command the session ran.
REFERENCE = re.compile(r"^(?:\$\{?[A-Za-z_][\w]*\}?|%[A-Za-z_][\w]*%|\$\(.*\))$")

# A value that says where to read rather than what to send: a path of field names,
# as a query's filter writes one, and the alternatives a filter may join to it.
#
# ⛔ The leading dot is required and a digit is refused in any segment, which is the
# whole of what keeps this from passing a generated value: `aB3xQ9z` behind a dot is
# still refused, and so is a dotted host name, having no leading dot.
# ⛔ And the path has to end where the text does or at what a filter puts after one: a
# value is matched up to the first character outside its class, so a path read alone
# would also be the first half of a passphrase.
_PATH = r"(?:\.[A-Za-z_]{1,40})+"
SELECTOR = re.compile(rf"^{_PATH}(?://{_PATH})*$")
SELECTOR_ENDS = re.compile(r"""[\s,;|)\]}\[?"'`]|$""")

# A value that stands in for one. ⚠️ Decided word by word rather than by one
# alternation of whole strings: the forms a person actually writes compose
# freely -- `your-key-here`, `api_token_goes_here`, `CHANGEME` -- and an
# alternation of the composites is a list that is always one spelling short.
# So a value every one of whose words is a stand-in is a stand-in.
PLACEHOLDER_WORDS = set("""
    a an the my our your their its some any
    example placeholder sample specimen dummy fake mock stub test testing
    changeme change me insert replace put set add fill
    real actual valid invalid
    secret secrets token tokens password passwd pass key keys api apikey
    credential credentials auth authorization bearer
    value val here goes go string text name id
    tbd todo fixme xxx yyy zzz foo bar baz qux
    redacted hidden omitted elided removed scrubbed masked
    null none nil nothing empty blank unset undefined
""".split())

# The forms that are punctuation rather than words: a run of one character is a
# redaction wherever it appears.
REDACTION = re.compile(r"^(?:(.)\1{2,}|[*x\-_.·•]{3,})$", re.I)

# A number alone is not a credential, and a version string is not one either.
NUMERIC = re.compile(r"^[0-9][0-9.\-]*$")


def _position(text: str, index: int) -> str:
    """Where a finding sits, as a person would cite it."""
    line = text.count("\n", 0, index) + 1
    column = index - (text.rfind("\n", 0, index) + 1) + 1
    return f"line {line}, column {column}"


def _redacted(value: str) -> str:
    """A credential, named by shape and length and never by value.

    ⛔ The first characters are **not** kept. A prefix is what identifies which
    credential it is, and a report that published it would have leaked the useful
    half onto the surface the refusal was protecting.
    """
    return f"<{len(value)} characters, not shown>"


def stands_in(value: str) -> bool:
    """Is this a stand-in rather than a secret?"""
    if REDACTION.match(value) or NUMERIC.match(value):
        return True
    parts: list[str] = re.split(r"[-_.\s]+", value.lower())
    words = [w for w in parts if w]
    return bool(words) and all(w.strip("0123456789") in PLACEHOLDER_WORDS for w in words)


def credentials(text: str) -> list[str]:
    """Every credential shape in text about to leave, named and not shown."""
    found = []
    for pattern, what in CREDENTIALS:
        for match in pattern.finditer(text):
            found.append(
                f"{_position(text, match.start())}: {what}, {_redacted(match.group(0))}"
            )
    for match in ASSIGNED.finditer(text):
        value = match.group("value")
        if REFERENCE.match(value) or stands_in(value):
            continue
        if SELECTOR.match(value) and SELECTOR_ENDS.match(text, match.end("value")):
            continue
        # A shape the list above already named is one finding, not two.
        if any(p.search(match.group(0)) for p, _ in CREDENTIALS):
            continue
        found.append(
            f"{_position(text, match.start())}: a value assigned to "
            f"`{match.group('name')}`, {_redacted(value)}"
        )
    return found

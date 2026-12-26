## Strict typing

`tools/check_typing.py --self-test` runs in the `Strict typing` workflow, with no credential. It
holds every tracked `*.py` module, with none skipped, to four properties of the module or of the
tree around it:

- **mypy reports nothing** for it, at `--strict` plus every flag that forbids `Any` — the implicit
  kind (`--disallow-any-expr`) included. A value parsed from JSON, YAML, a command line or a
  subprocess is typed by narrowing it where it is read, never by an assertion the checker trusts.
- **No escape hatch in its source**: `typing.Any`, `cast`, `no_type_check`, a star import from
  `typing`, a `# type: ignore` comment or a `# mypy:` inline configuration comment. Each switches
  the checker off for a span of code, and is found by parsing the module rather than by matching
  its text, so a docstring naming one is not a finding.
- **Nothing in the tree carries a skip.** A tracked `mypy.ini` or `.mypy.ini` anywhere, a
  `[mypy…]` section of a `setup.cfg` or `tox.ini`, anything a `pyproject.toml` states under
  `tool.mypy` — by a table header or by a dotted key under `[tool]` or at the root — the retired
  `tools/typing-baseline.txt` (empty or not), and a flag in the script's own set that excludes a
  module or stops following its imports each redden.
- **One Python version, stated once.** `.python-version` holds the repository's one version as a
  single `MAJOR.MINOR` line, and it is the version every hook and script requires. mypy runs on it
  and checks against it, and a run under any other interpreter, or with no such file tracked,
  stops with no verdict. Every job of every workflow that runs Python installs it through
  `actions/setup-python` with `python-version-file: .python-version` before its first Python
  command, Python being counted by name, by a `shell: python` key and by a command whose first
  word is a `.py` script. A workflow stating a `python-version` of its own, a job running Python
  with no such step or before it, and an interpreter called by a versioned name such as
  `python3.12` or by a path each redden, and so does a `--python-version` in the script's flag
  set. The install requirement in `README.md` is the one copy outside the file, and it reddens
  unless every `Python 3.N` it names is that version.

The flag set is carried by the script and nowhere else. mypy runs with its configuration file
switched off and is handed every tracked module, so none of the carriers above could exempt a
module while the script stands as it is; each is refused anyway, since a section nobody reads is
one flag away from being read and a reader of the tree takes it for what the gate does. The run's
log states how many tracked modules were checked and that none was skipped. The checker's version
is the pin on the workflow's install line, and a run under any other installed version stops with
no verdict. Sibling imports resolve through the four script directories the script names, the same
ones each script puts on `sys.path` for itself.

It plants both sides in one checker run: a type error, an implicit `Any`, an explicit `Any`, a
`cast`, a star import from `typing`, a `# type: ignore`, a `# mypy:` comment and a
`no_type_check` must each redden, and a value narrowed where it is read must stay green. Each skip
carrier has a red plant, the baseline both with an entry and empty and `tool.mypy` in each TOML
form; a `setup.cfg` and a `pyproject.toml` carrying no mypy section, and a `pyproject.toml` naming
`mypy` as a dependency, are green plants beside them, and so is the script's own flag set. Each way
a workflow's Python can differ from the version file has a red plant, a run block and a second job
included, beside green plants for a workflow reading the file before its Python, one running no
Python, a comment naming a version, a step key after a run block, and two jobs each with their own
setup step. The install requirement has a green plant naming the version and red ones naming
another, two, or none. The version file gives no verdict with a patch level, with two lines,
untracked, and against another interpreter, each planted through the same reading a run takes.
The tree is held only after every plant answers as planted.

### What this check deliberately does not hold

- **A skip written into the script itself.** The flag set is read against the flags that skip, but
  an edit that filters the module list before mypy is handed it is a change to the check itself,
  and no plant can stand guard over the code that runs the plants. It is read in review.
- **The interpreter a hook is started with.** A hook runs under whatever `python3` the adopter's
  shell resolves, and the adopter is required to make that the version `.python-version` states;
  a stock macOS resolves 3.9. Nothing refuses an older interpreter at runtime, so a module using a
  construct newer than the one the adopter runs fails there, on the adopter's machine, and this
  gate cannot see it.
- **A file that is not tracked.** The modules are the ones `git ls-files` lists, so a new module is
  first held on the change that adds it — never in a local run before it is staged.
- **Whether an annotation is the narrowest true one.** `object` where a `TypedDict` would say more
  passes, because the rule is that nothing is dynamic, not that every type is maximally precise.
- **Whether an annotated assignment from an untyped call is true.** `--disallow-any-expr` exempts
  `x: T = f()` where `f` returns `Any`, and mypy takes `T` as stated, so the annotation is a claim
  nothing checks, the same as a `cast`. The modules annotate such a value `object` and narrow it
  where it is read, or annotate it with what the call is documented to return (a one-group
  `findall` returns strings). One claim is wider than its source: `config.as_value` holds a parsed
  mapping's keys as `str`, while YAML reads a bare `on:` or a numeral as a boolean or a number. The
  key is handed on unchanged so the validators can refuse it by name, and `as_value`'s docstring
  says so.

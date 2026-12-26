## The second sweep: naming no other project, part 2

### What this sweep deliberately does not check

- **A bare slug in prose.** `owner/repo` and `docs/single-source-of-truth.md` have the same shape,
  so the sound forms are the URL, the install-command argument and the `repo:` value. A workflow's
  `uses: actions/checkout@v4` is a third shape it does not read, and a slug written bare in a
  sentence is a reviewer's catch.
- **A person's name, a bare label, a milestone title, an assignee handle, a service name.** None has
  a stable form, and forbidding a list of them would be a list to keep in sync. The convention is
  held by what the documents *don't* contain. A tracker account id in its prefixed spelling, which
  cannot be anything else, is check 3's; the bare dashed hex group is not, since it also matches a
  *session* id in this repository's own fixtures. What holds the rest is where the values live: the
  identities are in a file the project points at ([schema §
  27](../../plugins/mjolnir/config/schema/30-s27-the-role-to-person-map.md#27-the-role-to-person-map)),
  never in the toolkit, which is check 9's argument about a machine one class over.
- **A role *instructed in words* to ask who is running.** Check 10 holds the spellings that resolve
  the current user and nothing else, matched anywhere in a strict file rather than in code alone,
  since what it is looking for is a role *instructed* to ask. So every spelling it holds has to be
  one English does not also use, and the hyphenated modifier is not: the hyphenated English form
  passes and is asserted on the green side, while the flag spelling, with its dashes, is held. What
  it cannot reach is *ask the tracker who you are* written out as a sentence, a sweep for every
  word; that half is held by
  [schema § 27](../../plugins/mjolnir/config/schema/30-s27-the-role-to-person-map.md#27-the-role-to-person-map) being the single
  statement of the rule, beside the shared reader refusing `current_user` wherever a configuration
  writes it. The strict scope is the rule's own: the implementation behind `assign` translates the
  running user's spelling legitimately, recording who *took* an item being a fact about this run,
  and that is asserted on its green side.
- **An interpreter in front of a file this repository ships.** Check 7 reddens on an interpreter
  in the one position
  [schema § 17](../../plugins/mjolnir/config/schema/20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)
  and the boundary rule it reads make wrong: in front of something **configuration** supplies,
  where the language is a guess that is wrong the first time a project writes its script in
  another one. What is left out is the complement, and it is two positions rather than a reading:
  a path the repository **tracks**, computed from the file list, and a region where nothing
  follows the interpreter at all — the shape the hook carrier is in, where `"command"` and
  `"args"` are separate members of one object. So an interpreter in front of a tracked script
  passes by design; the residue is an interpreter in front of an argument assembled in a *second*
  region, which this reading cannot pair up. A role naming a script the plugin itself ships, which
  the file list cannot resolve because the harness substitutes the plugin's own location for the
  variable in front of it, is permitted by the variable, and its green side is asserted in general
  and inside the day-log role's own directory.
- **A flag nobody wrote down.** Check 7's flag list is closed, like its tool list, and errs the
  same way: a flag outside it passes and leaves a reviewer to catch it. A listed flag is caught in
  any position, so `--offline` written alone into a role reddens.
- **A stack token hidden in a script's comment.** Rule 1 strips comments before sweeping a
  script, so `# run npm run build first` in a hook is not read. That is the deliberate trade: a
  comment is prose, and sweeping it would redden on an ordinary English sentence. A command the
  procedure actually runs is not in a comment.
- **A directory change, a directory flag or an absolute path written in prose.** Rule 1's
  code-only scope is stated [for stack tokens](06-the-second-sweep-naming-no-other-project.md#the-second-sweep-naming-no-other-project), and the other three arms of the same check
  inherit it — they read `code()` regions too, so an absolute path in a sentence is not read.
- **A *relative* directory name written into a role.** The three arms above reach a directory
  reaching a command by a change of directory, by a flag, or absolutely; what none of them reaches
  is a package root written bare, as a positional argument or in prose —
  [schema § 1](../../plugins/mjolnir/config/schema/04-s1-roots.md#a-command-root-is-not-a-code-root) makes that
  directory a configured fact, so a role naming one has copied a project's own. This is a shape
  collision: a role legitimately cites `.claude/mjolnir.yaml` and a skill's own path, and a
  configured path and a foreign package root are one shape. Flagging every path-shaped token in a
  code region that this repository does not track found **eighteen** instances in the live
  carriers and not one of them a directory: surface citations written as code spans
  (`config/schema.md § 1`), slash-command names, two of the code host's own API path segments,
  and two prose fractions. So what is held is the half with a stable form: a command root's
  *name* is a value of the project's own, so check 8 reddens on one written into a carrier, with a
  plant that states the root in the configuration and names it in a role. A directory nobody
  configured, written straight into a role, is a reviewer's catch.
- **This project's own slug, anywhere at all.** The second exception derives it and, unlike the
  third, scopes it to nothing. So a carrier may name this repository's host, backlog and item
  numbers while the sweep stays green, which the README's own convention does not permit: it
  enumerates where the own slug may be cited, and a shipped carrier is not among them.
- **A bare all-caps value inside an example configuration**, per [the first exception](06-the-second-sweep-naming-no-other-project.md#the-exceptions-encoded-rather-than-assumed) — an
  example whose status words are upper-case. The alternative drops `OWNER/REPO` and `KEY` out of
  the placeholder set.
- **A project value spelled like something the surface publishes.** The subtraction is by the
  value and not by the key it sits under, so a project that names a status `merged`, or a label
  `field`, may have a role say it. The narrower reading — subtract a published value only under
  the key that publishes it — is not available: the surface shows several keys in fences that
  open at an indent, so `statuses[].writer` and a bare `writer:` are one statement read at two
  paths, and keying the subtraction to the path reddens `procedure` three times across two
  shipped carriers.
- **A list a project states that the surface happens to illustrate with the same members.** A
  type vocabulary is forbidden by the subset test the moment it carries one word the surface
  does not — `[bug, feature, chore]` is caught by `chore` — so what passes is a project whose
  list is exactly the surface's illustration, `[bug, feature, task]` and nothing else. The
  alternative forbids `sessions` and `commits` in the day-log skill, which name the stream
  vocabulary § 9 publishes and must.
- **A value written as a key of a JSON carrier.** In JSON a key is quoted by construction, so
  rule 2's whole-quoted-string reading takes in every key of a hook carrier: `"hooks"` is the
  harness's own schema word three times over in this repository's own hook file, and this project
  happens to classify work with a label of that spelling. The exemption is scoped to `.json` by
  extension — a quoted key in a script is a dict literal's, where the value beside it is the
  thing worth sweeping — and a configured value as a JSON *value* is a planted violation.
- **A configured value a carrier's prose merely contains.** Rule 2 is unchanged by the derivation
  reaching further: a label named in a sentence rather than in a span is not read — `decision` is
  one of this project's own labels and an ordinary English word the shipped roles use often, and
  the sweep is green on every one of them.
- **A build tool a project actually named a carrier after.** A carrier-classification map is keyed
  by the basenames a project uses, so a key naming a build tool is a fact the map must carry;
  dropping it makes the role it classifies read as a role that does not exist. The
  key is exempt, not the file and not the value beside it, and the exemption is asserted to stay
  green while disabling it reddens.
- **Most carrier roots are empty, and the run still exits 0.** The shapes that match a file are
  the skills root and the hooks root; the hooks that enforce the *loop* are
  [#16](https://github.com/ragnor-rs/mjolnir/issues/16), and the command carrier belongs to
  whichever project migrates with one. The run prints how many shapes swept nothing and **does
  not** fail on them, because a shape for a carrier kind this repository has not adopted is not a
  defect. Check 4 fails if the strict set empties altogether, and check 5 fails on a carrier
  sitting outside every shape.
- **A dependency described in words, and one tracker's link type spelled as an ordinary noun.**
  Check 13's list is closed like check 7's and errs the same way: it holds the spellings whose
  *shape* is decidable, plus a wording held only where it is the whole of a code span, which is
  where a literal stands alone. What it cannot reach is a role writing *post the relation on
  the blocked item, keyed on the blocker's internal id* in a sentence, a sweep for every word;
  that is held by
  [schema § 3](../../plugins/mjolnir/config/schema/06-s3-tracker-port.md#an-edge-is-a-relation-and-a-body-keeps-the-reasoning-about-it)
  being the single statement of the rule, with the two operations the only thing a role names.
  The name that is also an English phrase is held in one position only — as the whole of a code
  region, rule 2's own test applied to a name. Matched anywhere in a region, it refuses a commit
  subject quoted in a span, an example item body inside a fence, and an example of what this
  port's own answer carries; each is asserted on the green side. The strict scope is the rule's
  own — the implementations behind the port must name every one of these to speak to
  their trackers at all, and `docs/` records which tracker spells which, so a tree-wide sweep
  would forbid the one place the shape belongs and the evidence for why. Each green side is
  asserted as a problem-set delta rather than by watching a plant redden: disabling a scope
  reddens the *unplanted* tree, so a whole-tree reading cannot tell a plant that was swept from a
  plant that contributed no region at all. The phrase in a carrier's prose is held by the
  code-region scope and the whole-region position *together*, by neither alone.
- **A side of a link type is refused only with that type's own wording after it.** Each of those
  words is ordinary English in front of a colon, so the key decides nothing: a span reading
  *inward: toward the centre* is not a tracker's metadata key, and requiring both sides in one
  region admits every shape a carrier writes. What is decidable is the value. The quote around that
  value is matched in either spelling and through any number of backslashes — the shell string and
  the JSON carrier holding that string each add one.
- **A wording's own trailing punctuation comes off both ends of a region before the phrase group is
  matched**, so a literal quoted at the end of a sentence is still read as that literal. The
  characters stripped are the `PUNCTUATION` constant, more than that reason needs, so a span whose
  content is the wording followed by any of them is refused as the wording — a sentence written
  inside a code span, which rule 1 already reads as code.
- **Which of a wording's forms the arm holds is not derivable from the arm.** The group carries the
  full wording alone; the plain verb is outside it because a role may quote a status word or a
  capability of that spelling, and the bare participle because it is the same phrase one word
  short. Nothing reddens if either is added back, no plant or exemption being a whole region equal
  to one.
- **Issues and pull requests**, for the reason given
  [above](05-what-it-deliberately-does-not-check.md#what-it-deliberately-does-not-check): that store is not a file, and a reviewer covers
  it.

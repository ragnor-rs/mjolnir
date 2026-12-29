## 60. The performance a project holds a change to

```yaml
performance:             # optional; a project stating none is held to none
  targets:               # one entry per figure, or `none`
    - name: "<what is measured, in the project's words>"
      command: "<the whole command, printing the figure as `<figure> <number>`>"
      figure: "<the one word the command prints the number under>"
      max: 200
```

The vocabulary an entry draws on, stated under the key it belongs to, as
[§ 33](36-s33-the-deploy-targets-and-what-reaching-one.md#33-the-deploy-targets-and-what-reaching-one-invokes)
states its own:

```yaml
performance:
    targets:
      name:            "<what is measured, in the project's words; one entry per name>"
      command:         "<the whole command, printing the figure as `<figure> <number>`>"
      figure:          "<the one word the command prints the number under>"
      min:             "<the lowest value that meets the target, as a number>"
      max:             "<the highest value that meets the target, as a number>"
      paths:           "<the globs of the files the target concerns, as a list; every change where unstated>"
      on_miss:         report | block
      timeout_minutes: "<how long one run may take, as a number; 10 where unstated>"
      workflow:        "<a name § 2's `checks` is keyed on, where a host run measures it>"
      against:         "<one of § 33's targets, where the command needs a running product>"
      code_root:       "<a name § 1's `roots.code` carries; required where it carries several>"
```

A check that a change works says nothing about how well it works, so a change can make a product
several times slower and still read as done. This facet states the figures a project holds a change
to: response time, memory, start-up time, size, or anything else a command can put a number on.
The project owns the command and the limit. The procedure names no measuring tool and proposes no
limit.

### The keys of a target, and what is refused when they are read

| key | what it states |
|---|---|
| `name` | what the merge ask calls the target |
| `command` | run whole at the code root. It takes its own repeats and prints the one figure to judge, in [§ 33's figure form](36-s33-the-deploy-targets-and-what-reaching-one.md#a-checks-figures-and-the-bound-that-lets-one-decide-anything) and nothing else on standard output |
| `min`, `max` | the limits, both inclusive. One or both |
| `paths` | the files that make a change this target's business. `*` stays within a directory and `**` crosses them |
| `on_miss` | `report`, where nothing is stated: a miss is shown and the merge is still offered. `block`: the merge is not offered while the target holds |
| `timeout_minutes` | past it the command and everything it started are stopped, and the target is unread |
| `workflow` | the figure is read off that workflow's run at the commit, from the one log line that is exactly the figure's. The command is then not run by a session |
| `against` | the target of `try_it.target` is started from the item's tree. Any other is measured where it already runs, and only while it serves the change's exact commit. A command may place `{address:<service>}`, as [§ 53](56-s53-the-running-change-a-persons.md#53-the-running-change-a-persons-verification-is-handed-with)'s steps do, where the copy is started |

⛔ **Each of these is refused when the configuration is read, with its key named:**

- a target with no limit, with `min` above `max`, or with a limit that is not a number;
- a list that is empty where `none` would say so, two targets of one name, a missing `name`, `command` or `figure`, and a key
  this section does not declare;
- targets that no `performance` entry in `done:` reads, and that entry with no target behind it;
- `against` naming no deploy target, one that does not state `not_live: true`, or one that is
  neither `try_it.target` nor carries a `verify.identity` command
  ([§ 41](44-s41-what-a-deployed-item-is-judged-against.md#41-what-a-deployed-item-is-judged-against-and-the-readings-a-person-is-handed)),
  since nothing would say which commit it serves;
- `workflow` that `host.checks` does not state, `workflow` beside `against`, and a command some
  `host.checks` entry mirrors where `workflow` is unstated, since
  [§ 18](21-s18-the-guard-on-a-command-the-host-has.md#18-the-guard-on-a-command-the-host-has-already-run)
  refuses that command a local run;
- `workflow` whose job several checks share (§ 2): its log holds the other checks' lines, and it is
  red for any of them.

### How a target is measured, and what each reading does to the merge

The `performance` check of
[§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)
is answered by the procedure. The finishing role measures at the change's own commit, in a clean
tree, before the merge is offered.

| the target reads | under `report` | under `block` |
|---|---|---|
| met | clear | clear |
| missed, and not missed at the commit the change started from | shown with its figure and limit | ⛔ holds the merge |
| missed there too, past the same limit | both figures shown | both figures shown, and the merge is offered |
| unread | shown as unread | ⛔ holds the merge |
| not yet taken | ⛔ holds the merge | ⛔ holds the merge |
| not concerned by the change | named as not measured | named as not measured |

- ⛔ **Unread is neither met nor missed.** A command that failed, ran past its time, printed
  another form, or did not print the figure exactly once leaves the target unread, with the reason.
- ⛔ **A figure counts at its own commit alone.** After a push the figures are taken again,
  whatever `approval_covers` says: a rebase onto other work is the same change and another product.
- ⛔ **A miss stands at its commit.** A later run is shown beside the first and never replaces it.
  A run that gave no figure is answered by a later one that did, and both are shown.
- **The starting commit is measured on a miss**, in a throwaway checkout of the merge base, by the
  same command on the same machine in the same pass. ⛔ An unread base is no miss there, so the
  change stays answerable. A copy of the base is started only where the project's own addresses
  keep it apart from the item's, and is stopped by the project's teardown. A target measured where
  it already runs has no base figure.
- ⛔ **A live environment is never measured.** The refusal is repeated before each run, over the
  command as well as the target, and nothing is sent.
- ⛔ **A command that spends is asked about first**, by
  [§ 19](22-s19-a-command-that-spends-and-the.md#what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs).
  One call names one such target, and measuring it at the base is a second call with a go of its
  own. A refusal is kept, and leaves the target unread. ⛔ A cost nobody was asked about leaves it
  not yet taken.
- **A host run not listed yet leaves the target not yet taken.** Where the workflow does not reach
  the change, measuring the target by name records it as unread.
- ⛔ **The configuration is read in the change's own tree.** One read in another checkout of the
  same repository is refused, since it would state another commit's targets.

⛔ **The merge guard and the merge ask read one record**: the newest measuring comment on the
change. Where a `performance` check stands before `merged`, a merge is refused unless that comment
names the head being merged and says it is clear. The hold is lifted by a fix, or by a change of
the target, which the ask then names as a loosening.

### A change that loosens a target says so in the merge ask

A target can be met by moving it. So the configuration at the head is compared with the one at the
commit the change started from, and the merge ask names every target that the change:

- gives a higher or no `max`, or a lower or no `min`;
- narrows, by taking a glob from `paths` or by stating `paths` where there were none;
- turns from `block` to `report`;
- removes, or measures with another `command`, `figure`, `workflow`, `against` or `code_root`;
- leaves unread before the merge, by removing the `performance` check or moving it after `merged`.

A base that could not be read is reported unread, never as one that stated nothing. A target made
stricter is not named.

An automatic merge ([§ 49](52-s49-a-merge-a-projects-policy-admits-and-the.md#49-a-merge-a-projects-policy-admits-and-the-record-it-writes))
is admitted past this check only where every concerned target is measured by a `workflow`, each is
met on that run's first attempt, and the change loosens nothing. A change that loosens a target is
offered to the person whatever its own `done` list still states, and so is every other case.

### What setup and the adoption check say about it

Setup looks for a measuring command the project already has and proposes it with no limit. The
person gives the number or declines, and a declined question is written as `targets: none`. A limit
is never copied from another project. The adoption check says how many targets are stated, or that
none is, and holds no adoption on it.

### The performance carrier, and what it holds

`plugins/mjolnir/scripts/performance.py` is the one carrier:

| command | what it does |
|---|---|
| `decide` | runs nothing. It lists the targets the change concerns and those it does not, which of them spend, and what the change loosens. Exit 3 where neither the head nor the base states a target |
| `measure` | runs each concerned target not yet measured at this head, and the base on a miss. `--target` runs one again, `--spends` runs one the person agreed to pay for, and `--refused` runs nothing and keeps their no |
| `read` | the verdict from the record at this head, with the lines the merge ask carries |
| `comment` | the comment the merge is held to, its first line the marker the guard reads |

Each run is kept in the clone's record store
([§ 11](14-s11-session-context.md#the-store-and-when-an-in-tree-store-is-safe)) under the commit it
was taken at, with where it was taken: the kind of machine and never its name, or the host's run.

What it does not hold: a command that wraps a spending call the project did not list is not
recognised as one, a person merging on the host passes no guard, and the comment is the procedure's
word like every record on a change. What was measured: the carrier's own suite, over commands, trees
and a host it plants, and the shape of one real log line of the host.

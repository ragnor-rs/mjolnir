# Cut a release: announcing it to a visitor

What each part is, what stops the step and what an approval covers is
[§ 34 → A release announced to a visitor](../../../config/schema/37-s34-the-files-that-carry-a-version-and-what.md#a-release-announced-to-a-visitor),
cited and not restated. The step runs once the tag is on the remote. Every command below exits **1**
on a stop, which is named in the reply as it came back, with the command it ran and what that
printed. Exit **2** is a reading that failed, never an answer. ⛔ On either nothing after it runs:
the release stands, and nothing of an earlier release is offered in its place.

## 1. Capture

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/announce.py" --skills-root <the skills root> \
  capture --version <the version>
```

It reads the tag and the changelog entry, and makes the images. It prints the entry and the
directory `pictures` that holds them. ⛔ A tag it names as missing is never made here: step 8 says
whose it is.

## 2. Write the section, and what each image shows

Where `readme` is stated, write the section's text to a file: the two or three changes a user would
notice most, and every breaking one, in the language and register
[§ 8](../../../config/schema/11-s8-language-register-audience--per-artifact.md#8-language-register-audience--per-artifact-not-per-project)
states for the repository. It is picked from the entry `capture` printed and never from the commit
log, and it carries no heading and no image: the command adds both.

⛔ Open every image and look at it. Then write a JSON object with one entry for each, its file name
to a few words saying what it shows, which a reader who cannot see it is given.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/announce.py" --skills-root <the skills root> \
  compose --version <the version> [--section <the text>] [--captions <the JSON object>]
```

An entry under `report` goes in the reply: a section left alone because it names a newer version, or
a host with no release pages. Exit **3** ⇒ nothing is left to announce, and the reply says why.

## 3. Ask

⛔ Put `question` through the question tool **exactly as printed**, alone. Where `before` is there,
write it out whole first: it is what the question does not hold. Give the person the directory of
the images, since they look in them for private names, paths and data, which no check reads.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/announce.py" --skills-root <the skills root> \
  record --version <the version> --by <who answered>
```

- **Exit 0** ⇒ the approval is kept, for exactly those texts and images.
- **Exit 3** ⇒ none was given. Nothing is pushed, changed or published, and the reply says so. An
  answer in the person's own words is acted on, and the new text goes back to step 2.

## 4. Land the section and the images

In a tree on a branch of its own, cut from the default, claimed first and released once the change
has landed, by
[`§ 10`](../../../config/schema/13-s10-branch-model.md#a-change-with-no-issue-and-the-claim-it-takes):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/announce.py" --skills-root <the skills root> \
  apply --version <the version> --root <that tree>
```

Exit **3** ⇒ the page alone was approved and there is no change: go to step 5. Otherwise commit what
it `wrote`, and with it the deletions under `removed`: the images of the section before, which the
readme no longer shows. ⛔ Before the push hold the commit to the approval:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/announce.py" --skills-root <the skills root> \
  held --version <the version> --commit <the whole commit>
```

The change then lands through the finishing role, with its own merge approval. It has no item behind
it, so that role is told so, and passes `--no-item` wherever
[`release-branch.md`](release-branch.md) says a change that writes a version does. ⛔ A text or an
image that has to change on the way goes back to step 2 and is asked about again.

## 5. Publish the page

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/announce.py" --skills-root <the skills root> \
  page --version <the version> [--commit <the merged commit>]
```

`--commit` is the commit the change became on the default branch, whole, and is left out only where
there was no change. ⛔ The page is made by this command alone, never by the host's own client typed
here.

- **`published: true`** ⇒ the reply gives the address. The person opens it once, since nothing here
  reads whether the host shows the images.
- **`published: false`** ⇒ the reply says that no page was published, with `why` as it came back.
- **Exit 2 after a write** ⇒ whether the page is there is unknown. Run it again: it reads the host
  before it writes.

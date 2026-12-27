## A release announced to a visitor, and what the person is asked about first

`plugins/mjolnir/scripts/announce.py --self-test`, whose cases are in `_announce_suite.py`, runs as
the `Announce carrier` workflow and holds
[schema § 34](../../plugins/mjolnir/config/schema/37-s34-the-files-that-carry-a-version-and-what.md#a-release-announced-to-a-visitor)'s
rule against repositories and a bare remote of its own making, with a planted host client and no
network. It then removes the refusals its own list names, one at a time, and requires the cases to
fail each time. The block's shape is `_config_suite.py --self-test`'s. The question is admitted by
`named_work.py` only as the one composed, so a changelog entry that names an item by its number can
still be shown.

`tools/release_images.py --self-test`, run as the `Release images` workflow, holds what this
repository announces its own releases with. Each image has to show an unbroken part of what its
command printed and mark where it was cut. It may not change with what the machine has installed,
and nothing is drawn where the output names a path of the machine. The version printed has to be
the drawn copy's, and this repository's configuration has to state the section, the images and the
page.

### What this check deliberately does not hold

- **What is in a picture.** The text of an SVG is read as any outward text is; a picture is shown to
  the person, and no check reads it.
- **That a page is made only by this command.** Nothing refuses one typed by hand, or an ordinary
  change to the readme the section is in.
- **That the host draws the images.** The addresses name a commit that holds them, and the person
  opens the first page.

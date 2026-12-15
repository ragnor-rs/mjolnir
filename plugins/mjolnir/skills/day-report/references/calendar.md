# Day report: the calendar, step 1

### The calendar

The calendar carries every part of the day, so it is the only place the narrowing is a judgement
rather than a query. Fetch the day's events first and pick out the real meetings for this project.
Workouts, routines, another engagement's calls and an appointment whose title says nothing are
**not input** — they are never weighed against the exclusions and never appear in the cut list.

- **Read only the calendars `evidence.calendars` names.** Others in the connector belong to
  other work; never let an event from one of them into this entry.
- **A calendar may be readable as free-busy only** — times without titles. It can confirm
  that a meeting happened and how long it ran, never what it was. Identify the event on a
  calendar whose titles are legible, and take the span from the other.
- **A recurring block named after this project is usually not a meeting.** Blocks with no
  attendees, several a week, are intentions on someone's own clock, and the session, git and
  chat evidence already measures whatever happened inside them. **Passing one as `--meeting`
  invents hours.** Pass an event that had other people actually in it.
- Where meetings happen in person there is no video link to test against, so the test is
  whether other people were in it — not whether the invite carries a link.

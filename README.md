# COMP 194: AI Foundations

This repository holds the source for the course site of COMP 194, AI Foundations, at Macalester
College. The site is one page. It shows the Spring 2027 schedule week by week: each class, what is
due, and the links students need.

The site is published at <https://shilad.github.io/comp-194-ai-website/>. The workflow in this
repository builds the page, checks the schedule, and publishes what is on `main`.

## Changing the schedule

Edit `schedule.yml`. It is the only file that holds course content, and its comments explain each
block. The file holds one term of one section.

You never type the date of a class. The `calendar` block gives the meeting days and the first and
last day of class. The build gives each entry of the `meetings` list the next class day, in order.

```yaml
calendar:
  days: [Tue, Thu]
  first: 2027-01-26
  last: 2027-04-29
```

Run `python3 build.py --list` to see which entry falls on which date.

| Task | Change |
|---|---|
| Set the topic of a class | Fill in `topic:` on its entry in `meetings`. Until then the page shows "Topic TBD". |
| Cancel a class | Replace its entry with `- break: Reason`, and keep its `unit:` line if it has one. Every other class keeps its date. |
| Reorder classes | Move the entries. A date belongs to a position in the list. |
| Add slides or a handout | List it under `materials:` on the class, with `url:` once students can open it, or `tbd: true` until then. |
| Record a one-off fact, such as a room change | Add `note:` to the class. |
| Add a guest speaker | Add `speaker: true` or `speaker: Their Name` to the class. The page adds "Speaker questions due" from the `speaker_due` block, so do not type that deadline. |
| Assign a reading | Add an entry under `readings` with the date of the class that discusses it. The page adds the reflection deadline from the `reflections` block. A reading on a speaker's day gets no reflection deadline, because the speaker questions are the one thing students send that day. |
| Give an assignment its dates | Add `launch:` and `due:` to it under `assignments`. Both must be class days. |
| Add a final project milestone | Add an entry under `milestones`. One that falls in finals week also says `finals: true`. On a day other than the exam day it needs a `time:` of its own. |
| Set a deadline on a weekday with no class | Add `off_grid: true` and a `time:` of its own, such as `time: "5:00pm"`, to the assignment or milestone. The page shows it, with its own day and time, on the class before it. |
| Add a link students need all term | Add it under `links`, once students can open it. |

Each deadline is typed once, in one place. Each due time is stated once too, in one of three
blocks. Assignments, activities and milestones are due before class (`calendar.due_time`). Reading
reflections are due at 5:00pm the day before class (`reflections.due`). Speaker questions follow
`speaker_due`, which is set to 5:00pm the day before the visit. The instructor settled that time
on Dec 20, 2026.

Two habits keep YAML from changing what you typed. Put text in quotes when it holds a colon or a
`#`, as in `topic: "Lab #1: image classifiers"`. Put a comment on a line of its own.

## What the build refuses

Students act on this page, so a schedule with a mistake must not reach them. The build stops and
writes no page in each of these cases.

- The `meetings` list has more or fewer entries than the calendar has class days.
- A deadline, a reading, or the day an assignment is handed out falls on a day with no class or on
  a break. A deadline marked `off_grid: true` may fall on a weekday with no class, and the final
  exam slot counts as a class day.
- A deadline on a day with no class has no `time:` of its own. "Before class" says nothing on
  such a day.
- The final exam, or a deadline marked `finals: true`, falls outside the college's final
  examination period.
- A date does not exist, such as Feb 30.
- An assignment is due before the day it is handed out, or two assignments share an `id`.
- A class names a unit that `units` does not declare, or a declared unit never starts.
- A key is misspelled or written twice. Without this check the build would skip it, and its
  deadline would be missing from the page.
- A key is set where the page would not use it: a material with both `tbd: true` and a link, an
  assignment with a `label` beside `parts`, or a reading with a `label` and no `url`.
- Unquoted text is followed by ` #`, as in `topic: Lab #1`. YAML would show "Lab" and drop the
  rest.
- A list or a mapping stands where the page shows text, as in `impact: [bias, fairness]`.
- A link does not start with `https://`, `http://` or `mailto:`, or it is the editing address of a
  Google Form.

The build cannot tell whether a link works or whether students may open it. Check that by hand
before you add the link.

```
$ python3 build.py
Schedule did not build:

  - A4 due: 2027-03-16 falls on Spring break.
```

## Looking at the page

```bash
pip install pyyaml
python3 build.py
```

The build writes `_site/index.html`. Open that file in a browser. `_site/` is build output: it is
not committed and never edited by hand.

Every push to `main` and every pull request runs the same build on GitHub, so a pull request shows
a failed check when its schedule does not build. After the build, a push to `main` publishes the
page.

## Publishing

The page is published with GitHub Pages at <https://shilad.github.io/comp-194-ai-website/>, since
Dec 21, 2026. Two things make that work.

- In the repository's settings, under Pages, the source is "GitHub Actions".
- The `deploy` job in `.github/workflows/build.yml` runs after the build on every push to `main`
  and puts `_site/` on the web.

A pull request only builds, so nothing is published before a merge. When the schedule does not
build, nothing is published, and the page stays as it was. The page usually changes within a few
minutes of a merge. To publish again without a change, start the workflow by hand on `main`, from
the repository's Actions tab. To take the page off the web, unpublish the site in the repository's
Pages settings.

## Where the design comes from

The build is adapted from the schedule site of COMP 440, Collective Intelligence
([source](https://github.com/shilad/comp440-website),
[page](https://shilad.github.io/comp440-website/)). Four things differ.

- The page has a Week column. Week 1 is the week of the first class, and spring break is Week 8,
  as in the syllabus.
- Reading reflections and speaker questions are due the day before class, so the page prints
  that weekday with the time.
- The table ends with the final exam slot. Its date is checked against the registrar's final
  examination period.
- The page has no list of department events.

The build is also stricter than the original. Several of the checks under "What the build
refuses" are new here, among them the checks for a key the build does not read, a key written
twice, and text cut short by a `#`. Until the course has a submission form, each "Submit
reflection" and "Submit questions" link shows as TBD.

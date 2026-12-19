# COMP 194 course site

The course site for COMP 194 (AI Foundations, Macalester College), Spring 2027. Instructor: Shilad
Sen. The site is one page, the week-by-week schedule. `build.py` builds it from `schedule.yml`.

## State as of Dec 19, 2026

**The site is not published.** `.github/workflows/build.yml` builds the page and checks the
schedule. It deploys nothing. Do not turn on GitHub Pages or add a deploy job until the instructor
says so.

**This repository is public.** Anyone can read what is pushed here, whether or not the site is
published.

The schedule holds only what the draft syllabus of Dec 18, 2026 settles: the term's dates, six
units with their weeks and assignments, and the final exam slot. Every class topic is TBD.

## Who decides what

Course facts come from the instructor. The syllabus is his. `shilad/comp-194-ai-main`, which is
private, links the syllabus and records what is still open. When the syllabus does not settle
something, leave it out or mark it TBD. Students act on this page, so a visible gap is safer than
a guess.

The page names no person. It links the instructor's office hours. The course has other teaching
staff, and they are named here only when the instructor says so. Student names and student work
never go in this repository.

How the schedule is modeled and drawn is this repository's concern. Edits usually come from a
session in `shilad/comp-194-ai-main`, where this repository is mounted as `website/`.

## Changing the schedule

Edit `schedule.yml`, then run `python3 build.py` before every push. `_site/` is build output:
never edit it and never commit it. `README.md` lists the common changes.
`python3 build.py --list` shows which entry of `meetings` falls on which date.

Work from the YAML you want, and check each fact against its source before it ships. The source
is the syllabus for a policy or a title, the registrar for a date, and the file itself for a link.

## Rules of the design

These five rules are the design. Keep them when you change the build.

1. No date is typed without a check. Class dates come from `calendar`. Every other date is typed
   once and checked. A deadline must fall on a class day, unless it says `off_grid: true` (a
   weekday inside the term, shown on the class before it) or `finals: true` (a day inside
   `calendar.finals`). The final exam date is checked against `calendar.finals` too. Anything new
   that carries a date goes through `place()` and `by_date`, so the build has one date path.
2. Every fact is declared once. A due time is one string in one block. An assignment's dates live
   on the assignment. Week numbers and each unit's weeks are computed, never typed.
3. The build refuses a schedule that contradicts itself, on pull requests too. It also refuses a
   key it does not read and a key written twice, because either one can drop a deadline from the
   page without a word. When the build learns a new key, add it to `KEYS` in the same change.
4. A link is verified before it ships. Check that the file exists and that students can open it.
   Link a Google Form by its `/viewform` address, never `/edit`, which opens the form editor. Link
   a Drive file by its `/view` address.
5. Status stays honest. What is not settled shows as TBD: an empty `topic:`, a material with
   `tbd: true`, an assignment with no dates, a submit link with no form. Do not present a plan as
   settled.

## What comes from the syllabus

Three blocks state course policy. Change them only when the syllabus changes.

- `calendar.due_time` is "before class". Assignments, activities and milestones are due before
  class on the due date.
- `reflections.due` is 5:00pm the day before class.
- `speaker_due` places "Speaker questions due" on each speaker's class. The syllabus gives two
  times for it: 5:00pm the day before class, and 8:00 AM. The block follows the first, and its
  comment says how to switch. The instructor has not settled this.

The calendar comes from the syllabus and from the registrar's pages, which `schedule.yml` links.
Classes meet Tuesday and Thursday from Jan 26 to Apr 29, 2027. Spring break is Mar 13 to 21. The
final exam slot is Thu May 6, 8:00 to 10:00am.

## Build

```
pip install pyyaml
python3 build.py          # check the schedule, then write _site/index.html
python3 build.py --list   # print each slot with its date, week and unit
```

The build exits non-zero and writes no page when the schedule does not hold together. After a
good build it prints what is still open: topics set and TBD, materials linked and TBD, assignments
without dates, readings without a form, and speaker days without a reading.

The repository has no test suite. Before you change `build.py`, build one schedule that uses the
feature and one that breaks it. Look at the page at desktop and phone width, in light and dark.

## What differs from the COMP 440 site

The build started as a copy of `shilad/comp440-website`. Read that repository's `build.py` before
you move a feature from one site to the other.

- `week_of()` numbers the weeks. Week 1 is the Monday-to-Sunday week of the first class, and a
  break week keeps its number.
- Units take the place of modules. A unit is declared under `units`, and its heading shows its
  weeks, its impact theme and its assignments. An assignment is on the page before it has dates.
- A reflection is due the day before class, so the page prints the weekday: "reflection due Mon
  5:00pm".
- `speaker_due.when` has a third value, `day_before`.
- `final_exam` adds the exam row. A deadline marked `finals: true` is shown on that row.
- `off_grid: true` works on an assignment's own `due`, on a milestone and on a form, as well as on
  a part.
- A reading with no submission form shows its submit link as TBD. In COMP 440 a missing
  `reflections.form_url` stops the build.
- Two things are left out. The first is the department events list (`events.yml` and
  `tools/fetch_events.py`). The second is `form_prefill` with `form_option`, which opens the
  submission form with the right reading selected. Port `form_prefill` when the course has a form.

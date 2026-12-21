# COMP 194 course site

The course site for COMP 194 (AI Foundations, Macalester College), Spring 2027. Instructor: Shilad
Sen. The site is one page, the week-by-week schedule. `build.py` builds it from `schedule.yml`.

## State as of Dec 21, 2026

**The site is published** at <https://shilad.github.io/comp-194-ai-website/>. The instructor asked
for that on Dec 21, 2026, and he called the page a draft. `.github/workflows/build.yml` builds the
page and checks the schedule on every push and every pull request. On a push to `main` it also
publishes the page. What is merged to `main` is what students see, usually within a few minutes.
On Dec 21, 2026 the syllabus did not give students the address yet: it said "link TBD".

**This repository is public.** Anyone can read what is pushed here, on any branch.

The schedule holds what the draft syllabus of Dec 18, 2026 settles: the term's dates, six
units with their weeks and assignments, and the final exam slot. Every class topic is TBD.

One entry comes from the instructor and is not in the syllabus yet. On Dec 21, 2026 he said
that class does not meet during MSCS Capstone Days, and that students attend two capstone
presentations. The schedule shows Thu Mar 4, 2027 as a day with no class.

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
never edit it and never commit it. `README.md` lists the common changes. A merge to `main`
publishes the page, so open the page after a merge and read the rows you changed.
`python3 build.py --list` shows which entry of `meetings` falls on which date.

Work from the YAML you want, and check each fact against its source before it ships. The source
is the syllabus for a policy or a title, the registrar for a date, and the file itself for a link.

## Rules of the design

These five rules are the design. Keep them when you change the build.

1. No date is typed without a check. Class dates come from `calendar`. Every other date is typed
   once and checked. A deadline must fall on a class day, unless it says `off_grid: true` (a
   weekday from the first class to the day before the finals period, shown on the class before
   it) or `finals: true` (a day inside `calendar.finals`). The final exam slot counts as a class
   day, and its date is checked against `calendar.finals`. A deadline on a day with no class
   carries its own `time:`, because "before class" says nothing there. Anything new that carries
   a date goes through `place()` and `by_date`, so the build has one date path.
2. Every fact is declared once. A due time is one string in one block. An assignment's dates live
   on the assignment. Week numbers and each unit's weeks are computed, never typed.
3. The build refuses a schedule that contradicts itself, on pull requests too. It also refuses
   what YAML or the build would otherwise drop without a word: a key it does not read, a key
   written twice, unquoted text followed by ` #`, and a key set where the page would not use it.
   When the build learns a new key, add it to `KEYS` in the same change, and to `TEXT` when the
   page shows its value as text.
4. A link is verified before it ships. Check that the file exists and that students can open it.
   Link a Google Form by its `/viewform` address, never `/edit`, which opens the form editor. Link
   a Drive file by its `/view` address. The build refuses a link that does not start with
   `https://`, `http://` or `mailto:`, and a form's `/edit` address. It cannot tell whether a
   link works or whether students may open it, so that check stays with you.
5. Status stays honest. What is not settled shows as TBD: an empty `topic:`, a material with
   `tbd: true`, an assignment with no dates, a submit link with no form. Do not present a plan as
   settled.

## What comes from the syllabus

Three blocks state course policy. Change them only when the syllabus changes.

- `calendar.due_time` is "before class". Assignments, activities and milestones are due before
  class on the due date.
- `reflections.due` is 5:00pm the day before class.
- `speaker_due` places "Speaker questions due" on each speaker's class, at 5:00pm the day before
  class. The instructor settled this time on Dec 20, 2026. On Dec 21 he changed the one line of
  the syllabus that still said 8:00 AM, so the syllabus now gives this time in both places.

One rule does not come from the syllabus. A reading on a speaker's day gets no reflection deadline
and no "Submit reflection" link, because the speaker questions are the one thing students send
that day. The rule is carried over from the COMP 440 site. The instructor has not confirmed it for
this course, and the build prints how many readings it applies to.

The calendar comes from the syllabus and from the registrar's pages, which `schedule.yml` links.
Classes meet Tuesday and Thursday from Jan 26 to Apr 29, 2027. Spring break is Mar 13 to 21. The
final exam slot is Thu May 6, 8:00 to 10:00am.

MSCS Capstone Days are Thu Mar 4 and Fri Mar 5, 2027. Those dates come from the instructor's
calendar. The department's page gave no dates for 2027 when it was read on Dec 21, 2026. Class
does not meet on Thu Mar 4, which leaves 25 class meetings.

## Build

```
pip install pyyaml
python3 build.py          # check the schedule, then write _site/index.html
python3 build.py --list   # print each slot with its date, week and unit
```

The build exits non-zero and writes no page when the schedule does not hold together. After a
good build it prints what is still open: topics set and TBD, materials linked and TBD, assignments
without dates, readings without a form, readings on a speaker day, and speaker days without a
reading.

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
  a part. The day may fall after the last class, up to the day before the finals period.
- A deadline on a day with no class must carry its own `time:`, and the page shows that time
  beside the day.
- `speaker_due.time` is shown with `prior_meeting` as well as with `visit_day`.
- The loader refuses unquoted text followed by ` #`, and it reports a date that does not exist
  with its line.
- Several mistakes that the COMP 440 build lets through are refused: a material with both `tbd`
  and `url`, a `label` beside `parts`, a reading `label` with no `url`, an assignment due before
  its `launch`, an assignment `id` used twice, a link with no `https://`, and a list or a mapping
  where the page shows text.
- A reading with no submission form shows its submit link as TBD. In COMP 440 a missing
  `reflections.form_url` stops the build.
- Two things are left out. The first is the department events list (`events.yml` and
  `tools/fetch_events.py`). The second is `form_prefill` with `form_option`, which opens the
  submission form with the right reading selected. Port `form_prefill` when the course has a form.

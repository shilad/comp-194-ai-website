#!/usr/bin/env python3
"""Build the COMP 194 course site from schedule.yml.

Derives every meeting date and week number from the calendar block, joins
deadlines onto the grid, and refuses to build if the data contradicts itself.
Writes _site/index.html.

Usage:
    python3 build.py          validate, then write _site/index.html
    python3 build.py --list   print each slot with its date, week and unit
"""
import datetime as dt
import html
import sys
import textwrap
from pathlib import Path

import yaml

HERE = Path(__file__).parent
DAYS = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}

errors: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


class Loader(yaml.SafeLoader):
    """yaml.safe_load, with three quiet mistakes turned into errors.

    A key written twice in one block: PyYAML keeps the second and says
    nothing, so a second `milestones:` lower in the file would replace the
    first, and the first one's deadlines would leave the page.

    Unquoted text followed by ` #` on the same line: YAML reads the rest of the
    line as a comment, so `topic: Lab #1` would show as "Lab". A date, a number
    or `true` may still have a comment after it, since no text is lost there.

    A date that does not exist, such as 2027-02-30: PyYAML stops with an error
    that names no line.
    """

    def construct_scalar(self, node):
        end = node.end_mark
        if (isinstance(node, yaml.ScalarNode) and node.style is None
                and node.tag == "tag:yaml.org,2002:str"
                and node.value != "" and end.buffer is not None):
            rest = end.buffer[end.pointer:].split("\n", 1)[0]
            if rest[:1] in (" ", "\t") and rest.lstrip(" \t").startswith("#"):
                raise yaml.constructor.ConstructorError(
                    None, None,
                    f"`{node.value}` is followed by `{rest.strip()}`, and YAML "
                    f"reads everything from the # on as a comment, so it would "
                    f"be left off the page. Put the whole value in quotes, or "
                    f"move the comment to a line of its own",
                    end)
        return super().construct_scalar(node)

    def construct_date(self, node):
        try:
            return self.construct_yaml_timestamp(node)
        except ValueError as err:
            raise yaml.constructor.ConstructorError(
                None, None,
                f"`{node.value}` is not a date that exists ({err})",
                node.start_mark)

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key, _ in node.value:
            if not isinstance(key, yaml.ScalarNode):
                continue
            if key.value in seen:
                raise yaml.constructor.ConstructorError(
                    None, None,
                    f"the key `{key.value}` is written twice in one block",
                    key.start_mark)
            seen.add(key.value)
        return super().construct_mapping(node, deep=deep)


Loader.add_constructor("tag:yaml.org,2002:timestamp", Loader.construct_date)


def derive_dates(cal: dict) -> list[dt.date]:
    """Walk the term, keeping only the configured meeting days."""
    want = {DAYS[d] for d in cal["days"]}
    out, day = [], cal["first"]
    while day <= cal["last"]:
        if day.weekday() in want:
            out.append(day)
        day += dt.timedelta(days=1)
    return out


def week_of(date: dt.date, first: dt.date) -> int:
    """Week 1 is the Monday-to-Sunday week that holds the first class.

    `first` is the first class day, which can be later than `calendar.first`.

    A break week keeps its number, so the week after spring break is not
    renumbered. That is how the syllabus counts: "Weeks 7 and 9".
    """
    start = first - dt.timedelta(days=first.weekday())
    return (date - start).days // 7 + 1


def weeks_text(weeks: list[int]) -> str:
    """[1, 2] -> "Weeks 1 to 2"; [3] -> "Week 3"; [7, 9] -> "Weeks 7 and 9"."""
    weeks = sorted(set(weeks))
    if not weeks:
        return ""
    runs, start, prev = [], weeks[0], weeks[0]
    for w in weeks[1:]:
        if w != prev + 1:
            runs.append((start, prev))
            start = w
        prev = w
    runs.append((start, prev))
    parts = [str(a) if a == b else f"{a} to {b}" for a, b in runs]
    text = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    return ("Week " if len(weeks) == 1 else "Weeks ") + text


def day_and_time(date: dt.date, days_before: int, time: str) -> str:
    """A deadline set relative to a class: "Mon 5:00pm" for a Tuesday class."""
    if not days_before:
        return time
    return f"{(date - dt.timedelta(days=days_before)).strftime('%a')} {time}"


def is_text(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def is_date(value) -> bool:
    """A calendar date. A date with a time of day is refused: a time goes in
    `time:`, and a date with one never equals a class date."""
    return isinstance(value, dt.date) and not isinstance(value, dt.datetime)


def link_ok(value, where: str) -> None:
    """Refuse a link that would break on the page.

    A link with no `https://` in front is read as a path on this site, so it
    opens nothing. (`http://` and `mailto:` are accepted too.) A Google Form's
    editing address sends a student to the form editor. The build cannot tell
    whether a link works or whether students may open it: that check is still
    done by hand.
    """
    if value is None:
        return
    if not (isinstance(value, str)
            and value.startswith(("https://", "http://", "mailto:"))):
        fail(f"{where}: a link starts with https://, http:// or mailto: "
             f"(found {value!r}).")
    elif "docs.google.com/forms/" in value and "/edit" in value:
        fail(f"{where}: this is the form's editing address. Link the address "
             f"that ends in /viewform.")


# The keys this build reads, block by block. A key outside these is a typo
# until proven otherwise: `milestone:` for `milestones:`, or `Due:` for `due:`,
# would otherwise be dropped without a word, and a deadline would be missing
# from the page. A new key is added here in the same change that reads it.
KEYS = {
    "schedule.yml": {"course", "links", "calendar", "final_exam", "reflections",
                     "speaker_due", "units", "assignments", "readings",
                     "milestones", "other_due", "meetings"},
    "course": {"code", "title", "term", "meets", "room"},
    "calendar": {"days", "first", "last", "finals", "due_time"},
    "calendar.finals": {"first", "last"},
    "final_exam": {"date", "time", "topic", "materials", "note"},
    "reflections": {"due", "form_url"},
    "reflections.due": {"days_before", "time"},
    "speaker_due": {"when", "time", "items"},
    "speaker_due item": {"label", "url"},
    "link": {"text", "url"},
    "unit": {"id", "title", "impact"},
    "assignment": {"id", "title", "unit", "launch", "due", "url", "kind",
                   "label", "parts", "time", "off_grid"},
    "assignment part": {"label", "due", "url", "off_grid", "time"},
    "reading": {"date", "cite", "url", "label", "sources", "note"},
    "reading source": {"text", "url"},
    "milestone": {"date", "label", "url", "finals", "time", "off_grid"},
    "other_due entry": {"date", "label", "url", "time", "off_grid"},
    "meeting": {"unit", "topic", "note", "speaker", "materials", "break"},
    "material": {"text", "url", "tbd"},
}


# The keys whose value the page shows as text. A list or a mapping there would
# be printed as Python, brackets and all, and `true` as "True".
TEXT = {
    "course": {"code", "title", "term", "meets", "room"},
    "final_exam": {"topic", "note"},
    "unit": {"title", "impact"},
    "assignment": {"title", "label", "kind"},
    "assignment part": {"label"},
    "reading": {"cite", "label", "note"},
    "reading source": {"text"},
    "milestone": {"label"},
    "other_due entry": {"label"},
    "meeting": {"topic", "note", "break"},
    "material": {"text"},
    "link": {"text"},
    "speaker_due item": {"label"},
}


def known(kind: str, mapping, where: str = "") -> bool:
    """Record a failure for a block that is not a mapping, has an unknown key,
    or has something other than text where the page shows text.

    Returns False only when the block is not a mapping at all, so the caller
    can skip it.
    """
    where = where or kind
    if not isinstance(mapping, dict):
        fail(f"{where}: expected keys and values, found {mapping!r}.")
        return False
    extra = sorted((str(k) for k in mapping if k not in KEYS[kind]))
    if extra:
        fail(f"{where}: unknown key {', '.join(f'`{k}`' for k in extra)}. "
             f"The keys read here are: {', '.join(sorted(KEYS[kind]))}.")
    for key in sorted(TEXT.get(kind, ())):
        value = mapping.get(key)
        if value is not None and (isinstance(value, bool)
                                  or not isinstance(value, (str, int, float))):
            fail(f"{where}: `{key}` takes text (found {value!r}).")
    return True


def listed(data: dict, key: str) -> list:
    """A block that holds a list, such as `readings`. Empty when absent."""
    value = data.get(key)
    if value is None:
        return []
    if not isinstance(value, list):
        fail(f"{key}: expected a list, with one `- ` entry per item.")
        return []
    return value


def materials_of(entry: dict, where: str) -> list:
    out = []
    for m in listed(entry, "materials"):
        if not known("material", m, f"{where}, a material"):
            continue
        if m.get("text") in (None, ""):
            fail(f"{where}: every material needs `text`.")
            continue
        name = f'{where}, the material "{m["text"]}"'
        if m.get("tbd") is not None and not isinstance(m["tbd"], bool):
            fail(f"{name}: `tbd` is `true`, or left out.")
            continue
        if m.get("tbd") and m.get("url"):
            fail(f"{name}: it has a link, so remove `tbd`. The page would "
                 f"show TBD and drop the link.")
            continue
        link_ok(m.get("url"), name)
        out.append(m)
    return out


def assemble(data: dict):
    """Join everything in schedule.yml onto the derived grid.

    Returns the model the renderer needs, or None when the data cannot be laid
    out at all. Every contradiction found on the way is recorded with fail().
    """
    if not known("schedule.yml", data):
        return None
    course, cal = data.get("course"), data.get("calendar")
    if not (known("course", course) and known("calendar", cal)):
        return None
    missing = [k for k in ("code", "title", "term", "meets") if not course.get(k)]
    if missing:
        fail(f"course: missing {', '.join(f'`{k}`' for k in missing)}.")
        return None
    course["links"] = [l for l in listed(data, "links") if known("link", l)]
    for l in course["links"]:
        if not (l.get("text") and l.get("url")):
            fail("links: every link needs `text` and `url`.")
            return None
        link_ok(l["url"], f'links, "{l["text"]}"')
    days = cal.get("days")
    if (not isinstance(days, list) or not days
            or any(not isinstance(d, str) or d not in DAYS for d in days)):
        fail(f"calendar.days must be a list of {', '.join(DAYS)}.")
        return None
    if not (is_date(cal.get("first")) and is_date(cal.get("last"))
            and cal["first"] <= cal["last"]):
        fail("calendar needs `first` and `last` dates, first before last.")
        return None
    if not is_text(cal.get("due_time")):
        fail('calendar.due_time must be text, such as "before class".')
        return None
    grid = derive_dates(cal)
    if not grid:
        fail("calendar: no class day falls between `first` and `last`.")
        return None
    entries = []
    for n, m in enumerate(listed(data, "meetings"), 1):
        m = {} if m is None else m
        entries.append(m if known("meeting", m, f"meetings entry {n}") else {})

    if len(entries) != len(grid):
        fail(
            f"{len(entries)} entries in `meetings` but the calendar derives "
            f"{len(grid)} slots ({cal['first']}..{cal['last']}, "
            f"{'/'.join(cal['days'])}). Add or remove an entry."
        )
        return None

    # Units are declared once, in order, and a meeting starts one by its id.
    units: dict[str, dict] = {}
    unit_list = listed(data, "units")
    if data.get("units") is not None and not isinstance(data["units"], list):
        return None
    for u in unit_list:
        if not known("unit", u):
            continue
        if not (is_text(u.get("id")) and u.get("title")):
            fail("units: every unit needs `id` and `title`.")
            continue
        if u["id"] in units:
            fail(f"units: `{u['id']}` is declared twice.")
            continue
        units[u["id"]] = {"id": u["id"], "title": u["title"],
                          "impact": u.get("impact"), "weeks": [],
                          "assignments": [], "started": False}

    # Zip entries onto the derived grid; carry the unit down.
    rows, unit = [], None
    for date, entry in zip(grid, entries):
        if "unit" in entry:
            unit = entry["unit"]
            if not is_text(unit):
                fail(f"{date}: `unit:` takes the id of a unit declared under "
                     f"`units`.")
                unit = None
            elif unit not in units:
                fail(f"{date}: unit `{unit}` is not declared under `units`.")
            elif units[unit]["started"]:
                fail(f"{date}: unit `{unit}` starts twice. A unit is one run "
                     f"of meetings.")
            else:
                units[unit]["started"] = True
        is_break = "break" in entry
        # A break is in place of everything else. A topic, speaker, materials
        # or note left on it would be dropped from the page without a word.
        left = [k for k in ("topic", "speaker", "materials", "note")
                if is_break and entry.get(k)]
        if left:
            fail(f"{date}: a break carries nothing else. Remove "
                 f"{', '.join(f'`{k}`' for k in left)}, or remove `break`.")
        # `speaker:` is true, or the speaker's name. Anything else, such as a
        # list of two names, would show as "to be named" and lose the names.
        speaker = entry.get("speaker", False)
        if "speaker" in entry and not (isinstance(speaker, bool)
                                       or is_text(speaker)):
            fail(f"{date}: `speaker:` is `true` or the speaker's name.")
            speaker = False
        row = {
            "date": date,
            "week": week_of(date, grid[0]),
            "unit": unit,
            "topic": (entry.get("break") or "No class") if is_break
                     else entry.get("topic"),
            "is_break": is_break,
            "is_exam": False,
            "speaker": speaker,
            "speaker_name": speaker if isinstance(speaker, str) else None,
            "materials": materials_of(entry, f"the meeting on {date}"),
            # A one-off fact about this meeting, such as a room change.
            "note": entry.get("note"),
            "due": [],
        }
        rows.append(row)
        if unit in units and not is_break:
            units[unit]["weeks"].append(row["week"])
    if units and rows and rows[0]["unit"] is None:
        fail("The first entry in `meetings` must start a unit: add `unit: <id>`.")
    for u in units.values():
        if not u["started"]:
            fail(f"units: `{u['id']}` is declared but no meeting starts it.")

    # The college's final examination period, declared once. The final exam slot
    # and every deadline marked `finals: true` are checked against it.
    period = None
    fin = cal.get("finals")
    if fin and not known("calendar.finals", fin):
        return None
    if fin:
        f0, f1 = fin.get("first"), fin.get("last")
        if not (is_date(f0) and is_date(f1)):
            fail("calendar.finals needs `first` and `last` dates.")
        elif not (cal["last"] < f0 <= f1):
            fail(f"calendar.finals ({f0} to {f1}) must come after the last "
                 f"meeting ({cal['last']}), first before last.")
        else:
            period = (f0, f1)

    # The final exam slot is the one row whose date is typed. It is not on the
    # meeting grid, so it is checked against the finals period instead.
    exam = None
    fx = data.get("final_exam")
    if fx and not known("final_exam", fx):
        return None
    if fx:
        xd = fx.get("date")
        if not is_date(xd):
            fail("final_exam needs a `date`, such as 2027-05-06.")
        elif not fin:
            fail("final_exam needs calendar.finals, the registrar's exam "
                 "period, to be checked against.")
        elif period and not (period[0] <= xd <= period[1]):
            fail(f"final_exam: {xd} is outside the finals period "
                 f"({period[0]} to {period[1]}).")
        elif period:
            if fx.get("time") is not None and not is_text(fx.get("time")):
                fail('final_exam.time must be text in quotes, such as '
                     '"8:00 to 10:00am".')
            exam = {
                "date": xd, "week": None, "unit": unit,
                "topic": fx.get("topic"), "time": fx.get("time"),
                "is_break": False, "is_exam": True, "speaker": False,
                "speaker_name": None,
                "materials": materials_of(fx, "final_exam"),
                "note": fx.get("note"), "due": [],
            }

    by_date = {r["date"]: r for r in rows}
    if exam:
        by_date[exam["date"]] = exam

    def place(date, label, kind, url=None, time=None, links=None, note=None,
              off_grid=False, finals=False, at=None):
        if not is_date(date):
            fail(f"{label}: needs a date, written like 2027-02-11 with no "
                 f"quotes.")
            return
        if time is not None and not is_text(time):
            fail(f'{label}: put its time in quotes, such as "5:00pm".')
            return
        row, day = by_date.get(date), None
        # A deadline in finals week falls after the last meeting, so it can be
        # neither a class meeting nor `off_grid`. It says `finals: true` and is
        # checked against `calendar.finals`. It is shown on the final exam row,
        # or on the last meeting when the course has no exam row, with its own
        # day when that differs from the row's.
        if finals:
            if period is None:
                if not fin:
                    fail(f"{label}: `finals: true` needs calendar.finals "
                         f"with `first` and `last`.")
                return
            if not (period[0] <= date <= period[1]):
                fail(f"{label}: {date} is outside the finals period "
                     f"({period[0]} to {period[1]}).")
                return
            if off_grid:
                fail(f"{label}: give `finals` or `off_grid`, not both.")
                return
            if exam is not None:
                row = exam
                day = (None if date == exam["date"]
                       else date.strftime("%a, %b %-d"))
            else:
                row, day = rows[-1], date.strftime("%a, %b %-d")
                if row["is_break"]:
                    fail(f"{label}: the last meeting is {row['topic']}.")
                    return
        # A deadline on a day the class does not meet must say `off_grid: true`,
        # so a mistyped date still fails. It is still checked against the grid: a
        # weekday inside the term, shown with its own day on the meeting before it.
        if off_grid:
            prior = [r for r in rows if r["date"] < date]
            if row is not None:
                fail(f"{label}: {date} is a class meeting; drop `off_grid`.")
                return
            # After the last class it may run up to the day before the finals
            # period, where `finals: true` takes over.
            end = period[0] - dt.timedelta(days=1) if period else cal["last"]
            if date > end or date.weekday() > 4 or not prior:
                fail(f"{label}: off-grid {date} must be a weekday after the "
                     f"first meeting and "
                     f"{'before the finals period' if period else 'inside the term'}.")
                return
            row, day = prior[-1], date.strftime("%a, %b %-d")
            if row["is_break"]:
                fail(f"{label}: off-grid {date} would be shown on the class "
                     f"before it, and that is {row['topic']}. Give it a class "
                     f"day.")
                return
        if row is None:
            fail(f"{label}: {date} is not a class meeting.")
        elif row["is_break"]:
            fail(f"{label}: {date} falls on {row['topic']}.")
        elif day and not time:
            # `day` is set when the deadline's own day is not the row's, so no
            # class meets that day and the common due time says nothing.
            fail(f'{label}: no class meets on {date:%a, %b %-d}, so '
                 f'"{cal["due_time"]}" says nothing there. Give it its own '
                 f'`time:`, such as "5:00pm".')
        else:
            row["due"].append({"label": label, "kind": kind, "url": url,
                               "time": time or cal["due_time"],
                               "links": links, "note": note,
                               "day": day, "at": at})

    ids = set()
    for a in listed(data, "assignments"):
        if not known("assignment", a):
            continue
        aid = a.get("id")
        if not (is_text(aid) and a.get("title")):
            fail("assignments: every assignment needs `id` and `title`, "
                 "both text.")
            continue
        if aid in ids:
            fail(f"assignments: `{aid}` is declared twice.")
            continue
        ids.add(aid)
        link_ok(a.get("url"), aid)
        launch = a.get("launch")
        if launch is not None and not is_date(launch):
            fail(f"{aid} launch: needs a date, written like 2027-02-02 with "
                 f"no quotes.")
            launch = None
        elif launch is not None:
            row = by_date.get(launch)
            if row is None or row["is_break"]:
                fail(f"{aid} launch: {launch} is not a class meeting.")
            else:
                row["materials"] = list(row["materials"]) + [
                    {"text": f"{a['title']} (assigned)", "url": a.get("url")}
                ]
        # `kind` defaults to assignment; an in-class activity says
        # `kind: activity` so its due entry is labelled as one. `label` overrides
        # the ID-derived "A1 due" text. An assignment handed in in stages lists
        # them under `parts`, each with its own label, due date and optional
        # url; it then has no `due` of its own.
        if a.get("due") and a.get("parts"):
            fail(f"{aid}: give `due` or `parts`, not both.")
        if a.get("label") and a.get("parts"):
            fail(f"{aid}: with `parts`, put `label` on each part.")
        parts = [p for p in listed(a, "parts")
                 if known("assignment part", p, f"{aid}, a part")]
        if not parts and a.get("due"):
            parts = [{"due": a["due"], "label": a.get("label"),
                      "off_grid": a.get("off_grid", False)}]
        elif a.get("off_grid"):
            fail(f"{aid}: `off_grid` goes with `due`. With `parts`, put it on "
                 f"the part.")
        for p in parts:
            link_ok(p.get("url"), f"{aid}, a part")
            if launch and is_date(p.get("due")) and p["due"] < launch:
                fail(f"{aid}: it is due on {p['due']}, before it is handed "
                     f"out on {launch}.")
            place(p.get("due"), p.get("label") or f"{aid.upper()} due",
                  a.get("kind") or "assignment", p.get("url") or a.get("url"),
                  time=p.get("time") or a.get("time"),
                  off_grid=p.get("off_grid", False))
        # `unit` puts the assignment on that unit's heading, where it stays
        # visible before it has dates. An assignment with neither would be
        # declared here and shown nowhere, so that is refused.
        uid = a.get("unit")
        if uid is not None:
            if not is_text(uid) or uid not in units:
                fail(f"{aid}: unit `{uid}` is not declared under `units`.")
            else:
                tbd = (None if parts else
                       "due date TBD" if launch else "dates TBD")
                units[uid]["assignments"].append(
                    {"title": a["title"], "url": a.get("url"), "tbd": tbd})
        elif not (parts or launch):
            fail(f"{aid}: it has no `unit` and no dates, so it would not "
                 f"appear on the page.")

    # A reading creates its own reflection deadline. The reading is declared
    # once with its citation and link; when the reflection is due and where it
    # is handed in come from the `reflections` policy block, so they are never
    # repeated per reading.
    refl = data.get("reflections") or {}
    if not known("reflections", refl):
        return None
    link_ok(refl.get("form_url"), "reflections.form_url")
    rdue = refl.get("due")
    days_before, rtime = 0, None
    if rdue is not None and not known("reflections.due", rdue):
        return None
    if rdue is not None:
        days_before, rtime = rdue.get("days_before", 0), rdue.get("time")
        if (not isinstance(days_before, int) or isinstance(days_before, bool)
                or days_before < 0):
            fail("reflections.due.days_before must be a whole number of days, "
                 "0 or more.")
            days_before = 0
        if not is_text(rtime):
            fail('reflections.due.time must be text in quotes, such as '
                 '"5:00pm".')
            rtime = None
    no_form = on_speaker_day = 0
    for r in listed(data, "readings"):
        if not known("reading", r):
            continue
        if not (is_date(r.get("date")) and r.get("cite")):
            fail("readings: every reading needs `date` and `cite`.")
            continue
        link_ok(r.get("url"), f'{r["date"]}, the reading')
        if r.get("label") and not r.get("url"):
            fail(f'{r["date"]}, the reading: `label` names the link, so it '
                 f'needs `url`.')
        # `label` names the link when "reading" says too little: article,
        # chapter, video. Optional.
        #
        # `sources` is for a reading assembled from several pieces. It stays ONE
        # reading with one reflection; separate `readings` entries would render
        # separate reflection links and imply separate submissions. Each source
        # is {text, url}.
        links = []
        if r.get("url"):
            links.append({"text": r.get("label") or "reading",
                          "url": r["url"]})
        for s in listed(r, "sources"):
            if not known("reading source", s, f'{r["date"]}, a reading source'):
                continue
            if not (s.get("text") and s.get("url")):
                fail(f'{r["date"]}: every reading source needs text and url.')
                continue
            link_ok(s["url"], f'{r["date"]}, the reading source "{s["text"]}"')
            links.append({"text": s["text"], "url": s["url"]})
        # On a speaker day the reading does not get its own reflection: it folds
        # into the speaker questions, one submission. The reading still shows,
        # because it is still work owed before class; what it loses is the
        # submit link, so the only thing to send that day is the speaker item.
        # The rule is carried over from COMP 440. The build prints how many
        # readings it applies to, so it is never applied unseen.
        speaker_day = (by_date.get(r["date"]) or {}).get("speaker")
        at = None
        if speaker_day:
            on_speaker_day += 1
        else:
            # The submit link is the action, the rest are things to open. `act`
            # marks it so the renderer can style it apart. With no form yet it
            # shows as TBD, so the gap is visible on the page.
            if refl.get("form_url"):
                links.append({"text": "Submit reflection",
                              "url": refl["form_url"], "act": True})
            else:
                links.append({"text": "Submit reflection", "tbd": True})
                no_form += 1
            if rtime:
                at = ("reflection due "
                      + day_and_time(r["date"], days_before, rtime))
        # `note` is an instruction that belongs to this reading and nowhere
        # else. Policy that applies to every reading belongs in `reflections`.
        place(r["date"], f'Read {r["cite"]}', "reading", links=links,
              note=r.get("note"), at=at)

    for m in listed(data, "milestones"):
        if not known("milestone", m):
            continue
        if not m.get("label"):
            fail("milestones: every milestone needs `label`.")
            continue
        link_ok(m.get("url"), m["label"])
        place(m.get("date"), m["label"], "project", m.get("url"),
              time=m.get("time"),
              off_grid=m.get("off_grid", False),
              finals=m.get("finals", False))
    for o in listed(data, "other_due"):
        if not known("other_due entry", o):
            continue
        if not o.get("label"):
            fail("other_due: every entry needs `label`.")
            continue
        link_ok(o.get("url"), o["label"])
        place(o.get("date"), o["label"], "other", o.get("url"),
              time=o.get("time"),
              off_grid=o.get("off_grid", False))

    # Speaker deadlines are placed by policy, never entered by hand. A speaker
    # day can owe more than the questions, so `items` is a list.
    sq = data.get("speaker_due") or {}
    if not known("speaker_due", sq):
        return None
    when = sq.get("when", "visit_day")
    if when not in ("day_before", "visit_day", "prior_meeting"):
        fail(f"speaker_due.when: {when!r} (use day_before, visit_day or "
             f"prior_meeting).")
        return None
    stime = sq.get("time")
    if stime is not None and not is_text(stime):
        fail('speaker_due.time must be text in quotes, such as "5:00pm".')
        return None
    if when == "day_before" and not stime:
        fail("speaker_due: `when: day_before` needs `time`.")
        return None
    items = sq.get("items", [{"label": "Speaker questions due"}])
    if not isinstance(items, list) or any(
        not isinstance(i, dict) or not i.get("label") for i in items
    ):
        fail("speaker_due.items must be a list of {label, url?} mappings.")
        return None
    for item in items:
        known("speaker_due item", item)
        link_ok(item.get("url"), f'speaker_due.items, "{item["label"]}"')
    teaching = [r for r in rows if not r["is_break"]]
    for i, row in enumerate(teaching):
        if not row["speaker"]:
            continue
        if when == "prior_meeting" and i == 0:
            fail(f"Speaker window on {row['date']} has no prior meeting.")
            continue
        target = teaching[i - 1] if when == "prior_meeting" else row
        for item in items:
            target["due"].append({
                "label": item["label"], "kind": "speaker",
                "time": stime if when != "day_before" else None,
                "at": (day_and_time(row["date"], 1, stime)
                       if when == "day_before" else None),
                "url": item.get("url"),
            })

    return {"course": course, "cal": cal, "rows": rows, "units": units,
            "exam": exam, "readings_without_form": no_form,
            "readings_on_speaker_days": on_speaker_day}


def e(value) -> str:
    """Escape a value for the page. YAML hands over a number or a date for
    some unquoted values, so everything is turned into text first."""
    return html.escape(str(value))


def course_links(links: list) -> str:
    """The course-level links row: things needed all semester, not tied to a meeting."""
    if not links:
        return ""
    items = "".join(
        f'<li><a href="{e(l["url"])}">{e(l["text"])}</a></li>' for l in links
    )
    return f'<ul class="links">{items}</ul>'


def span_text(dates: list[dt.date]) -> str:
    """The date cell of a break: one day, or the run of days it covers."""
    first, last = dates[0], dates[-1]
    if len(dates) == 1:
        return first.strftime("%a, %b %-d")
    end = (str(last.day) if last.month == first.month
           else last.strftime("%b %-d"))
    joiner = " and " if len(dates) == 2 else " to "
    return f'{first.strftime("%b %-d")}{joiner}{end}'


# A material's title longer than this is cut at a word boundary and ends in an
# ellipsis. 72 characters is under two lines of the Class column on a laptop.
# The full title is kept on the element as `title=`, so hovering shows it, and
# the link still opens the thing itself. A rendering choice, so it lives here
# and not in schedule.yml.
TITLE_MAX = 72


def render(model: dict) -> str:
    course, cal = model["course"], model["cal"]
    rows, units, exam = model["rows"], model["units"], model["exam"]

    def clip(text):
        """Return (shown, full): full is the untrimmed text when it was cut, else None."""
        if len(text) <= TITLE_MAX:
            return text, None
        return textwrap.shorten(text, TITLE_MAX, placeholder="…"), text

    # Materials sit inside the Class column, under the topic, rather than in a
    # column of their own. "What happens in class" against "what you owe before
    # it" is a difference of place, which needs no explaining.
    def materials(row):
        if not row["materials"]:
            return ""
        out = []
        for m in row["materials"]:
            shown, full = clip(str(m.get("text", "")))
            text = e(shown)
            tip = f' title="{e(full)}"' if full else ""
            if m.get("tbd"):
                out.append(f'<li class="tbd"{tip}>{text} <span class="tag">TBD</span></li>')
            elif m.get("url"):
                out.append(f'<li><a href="{e(m["url"])}"{tip}>{text}</a></li>')
            else:
                out.append(f"<li{tip}>{text}</li>")
        caption = '<span class="sec">Materials</span>'
        return f'{caption}<ul class="mat">{"".join(out)}</ul>'

    # Every obligation says what kind it is, in words, so colour does not have
    # to carry it. `other` is named too, so it is not the one unlabelled item in
    # the column and does not read as optional.
    KIND = {"reading": "Reading", "assignment": "Assignment",
            "activity": "Activity", "project": "Project",
            "speaker": "Speaker", "other": "Form"}

    def chip(link):
        if link.get("tbd"):
            return (f'<span class="chip tbd">{e(link["text"])} '
                    f'<span class="tag">TBD</span></span>')
        return (f'<a class="chip{" act" if link.get("act") else ""}" '
                f'href="{e(link["url"])}">{e(link["text"])}</a>')

    def due(row):
        if not row["due"]:
            return ""
        items = ""
        for d in row["due"]:
            # The column heading states the common time; mark only exceptions.
            # A deadline on a day with no class names its own day and time,
            # since the row's are not it. `at` is a time worked out from
            # policy, such as the day before class.
            when = [d["day"]] if d.get("day") else []
            if d.get("at"):
                when.append(d["at"])
            elif d.get("time") and (d.get("day")
                                    or d["time"] != cal["due_time"]):
                when.append(d["time"])
            at = f' <span class="at">{e(", ".join(when))}</span>' if when else ""
            kind = d["kind"]
            lbl = e(d["label"])
            if d.get("url"):
                lbl = f'<a href="{e(d["url"])}">{lbl}</a>'
            out = f'<span class="kind">{e(KIND.get(kind, kind))}</span>' \
                  f'<span class="what">{lbl}{at}</span>'
            # A reading's sources are things to open; the submit link is the
            # thing to do. Both are chips so neither hides inside a run of
            # prose, and the submit one carries the accent.
            chips = list(d.get("links") or [])
            # A speaker item is a submission too. Same shape as a reflection,
            # so they read as two of one thing. With no form yet it shows TBD.
            if kind == "speaker":
                out = f'<span class="kind">{e(KIND[kind])}</span>' \
                      f'<span class="what">{e(d["label"])}{at}</span>'
                chips = [{"text": "Submit questions", "url": d["url"], "act": True}
                         if d.get("url") else
                         {"text": "Submit questions", "tbd": True}]
            if chips:
                out += f'<span class="srcs">{"".join(chip(l) for l in chips)}</span>'
            # An instruction attached to one reading renders under it, so it is
            # read with the thing it applies to rather than as general policy.
            if d.get("note"):
                out += f'<span class="note">{e(d["note"])}</span>'
            items += f'<li class="d-{e(kind)}">{out}</li>'
        return f'<ul class="due">{items}</ul>'

    def unit_row(u):
        """A unit's heading: its title, then its weeks, impact and assignments."""
        meta = []
        if u["weeks"]:
            meta.append(e(weeks_text(u["weeks"])))
        if u.get("impact"):
            meta.append(f'Impact: {e(u["impact"])}')
        for a in u["assignments"]:
            text = e(a["title"])
            if a.get("url"):
                text = f'<a href="{e(a["url"])}">{text}</a>'
            if a.get("tbd"):
                text += f' <span class="tag">{e(a["tbd"])}</span>'
            meta.append(text)
        sub = f'<span class="um">{" · ".join(meta)}</span>' if meta else ""
        return (f'<tr class="modrow"><th colspan="4" scope="rowgroup">'
                f'<span class="ut">{e(u["title"])}</span>{sub}</th></tr>')

    # The week number shows on the first row of each week. The rows after it
    # carry the same words for a screen reader and show nothing.
    def week_cell(text, show):
        if show:
            return f'<td class="wk"><span class="vh wl">Week </span>{e(text)}</td>'
        return f'<td class="wk rep"><span class="vh">Week {e(text)}</span></td>'

    def topic_cell(row):
        if row["topic"]:
            return e(row["topic"])
        return '<span class="tbd">Topic <span class="tag">TBD</span></span>'

    def note_of(row):
        # A one-off fact about that day, such as a room change. It sits under
        # the topic in the smaller text the materials use.
        return f'<span class="mnote">{e(row["note"])}</span>' if row.get("note") else ""

    due_label = f'Due {cal["due_time"]}'
    body, unit, week, i = [], None, None, 0
    while i < len(rows):
        row = rows[i]
        if row["unit"] != unit:
            unit = row["unit"]
            if unit in units:
                body.append(unit_row(units[unit]))
        d = row["date"]
        anchor = d.strftime("%b-%d").lower()
        # A break owes nothing and holds nothing, so it spans rather than
        # carrying an empty Due cell that reads as a deadline someone forgot.
        # Slots in a row with the same reason are one break and take one row.
        if row["is_break"]:
            j = i
            while (j + 1 < len(rows) and rows[j + 1]["is_break"]
                   and rows[j + 1]["topic"] == row["topic"]
                   and rows[j + 1]["unit"] == row["unit"]):
                j += 1
            run = rows[i:j + 1]
            w0, w1 = run[0]["week"], run[-1]["week"]
            wk = week_cell(w0 if w0 == w1 else f"{w0} to {w1}",
                           w0 != week or w0 != w1)
            body.append(
                f'<tr id="{anchor}" class="brk" data-date="{run[-1]["date"].isoformat()}">'
                f'{wk}<td class="dt"><a href="#{anchor}">'
                f'{e(span_text([r["date"] for r in run]))}</a></td>'
                f'<td class="tp" colspan="2">{e(row["topic"])}</td></tr>'
            )
            week, i = w1, j + 1
            continue
        wk = week_cell(row["week"], row["week"] != week)
        week = row["week"]
        speaker = ""
        if row["speaker"]:
            who = (f'Guest speaker: {e(row["speaker_name"])}' if row["speaker_name"]
                   else "Guest speaker to be named")
            speaker = f'<span class="spk">{who}</span>'
        body.append(
            f'<tr id="{anchor}" data-date="{d.isoformat()}">{wk}'
            f'<td class="dt"><a href="#{anchor}">{d.strftime("%a, %b %-d")}</a></td>'
            f'<td class="tp">{topic_cell(row)}{speaker}{note_of(row)}{materials(row)}</td>'
            f'<td class="du" data-label="{e(due_label)}">{due(row)}</td>'
            f"</tr>"
        )
        i += 1

    # The final exam slot closes the table. It has no week number: the weeks
    # count class meetings, and this falls in the exam period after them.
    if exam:
        d = exam["date"]
        anchor = d.strftime("%b-%d").lower()
        time = (f'<span class="tm">{e(exam["time"])}</span>'
                if exam.get("time") else "")
        body.append(
            f'<tr id="{anchor}" class="exam" data-date="{d.isoformat()}">'
            f'<td class="wk rep"></td>'
            f'<td class="dt"><a href="#{anchor}">{d.strftime("%a, %b %-d")}</a>{time}</td>'
            f'<td class="tp">{topic_cell(exam)}<span class="spk">Final exam slot</span>'
            f'{note_of(exam)}{materials(exam)}</td>'
            f'<td class="du" data-label="{e(due_label)}">{due(exam)}</td>'
            f"</tr>"
        )

    sub = [course["term"], course["meets"]]
    if course.get("room"):
        sub.append(str(course["room"]))
    return TEMPLATE.format(
        title=e(f'{course["code"]}: {course["title"]}'),
        term=e(course["term"]),
        sub=e(" · ".join(str(x) for x in sub)),
        due_col=e(cal["due_time"]),
        links=course_links(course.get("links") or []),
        rows="\n".join(body),
        built=dt.date.today().isoformat(),
    )


TEMPLATE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}, {term} schedule</title>
<style>
/* `--line` is a hairline between rows and is deliberately faint (1.28:1 on the
   page background). It must NOT carry a link underline or a chip's border: those
   identify a control, which WCAG 1.4.11 puts at 3:1. `--ctl` is that second
   token, measured at 3.03:1 light and 3.07:1 dark. */
:root {{
  color-scheme:light dark;
  --bg:#fff; --fg:#1a1a1a; --muted:#6b6b6b; --line:#e3e3e3; --ctl:#8f8f8f;
  --accent:#7c2d12; --now:#fffbeb; --nowline:#b45309; --brk:#f7f7f7;
}}
@media (prefers-color-scheme:dark) {{ :root:not([data-theme=light]) {{
  --bg:#16181c; --fg:#e8e8e8; --muted:#9aa0a6; --line:#2c3038; --ctl:#676e7a;
  --accent:#fca5a5; --now:#2a2410; --nowline:#d97706; --brk:#1c1f24;
}} }}
* {{ box-sizing:border-box }}
body {{ margin:0; background:var(--bg); color:var(--fg); font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif; }}
.wrap {{ max-width:1000px; margin:0 auto; padding:2rem 1.25rem 4rem }}
h1 {{ font-size:1.5rem; margin:0 0 .25rem }}
.sub {{ color:var(--muted); margin:0 0 .5rem }}
ul.links {{ list-style:none; margin:0 0 .9rem; padding:0; display:flex; flex-wrap:wrap; gap:.4rem .9rem }}
ul.links a {{ font-size:.9rem; color:inherit; text-decoration:none;
  border:1px solid var(--ctl); border-radius:999px; padding:.2rem .7rem; display:inline-block }}
ul.links a:hover {{ border-color:currentColor }}
/* Read by a screen reader, not drawn. */
.vh {{ position:absolute; width:1px; height:1px; margin:-1px; padding:0;
  overflow:hidden; clip:rect(0 0 0 0); white-space:nowrap; border:0 }}
/* Fixed layout, so the Due column's width is a decision rather than a result. In
   auto layout the widest unbreakable run in any cell sets the column. */
table {{ border-collapse:collapse; width:100%; table-layout:fixed }}
th,td {{ text-align:left; vertical-align:top; padding:.7rem .75rem; border-bottom:1px solid var(--line) }}
thead th {{ font-size:.75rem; text-transform:uppercase; letter-spacing:.05em; color:var(--muted);
  position:sticky; top:0; z-index:4; background:var(--bg); padding-top:.5rem; padding-bottom:.4rem;
  box-shadow:inset 0 -2px 0 var(--line) }}
/* A unit's heading: the title, then one line with its weeks, impact and
   assignments. */
.modrow th {{ background:var(--brk); font-weight:400; padding:.6rem .75rem; border-bottom:1px solid var(--line) }}
.modrow .ut {{ display:block; font-weight:600; color:var(--accent) }}
.modrow .um {{ display:block; font-size:.85rem; color:var(--muted); margin-top:.1rem }}
.modrow .um a {{ color:inherit; text-decoration:underline; text-decoration-color:var(--ctl);
  text-underline-offset:2px }}
.modrow .um a:hover {{ text-decoration-color:currentColor }}
.wk {{ color:var(--muted); font-variant-numeric:tabular-nums }}
.dt {{ white-space:nowrap }}
.dt a {{ color:inherit; text-decoration:none }}
.dt a:hover {{ text-decoration:underline }}
.dt .tm {{ display:block; font-size:.78rem; color:var(--muted) }}
.spk {{ display:block; font-size:.78rem; color:var(--accent); margin-top:.2rem }}
/* A meeting's own note, e.g. a room change. The size of a material, in the
   text colour and not muted, because a student has to act on it. */
.mnote {{ display:block; font-size:.85rem; line-height:1.45; margin-top:.3rem }}
/* Nothing on this page is smaller than 12px. The sizes are 16 / 14.4 / 13.6 / 12,
   and every caption, tag and kind label shares the bottom one. */
.sec {{ display:block; font-size:.75rem; text-transform:uppercase;
  letter-spacing:.06em; color:var(--muted); margin:.6rem 0 .15rem }}
ul.mat, ul.due {{ margin:0; padding:0; list-style:none }}
/* One small muted dot per item, hung in the margin so a wrapped line indents
   under the text, not under the dot. Drawn here rather than with
   `list-style:disc`, whose marker takes the text colour and whose size cannot
   be set in every browser. */
ul.mat li, ul.due li {{ position:relative; padding-left:.9em }}
ul.mat li::before, ul.due li::before {{ content:"•"; position:absolute; left:0;
  color:var(--muted) }}
ul.mat {{ font-size:.85rem }}
ul.mat li {{ margin:0 0 .2rem }}
ul.due {{ font-size:.9rem }}
ul.due li {{ margin:0 0 .55rem }}
ul.due li:last-child {{ margin-bottom:0 }}
.tbd {{ color:var(--muted) }}
ul.mat a, ul.due a {{ color:inherit; text-decoration:underline; text-decoration-color:var(--ctl);
  text-underline-offset:2px }}
ul.mat a:hover, ul.due a:hover {{ text-decoration-color:currentColor }}
.at {{ font-size:.78rem; color:var(--muted); white-space:nowrap }}
.tag {{ font-size:.75rem; border:1px solid var(--ctl); border-radius:3px; padding:0 .25rem; vertical-align:1px;
  white-space:nowrap }}
/* The kind is said in words, so colour is not carrying it. One muted weight
   for all of them. */
.kind {{ font-size:.75rem; text-transform:uppercase; letter-spacing:.06em;
  color:var(--muted); margin-right:.4rem; vertical-align:1px }}
.what {{ display:inline }}
.srcs {{ display:flex; flex-wrap:wrap; gap:.3rem .35rem; margin:.3rem 0 0 }}
ul.due .chip {{ font-size:.8rem; line-height:1.3; text-decoration:none; color:inherit;
  border:1px solid var(--ctl); border-radius:999px; padding:.15rem .6rem }}
ul.due a.chip:hover {{ border-color:currentColor }}
ul.due a.chip.act {{ border-color:var(--accent); color:var(--accent) }}
ul.due .chip.tbd {{ color:var(--muted); border-style:dashed }}
ul.due .chip.tbd .tag {{ border:0; padding:0 }}
/* A note can carry an exception to a rule, so it is not allowed to be the
   least legible text in its row. */
.note {{ display:block; font-size:.85rem; line-height:1.45; color:var(--muted);
  margin:.3rem 0 0; max-width:42em }}
tr.brk td {{ background:var(--brk); color:var(--muted) }}
tr.next {{ background:var(--now); box-shadow:inset 3px 0 var(--nowline) }}
.legend {{ margin-top:1.5rem; font-size:.85rem; color:var(--muted) }}
#today {{
  position:fixed; right:1.1rem; bottom:1.1rem; z-index:9;
  display:none; align-items:center; gap:.35rem;
  padding:.45rem .8rem; border-radius:999px;
  background:var(--bg); color:var(--muted);
  border:1px solid var(--line); font-size:.82rem; cursor:pointer;
  opacity:.55; transition:opacity .15s, color .15s, border-color .15s;
  box-shadow:0 1px 4px rgba(0,0,0,.07);
}}
#today.on {{ display:inline-flex }}
#today:hover, #today:focus-visible {{ opacity:1; color:var(--fg); border-color:var(--nowline) }}
#today .arrow {{ color:var(--nowline) }}
@media print {{ #today {{ display:none !important }} }}
@media (max-width:720px) {{
  thead {{ display:none }}
  table,tbody,tr,td,th {{ display:block; width:auto }}
  tr:not(.modrow) {{ border-bottom:1px solid var(--line); padding:.6rem 0 }}
  td {{ border:0; padding:.15rem .5rem }}
  /* The column headings are gone at this width, so the week names itself:
     "Week 3" above the first class of the week, and nothing on the others. */
  td.wk {{ font-size:.75rem; text-transform:uppercase; letter-spacing:.06em }}
  td.wk .wl {{ position:static; width:auto; height:auto; margin:0; overflow:visible; clip:auto }}
  td.wk.rep {{ display:none }}
  .dt {{ font-weight:600 }}
  .dt .tm {{ font-weight:400 }}
  /* The Due block names itself too. Materials already carry their own caption. */
  td.du::before {{ content:attr(data-label); display:block; font-size:.75rem;
    text-transform:uppercase; letter-spacing:.06em;
    color:var(--muted); margin:.6rem 0 .15rem }}
  td.du:empty {{ display:none }}
  /* Reading on a phone, not squinting: nothing shrinks just because the screen
     did, and the chips grow to a 26px touch target. */
  ul.mat {{ font-size:.9rem }}
  ul.due .chip {{ font-size:.85rem; padding:.2rem .7rem }}
}}
</style></head><body><div class="wrap">
<h1>{title}</h1>
<p class="sub">{sub}</p>
{links}
<main>
<table>
<colgroup><col style="width:4rem"><col style="width:8.5rem"><col style="width:40%"><col></colgroup>
<thead><tr><th scope="col">Week</th><th scope="col">Date</th><th scope="col">Class</th><th scope="col">Due ({due_col})</th></tr></thead>
<tbody>
{rows}
</tbody></table>
<p class="legend">Last updated {built}. Items marked TBD are not yet finalized.</p>
</main>
</div>
<button id="today" type="button" hidden><span class="arrow">&#8595;</span> Today</button>
<script>
// Find the current/next meeting client-side, so the page stays correct without a rebuild.
(function () {{
  var today = new Date(); today.setHours(0, 0, 0, 0);
  var rows = document.querySelectorAll("tr[data-date]");
  var target = null;
  for (var i = 0; i < rows.length; i++) {{
    var p = rows[i].dataset.date.split("-");
    if (new Date(+p[0], +p[1] - 1, +p[2]) >= today) {{ target = rows[i]; break; }}
  }}
  if (!target) return;                       // term is over: no highlight, no button
  target.classList.add("next");

  var btn = document.getElementById("today");
  var label = target.querySelector(".dt a");
  var when = label ? label.textContent.trim() : "today";
  btn.title = "Jump to " + when;
  btn.setAttribute("aria-label", "Jump to " + when);
  btn.hidden = false;

  // Open on the current/next meeting rather than at the top of the term. By
  // the middle of the term the interesting row is several screens down.
  //
  // Three things it must not fight, in order of how annoying each would be:
  // a deep link (#feb-09 means someone asked for that row), the browser's own
  // scroll restoration on reload or Back, and a target already on screen --
  // scrolling a visible row to centre is movement for nothing.
  var restored = false;
  try {{
    var nav = performance.getEntriesByType("navigation")[0];
    restored = nav && nav.type === "back_forward";
  }} catch (e) {{}}
  if (!location.hash && !restored && window.scrollY === 0 && !inView(target)) {{
    // Instant, not smooth: this happens before the reader has looked at
    // anything, so animating it only delays the page they asked for.
    target.scrollIntoView({{ block: "center" }});
  }}

  function inView(el) {{
    var r = el.getBoundingClientRect();
    return r.top >= 0 && r.bottom <= (window.innerHeight || 0);
  }}
  function sync() {{ btn.classList.toggle("on", !inView(target)); }}
  btn.addEventListener("click", function () {{
    target.scrollIntoView({{ behavior: "smooth", block: "center" }});
    history.replaceState(null, "", "#" + target.id);
  }});
  addEventListener("scroll", sync, {{ passive: true }});
  addEventListener("resize", sync);
  sync();
}})();
</script>
</body></html>
"""


def print_list(model: dict) -> None:
    """Which entry of `meetings` falls on which date, since no date is typed."""
    units = model["units"]
    print(f'{"#":>3}  {"Date":<11} {"Week":<5} {"Unit":<18} Topic')
    for n, r in enumerate(model["rows"], 1):
        topic = r["topic"] if r["topic"] else "(TBD)"
        if r["is_break"]:
            topic = f"-- {topic} --"
        unit = r["unit"] if r["unit"] in units else ""
        print(f'{n:>3}  {r["date"]:%a %b} {r["date"].day:>2}  {r["week"]:<5} '
              f'{unit:<18} {topic}')
    x = model["exam"]
    if x:
        print(f'{"":>3}  {x["date"]:%a %b} {x["date"].day:>2}  {"":<5} '
              f'{"final exam slot":<18} {x["topic"] or "(TBD)"}')


if __name__ == "__main__":
    try:
        text = (HERE / "schedule.yml").read_text(encoding="utf-8")
        data = yaml.load(text, Loader=Loader)
    except UnicodeDecodeError:
        print("schedule.yml could not be read: it is not saved as UTF-8 text.",
              file=sys.stderr)
        sys.exit(1)
    except yaml.YAMLError as err:
        print(f"schedule.yml could not be read:\n\n{err}", file=sys.stderr)
        sys.exit(1)
    model = assemble(data)
    if errors or model is None:
        print("Schedule did not build:\n", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(1)
    if "--list" in sys.argv[1:]:
        print_list(model)
        sys.exit(0)
    out_dir = HERE / "_site"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "index.html").write_text(render(model))
    print(f"Built {out_dir / 'index.html'}")

    # Not failures -- a running count of what is still open, so filling in the
    # schedule over the term is visible work rather than a guess.
    teaching = [r for r in model["rows"] if not r["is_break"]]
    named = sum(1 for r in teaching if r["topic"])
    print(f"  topics: {named} set, {len(teaching) - named} TBD")
    linked = tbd = plain = 0
    for r in model["rows"] + ([model["exam"]] if model["exam"] else []):
        for mat in r["materials"]:
            if mat.get("url"):
                linked += 1
            elif mat.get("tbd"):
                tbd += 1
            else:
                plain += 1
    print(f"  materials: {linked} linked, {tbd} TBD, {plain} unlinked")
    open_dates = [a["title"] for u in model["units"].values()
                  for a in u["assignments"] if a.get("tbd")]
    if open_dates:
        print(f"  assignments with dates TBD: {len(open_dates)}")
    if model["readings_without_form"]:
        print(f'  reflections.form_url is not set: {model["readings_without_form"]} '
              f'readings show "Submit reflection" as TBD')
    if model["readings_on_speaker_days"]:
        print(f'  readings on a speaker day: {model["readings_on_speaker_days"]} '
              f'(no reflection of their own; the speaker questions are the '
              f'one thing to send)')

    # Every speaker day gets a reading: the syllabus has students read a short
    # background piece before each visit. Not a build failure, since a visit
    # months out has none yet, but it is shown every build rather than
    # remembered, because the day it matters is the day nobody is looking.
    have = {r["date"] for r in data.get("readings") or []}
    missing = [r for r in teaching if r["speaker"] and r["date"] not in have]
    if missing:
        print(f"  speaker days with no reading yet: {len(missing)}")
        for r in missing:
            print(f'    {r["date"]:%a %b %-d}: {r["speaker_name"] or "speaker to be named"}')

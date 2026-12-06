"""Hour estimation, week distribution (with revision reserve) and recalibration.

Everything here is deterministic and unit-tested; no LLM is involved, so the
same inputs always give the same roadmap.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

from .parser import Syllabus
from .resources import links_for

BASE_H = 2.0            # study hours for a topic of weight 1.0
LECTURE_TO_STUDY = 1.5  # study hours per printed lecture hour
DIFFICULT_MULT = 1.5    # extra time for topics the student marks Difficult
EPS = 0.01
HEAVY = ("proof", "design", "analysis", "algorithm", "optimiz", "derivation", "architecture",
         "implementation", "complexity", "probability", "numerical", "synthesis", "protocol",
         "concurrency", "recovery", "normaliz", "serializab")
LIGHT = ("introduction", "overview", "basics", "history", "fundamentals", "applications",
         "case study", "survey")


class PlanError(ValueError):
    """A plan cannot be built safely. The message is safe to show the user."""


def topic_key(unit_number: str, topic: str) -> str:
    return f"{unit_number}::{topic}"


@dataclass
class PlannedTopic:
    key: str
    unit_number: str
    unit_title: str
    topic: str
    hours: float
    difficult: bool = False
    completed: bool = False


@dataclass
class Item:
    key: str                 # "" for revision / mock items
    unit_number: str
    unit_title: str
    topic: str
    hours: float
    difficult: bool = False
    continued: bool = False  # topic began in an earlier week
    continues: bool = False  # topic carries over to next week
    links: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class Week:
    number: int
    start: date
    end: date
    kind: str                # "study" | "revision"
    hours: float
    capacity: float
    items: list[Item]
    milestone: str
    reading_goals: list[str]


@dataclass
class Plan:
    course: str
    weeks: list[Week]
    needed_hours: float
    available_study_hours: float
    study_weeks: int
    revision_weeks: int
    required_daily_hours: float
    unscheduled: list[Item]
    completed: list[PlannedTopic]
    warnings: list[str]


def topic_weight(name: str) -> float:
    n = name.lower()
    w = 1.0
    if any(k in n for k in HEAVY):
        w += 0.5
    if any(k in n for k in LIGHT):
        w -= 0.3
    if len(n.split()) > 6:
        w += 0.2
    return max(w, 0.5)


def estimate_topics(syl: Syllabus, status: dict[str, str] | None = None) -> list[PlannedTopic]:
    """Hours per topic from depth keywords, printed lecture hours and credits."""
    status = status or {}
    credit_factor = 1.0 if not syl.credits else min(1.5, max(0.75, syl.credits / 3))
    out: list[PlannedTopic] = []
    for u in syl.units:
        weights = [topic_weight(t) for t in u.topics]
        topic_based = BASE_H * sum(weights)
        total = topic_based if not u.stated_hours else 0.5 * (topic_based + u.stated_hours * LECTURE_TO_STUDY)
        total *= credit_factor
        for t, w in zip(u.topics, weights):
            key = topic_key(u.number, t)
            state = status.get(key)
            hours = total * w / sum(weights)
            if state == "difficult":
                hours *= DIFFICULT_MULT
            hours = max(round(hours * 4) / 4, 0.25)
            completed = state == "completed"
            out.append(PlannedTopic(key, u.number, u.title, t, 0.0 if completed else hours,
                                    difficult=state == "difficult", completed=completed))
    return out


def _revision_week_count(n_weeks: int) -> int:
    return 1 if n_weeks <= 2 else max(1, round(0.2 * n_weeks))


def _study_milestone(items: list[Item], finished: list[tuple[str, str]]) -> str:
    if not items:
        return "Buffer week: catch up on anything that slipped and do past-paper questions."
    parts = [f"Complete Unit {n} - {t}" for n, t in finished]
    if not finished:
        parts.append(f"Cover '{items[0].topic}' through '{items[-1].topic}'")
    done = [i for i in items if not i.continues]
    focus = (done[-1] if done else items[-1]).topic
    parts.append(f"Checkpoint: explain '{focus}' from memory and solve 5+ problems on this week's topics")
    return "; ".join(parts)


def build_plan(syl: Syllabus, exam_date: date, daily_hours: float, start_date: date,
               study_days_per_week: int = 6, status: dict[str, str] | None = None) -> Plan:
    warnings = list(syl.warnings)
    if not (0 < daily_hours <= 14):
        raise PlanError("Daily study hours must be between 0 and 14. More than that is not sustainable for weeks.")
    if daily_hours > 10:
        warnings.append("More than 10 study hours a day is rarely sustainable; expect the plan to slip.")
    if not 1 <= study_days_per_week <= 7:
        raise PlanError("Study days per week must be between 1 and 7.")
    days_left = (exam_date - start_date).days
    if days_left < 1:
        raise PlanError("The exam date must be after the start date.")
    n_weeks = math.ceil(days_left / 7)
    if n_weeks < 2:
        raise PlanError(
            f"Only {days_left} day(s) until the exam. A week-by-week roadmap needs at least 2 weeks "
            "(one to study, one to revise). Use a last-minute revision list instead."
        )
    rev_n = _revision_week_count(n_weeks)
    study_n = n_weeks - rev_n

    spans = []
    for i in range(n_weeks):
        s = start_date + timedelta(days=7 * i)
        e = min(s + timedelta(days=6), exam_date - timedelta(days=1))
        spans.append((s, e))
    avail = [daily_hours * min((e - s).days + 1, study_days_per_week) for s, e in spans]

    topics = estimate_topics(syl, status)
    queue = [t for t in topics if t.hours > 0]
    completed = [t for t in topics if t.completed]
    needed = sum(t.hours for t in queue)
    study_avail = sum(avail[:study_n])
    required_daily = needed * daily_hours / study_avail if study_avail else float("inf")

    if needed > study_avail + EPS:
        warnings.append(
            f"Not enough time: the syllabus needs about {needed:.0f} study hours but only "
            f"{study_avail:.0f} fit before revision. Raise daily hours to about {required_daily:.1f} "
            "or accept that the topics listed under 'Not covered' will be skipped."
        )
    elif needed < 0.6 * study_avail:
        warnings.append(
            "You have much more time than the syllabus needs. Load is spread evenly; "
            "use the slack for practice problems and past papers."
        )

    # 5% headroom absorbs time left unused when topics are kept from splitting into slivers
    scale = min(1.0, 1.05 * needed / study_avail) if study_avail else 0.0
    caps = [a * scale for a in avail[:study_n]]

    last_key: dict[str, str] = {}
    for t in queue:
        last_key[t.unit_number] = t.key

    weeks: list[Week] = []
    qi, started = 0, False
    remaining = queue[0].hours if queue else 0.0
    for wi in range(study_n):
        s, e = spans[wi]
        cap, used = caps[wi], 0.0
        items: list[Item] = []
        finished: list[tuple[str, str]] = []
        full = False
        while qi < len(queue) and cap - used > EPS and not full:
            t = queue[qi]
            take = min(remaining, cap - used)
            if remaining - take > EPS:  # topic would be split across weeks: avoid slivers < 0.5 h
                leftover = remaining - take
                if leftover < 0.5 and take - (0.5 - leftover) >= 0.5:
                    take -= 0.5 - leftover
                    full = True  # leave the freed time unused rather than add a sliver
                elif take < 0.5 and not started:
                    break  # start this topic next week instead
            remaining -= take
            used += take
            done = remaining <= EPS
            items.append(Item(t.key, t.unit_number, t.unit_title, t.topic, take, t.difficult,
                              continued=started, continues=not done,
                              links=[] if started else links_for(t.topic, syl.course)))
            if done:
                if t.key == last_key[t.unit_number]:
                    finished.append((t.unit_number, t.unit_title))
                qi += 1
                started = False
                remaining = queue[qi].hours if qi < len(queue) else 0.0
            else:
                started = True
        goals = [f"{i.topic}: ~{i.hours:.1f} h" + (" (marked difficult: extra practice)" if i.difficult else "")
                 for i in items]
        weeks.append(Week(wi + 1, s, e, "study", used, avail[wi], items, _study_milestone(items, finished), goals))

    unscheduled: list[Item] = []
    if qi < len(queue):
        for j in range(qi, len(queue)):
            t = queue[j]
            unscheduled.append(Item(t.key, t.unit_number, t.unit_title, t.topic,
                                    remaining if j == qi else t.hours, t.difficult))

    if unscheduled and not any(w.startswith("Not enough time") for w in warnings):
        warnings.append(f"Tight fit: {len(unscheduled)} topic(s) did not fit before revision. "
                        "Add a little daily time or trim low-priority topics.")

    # Revision weeks: every unit (completed topics included), difficult topics first.
    hard_by_unit: dict[str, list[str]] = {}
    for t in topics:
        if t.difficult:
            hard_by_unit.setdefault(t.unit_number, []).append(t.topic)
    base, extra = divmod(len(syl.units), rev_n)
    cursor = 0
    for r in range(rev_n):
        wi = study_n + r
        s, e = spans[wi]
        size = base + (1 if r < extra else 0)
        chunk = syl.units[cursor:cursor + size]
        cursor += size
        last = r == rev_n - 1
        mock_h = min(3.0, 0.4 * avail[wi]) if last else 0.0
        pool = avail[wi] - mock_h
        items = []
        total_topics = sum(len(u.topics) for u in chunk) or 1
        for u in chunk:
            note = f" (prioritise: {', '.join(hard_by_unit[u.number])})" if u.number in hard_by_unit else ""
            items.append(Item("", u.number, u.title, f"Revise Unit {u.number} - {u.title}{note}",
                              pool * len(u.topics) / total_topics, difficult=u.number in hard_by_unit))
        if not chunk:
            items.append(Item("", "", "", "Past-paper practice on your weakest units", pool))
        if last:
            items.append(Item("", "", "", "Timed full-length mock exam + error-log review", mock_h))
        if chunk:
            milestone = f"Revise Unit {chunk[0].number}" + (f" to Unit {chunk[-1].number}" if len(chunk) > 1 else "")
        else:
            milestone = "Mixed revision of weakest topics"
        if last:
            milestone += "; take one timed mock under exam conditions, log every mistake, re-study the 3 weakest topics"
        weeks.append(Week(wi + 1, s, e, "revision", sum(i.hours for i in items), avail[wi], items, milestone,
                          [f"{i.topic}: ~{i.hours:.1f} h" for i in items]))

    return Plan(syl.course, weeks, needed, study_avail, study_n, rev_n, required_daily,
                unscheduled, completed, warnings)

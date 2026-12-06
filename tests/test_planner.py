import datetime as dt
import pathlib
import sys
import textwrap

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from planner import (ParseError, PlanError, build_plan, estimate_topics,  # noqa: E402
                     extract_pdf_text, parse_syllabus_text, plan_to_markdown)
from planner.resources import links_for  # noqa: E402
from planner.scheduler import DIFFICULT_MULT  # noqa: E402

SAMPLE = (ROOT / "sample_syllabus.txt").read_text(encoding="utf-8")
START = dt.date(2026, 12, 7)
EXAM = dt.date(2027, 2, 1)  # exactly 8 weeks after START


@pytest.fixture
def syl():
    return parse_syllabus_text(SAMPLE)


def study_items(plan):
    return [i for w in plan.weeks if w.kind == "study" for i in w.items]


# ---------- parsing ----------
def test_parse_units(syl):
    assert [u.number for u in syl.units] == ["I", "II", "III", "IV", "V"]
    assert [u.stated_hours for u in syl.units] == [8, 10, 8, 10, 8]
    assert syl.credits == 4
    assert "Database" in syl.course
    # inline "Label: item" is kept together so the topic stays meaningful on its own
    assert "SQL: DDL" in syl.units[1].topics and "joins" in syl.units[1].topics


def test_parse_stops_at_text_books(syl):
    assert not any("Silberschatz" in t or "Elmasri" in t for u in syl.units for t in u.topics)


def test_parse_empty_text_fails_safely():
    for bad in ("", "   \n  \n", None):
        with pytest.raises(ParseError):
            parse_syllabus_text(bad)


def test_parse_prose_without_units_fails_safely():
    with pytest.raises(ParseError, match="No units found"):
        parse_syllabus_text("This course introduces students to many interesting ideas in computing. " * 5)


def make_pdf(lines, path):
    def esc(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    lines = [l.replace("–", "-").replace("—", "-") for l in lines]
    stream = "BT /F1 9 Tf 40 760 Td 11 TL\n" + "\n".join(f"({esc(l)}) Tj T*" for l in lines) + "\nET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 5 0 R "
        "/Resources << /Font << /F1 4 0 R >> >> >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(stream.encode('latin-1'))} >>\nstream\n{stream}\nendstream",
    ]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode() + b"0000000000 65535 f \n"
    for o in offs:
        out += f"{o:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    path.write_bytes(out)


def test_pdf_with_hard_wrapped_lines_parses_like_text(tmp_path, syl):
    wrapped = []
    for line in SAMPLE.splitlines():
        wrapped.extend(textwrap.wrap(line, 70) or [""])
    pdf = tmp_path / "syllabus.pdf"
    make_pdf(wrapped, pdf)
    parsed = parse_syllabus_text(extract_pdf_text(str(pdf)))
    assert [u.number for u in parsed.units] == [u.number for u in syl.units]
    assert [u.topics for u in parsed.units] == [u.topics for u in syl.units]
    assert [u.stated_hours for u in parsed.units] == [u.stated_hours for u in syl.units]


def test_non_pdf_bytes_fail_safely(tmp_path):
    bad = tmp_path / "fake.pdf"
    bad.write_bytes(b"this is not a pdf")
    with pytest.raises(ParseError):
        extract_pdf_text(str(bad))


# ---------- planning ----------
def test_plan_structure_and_revision_reserve(syl):
    plan = build_plan(syl, EXAM, 3, START)
    assert len(plan.weeks) == 8
    assert plan.study_weeks + plan.revision_weeks == 8
    assert plan.revision_weeks == 2
    assert [w.kind for w in plan.weeks][-2:] == ["revision", "revision"]
    assert "mock" in plan.weeks[-1].milestone.lower()
    assert plan.weeks[0].start == START and plan.weeks[-1].end == EXAM - dt.timedelta(days=1)


def test_every_topic_scheduled_and_hours_conserved(syl):
    plan = build_plan(syl, EXAM, 4, START)  # sample needs ~3.1 h/day, so 3 would be infeasible
    assert not plan.unscheduled
    scheduled = sum(i.hours for i in study_items(plan))
    assert scheduled == pytest.approx(plan.needed_hours, abs=0.02)
    topics = {t for i in study_items(plan) for t in [i.topic]}
    assert topics == {t for u in syl.units for t in u.topics}
    for w in plan.weeks:
        assert w.hours <= w.capacity + 0.02


def test_units_stay_in_syllabus_order(syl):
    plan = build_plan(syl, EXAM, 3, START)
    order = {u.number: n for n, u in enumerate(syl.units)}
    seq = [order[i.unit_number] for i in study_items(plan)]
    assert seq == sorted(seq)


def test_every_study_item_has_resources(syl):
    plan = build_plan(syl, EXAM, 3, START)
    for i in study_items(plan):
        if not i.continued:
            assert len(i.links) >= 3
            assert all(u.startswith("https://") and " " not in u for _, u in i.links)


def test_infeasible_plan_fails_safely(syl):
    plan = build_plan(syl, START + dt.timedelta(days=21), 1, START, study_days_per_week=5)
    assert plan.unscheduled, "overflow topics must be reported, not silently crammed"
    assert any("Not enough time" in w for w in plan.warnings)
    assert plan.required_daily_hours > 1
    for w in plan.weeks:
        assert w.hours <= w.capacity + 0.02, "never schedule more than the stated bandwidth"


@pytest.mark.parametrize("exam", [START - dt.timedelta(days=1), START, START + dt.timedelta(days=5)])
def test_bad_or_too_close_exam_date(syl, exam):
    with pytest.raises(PlanError):
        build_plan(syl, exam, 3, START)


@pytest.mark.parametrize("h", [0, -1, 20])
def test_bad_hours(syl, h):
    with pytest.raises(PlanError):
        build_plan(syl, EXAM, h, START)


# ---------- recalibration ----------
def test_completed_topics_drop_out(syl):
    base = build_plan(syl, EXAM, 3, START)
    key = study_items(base)[0].key
    plan = build_plan(syl, EXAM, 3, START, status={key: "completed"})
    assert key not in {i.key for i in study_items(plan)}
    assert plan.needed_hours < base.needed_hours
    assert [t.key for t in plan.completed] == [key]


def test_difficult_topics_get_more_time(syl):
    base = {t.key: t.hours for t in estimate_topics(syl)}
    key = next(iter(base))
    hard = {t.key: t.hours for t in estimate_topics(syl, {key: "difficult"})}
    assert hard[key] == pytest.approx(base[key] * DIFFICULT_MULT, abs=0.25)
    plan = build_plan(syl, EXAM, 3, START, status={key: "difficult"})
    assert any(i.difficult for i in study_items(plan))
    assert "prioritise" in " ".join(i.topic for w in plan.weeks if w.kind == "revision" for i in w.items)


def test_recalibration_from_later_start_reflows(syl):
    early = build_plan(syl, EXAM, 3, START)
    done = {i.key: "completed" for w in early.weeks[:3] for i in w.items if i.key}
    later = build_plan(syl, EXAM, 3, START + dt.timedelta(days=21), status=done)
    assert len(later.weeks) == 5
    assert later.needed_hours < early.needed_hours
    assert not later.unscheduled


# ---------- misc ----------
def test_links_are_url_encoded():
    for _, url in links_for("B+ trees & hashing (indexing)", "CS301 - Database Management Systems"):
        assert " " not in url and "&hashing" not in url


def test_markdown_render(syl):
    md = plan_to_markdown(build_plan(syl, EXAM, 3, START))
    assert "## Week 1" in md and "Milestone" in md and "NPTEL" in md

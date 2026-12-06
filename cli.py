"""Command-line runner: python cli.py sample_syllabus.txt --exam 2027-02-01 --hours 3"""
import argparse
import datetime as dt
import sys

from planner import ParseError, PlanError, build_plan, extract_pdf_text, parse_syllabus_text, plan_to_markdown


def main() -> int:
    ap = argparse.ArgumentParser(description="Syllabus -> week-by-week study roadmap")
    ap.add_argument("syllabus", help="path to a .pdf or .txt syllabus")
    ap.add_argument("--exam", required=True, type=dt.date.fromisoformat, help="exam date, YYYY-MM-DD")
    ap.add_argument("--hours", required=True, type=float, help="study hours per day")
    ap.add_argument("--days", type=int, default=6, help="study days per week (default 6)")
    ap.add_argument("--start", type=dt.date.fromisoformat, default=dt.date.today(), help="start date (default today)")
    ap.add_argument("--out", help="write markdown to this file instead of stdout")
    a = ap.parse_args()
    try:
        if a.syllabus.lower().endswith(".pdf"):
            text = extract_pdf_text(a.syllabus)
        else:
            with open(a.syllabus, encoding="utf-8", errors="replace") as f:
                text = f.read()
        plan = build_plan(parse_syllabus_text(text), a.exam, a.hours, a.start, a.days)
    except (ParseError, PlanError) as exc:
        print(f"Cannot build a plan: {exc}", file=sys.stderr)
        return 2
    md = plan_to_markdown(plan)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(md)
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())

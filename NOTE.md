# Submission note

## How it works
A deterministic pipeline, no LLM calls. `parser.py` turns PDF/text into units and topics (headings,
lecture hours, credits). `scheduler.py` estimates hours per topic (depth keywords + printed lecture hours
+ credit factor), converts the exam date into weeks, reserves ~20% of them (min 1) for revision, and
fills the remaining study weeks in syllabus order without exceeding hours/day × study days. Each week
gets a milestone, reading goals and NPTEL / MIT OCW / YouTube links. Marking topics Completed or Difficult
and pressing "Recalibrate from today" rebuilds the plan from today: completed topics drop out, difficult
ones get 1.5× time and revision priority.

## How I tested it
`pytest -q` runs 22 tests covering: unit/topic/hour/credit parsing; stopping at "Text Books"; a PDF I
generate in the test with hard-wrapped lines (must parse identically to the plain text); hours
conserved (scheduled = needed), no week above capacity, syllabus order preserved, revision weeks reserved,
every topic has links; completed/difficult recalibration; and the failure cases below.
Also ran the CLI end to end on `sample_syllabus.txt` (8 weeks, 4 h/day -> 6 study + 2 revision weeks).

## Where it fails safely
1. **Not enough time.** 3 weeks to exam at 1 h/day: the plan never schedules above the stated hours.
   It lists the topics that did not fit under "Not covered" and warns how many hours/day would be needed
   (instead of silently cramming). Test: `test_infeasible_plan_fails_safely`.
2. **Unreadable input.** A scanned PDF with no text layer, a corrupt PDF, or prose with no
   Unit/Module/Chapter headings raises a clear error asking for OCR / pasted text; it does not invent units.
   Also refused: exam <2 weeks away, exam date in the past, daily hours ≤0 or >14.

## Known weaknesses
- Parser only knows `Unit / Module / Chapter` headings; other layouts are rejected.
- Hour constants are heuristics, not calibrated against real student data.
- Resource links are searches, not vetted videos.
- A topic like "ER model: entities, attributes" is split at the comma; inline labels stay attached to the first item only.

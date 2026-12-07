<<<<<<< HEAD
# syllabus-study-agent
=======
# Syllabus → Weekly Study Roadmap Agent

 >>>>>>>>> Get live access link -- https://syllabus-study-agent-bteapdcbz2joxntf6rvzah.streamlit.app/ <<<<<<<<<<<<<

Upload a university syllabus (PDF or text), give an exam date and daily study hours, and get a
week-by-week roadmap with milestones, reading goals, free NPTEL / MIT OCW / YouTube links, and
reserved revision weeks. Mark topics **Completed** or **Difficult** and recalibrate the remaining weeks.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

streamlit run app.py                      # web UI
python cli.py sample_syllabus.txt --exam 2027-02-01 --hours 4   # same engine, no UI
pytest -q                                 # 22 tests
```

Deploy (free): push to a public GitHub repo, then on https://share.streamlit.io choose the repo and `app.py`.

## How it works

```
PDF/text ─► parser.py ─► Syllabus(units, topics, lecture hours, credits)
                              │
                              ▼
                       scheduler.py
          estimate hours ► reserve revision weeks ► fill study weeks ► milestones
                              │                                  ▲
                    resources.py (links per topic)     Completed / Difficult marks
                              ▼                                  │
                   Streamlit UI (app.py) ──── "Recalibrate from today" ┘
```

| Step | What it does |
|---|---|
| Parse | Finds `Unit/Module/Chapter` headings, lecture hours like `(8 Hours)`, credits, and splits topic lists (comma / semicolon / bullet; re-joins PDF hard-wrapped lines). Stops at "Text Books / References / Course Outcomes". |
| Estimate | Each topic gets a weight (1.0 base, +0.5 for heavy words like *algorithm, proof, recovery*, −0.3 for *introduction, overview*). Unit hours = average of topic-based estimate (2 h × weight) and printed lecture hours × 1.5. Whole course is scaled by credits/3 (clamped 0.75–1.5). |
| Distribute | Exam date → N weeks. Last `round(0.2·N)` weeks (min 1) are revision. Study weeks are filled in syllabus order up to your hours/day × study days. If you have more time than needed, load is spread evenly instead of front-loaded. |
| Resources | Per topic: NPTEL (YouTube + nptel.ac.in search), MIT OCW search, open YouTube lectures. |
| Recalibrate | Completed topics are removed from remaining study weeks; Difficult topics get 1.5× time and are prioritised in revision; the plan is rebuilt from today. |

## Design decisions (and honest limits)

- **No LLM in the loop.** Parsing, estimation and scheduling are deterministic rules so results are
  reproducible and testable. The cost: unusual syllabus layouts that lack `Unit/Module/Chapter`
  headings are rejected, not interpreted.
- **Resource links are searches, not hand-picked videos.** They never 404, but quality depends on the
  search result. Curated per-course links would be better.
- **Hour estimates are heuristics**, not learned from data. Constants are at the top of `scheduler.py`.
- **Credit weightage** is applied at course level (one syllabus in, so there is nothing to compare against).
- Scanned PDFs need OCR first; the agent says so instead of guessing.

## Layout

```
app.py              Streamlit UI
cli.py              command-line runner
planner/parser.py   syllabus -> units/topics
planner/scheduler.py  estimation, scheduling, recalibration
planner/resources.py  free resource links
planner/render.py   markdown export
tests/              pytest suite (22 tests, incl. a generated hard-wrapped PDF)
sample_syllabus.txt demo input
```
>>>>>>> 3bdaa1f (Syllabus study roadmap agent)

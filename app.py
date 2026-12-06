"""Streamlit UI: upload syllabus -> roadmap -> mark Completed / Difficult -> recalibrate."""
import datetime as dt
import io




import streamlit as st










from planner import (ParseError, PlanError, build_plan, extract_pdf_text,
                     parse_syllabus_text, plan_to_markdown)

st.set_page_config(page_title="Syllabus to Study Roadmap", page_icon="📚", layout="wide")
ss = st.session_state
ss.setdefault("status", {})
ss.setdefault("syl", None)
ss.setdefault("plan", None)
ss.setdefault("params", None)





def read_input(upload, pasted: str) -> str:
    if upload is not None:
        data = upload.getvalue()
        if upload.name.lower().endswith(".pdf"):
            return extract_pdf_text(io.BytesIO(data))
        return data.decode("utf-8", errors="replace")
    return pasted or ""


def rebuild(start: dt.date) -> None:
    p = ss.params
    ss.plan = build_plan(ss.syl, p["exam"], p["hours"], start, p["days"], ss.status)



st.title("📚 Syllabus → Weekly Study Roadmap")
st.caption("Upload a syllabus, set your exam date and daily hours. Mark topics Completed or Difficult "
           "as you go, then recalibrate the remaining weeks.")

with st.sidebar:
    upload = st.file_uploader("Syllabus (PDF or .txt)", type=["pdf", "txt"])
    pasted = st.text_area("...or paste syllabus text", height=160)
    exam = st.date_input("Exam date", value=dt.date.today() + dt.timedelta(weeks=8))
    hours = st.slider("Study hours per day", 0.5, 12.0, 3.0, 0.5)
    days = st.slider("Study days per week", 1, 7, 6)
    generate = st.button("Generate roadmap", type="primary", use_container_width=True)
    recalibrate = st.button("Recalibrate from today", use_container_width=True,
                            disabled=ss.plan is None,
                            help="Applies your Completed / Difficult marks and re-plans from today.")

if generate:
    try:
        syl = parse_syllabus_text(read_input(upload, pasted))
        for k in [k for k in ss.keys() if str(k).startswith(("done::", "hard::"))]:
            del ss[k]
        ss.syl, ss.status = syl, {}
        ss.params = {"exam": exam, "hours": hours, "days": days}
        rebuild(dt.date.today())
    except (ParseError, PlanError) as exc:
        ss.plan = None
        st.error(str(exc))























if recalibrate and ss.plan is not None:
    for wk in ss.plan.weeks:
        for it in wk.items:
            if it.key and not it.continued:
                if ss.get(f"done::{it.key}"):
                    ss.status[it.key] = "completed"
                elif ss.get(f"hard::{it.key}"):
                    ss.status[it.key] = "difficult"
                else:
                    ss.status.pop(it.key, None)
    try:
        rebuild(dt.date.today())
        st.success("Re-planned from today with your Completed / Difficult marks.")
    except PlanError as exc:
        st.error(str(exc))

plan = ss.plan
if plan is None:
    st.info("Upload or paste a syllabus in the sidebar, then click **Generate roadmap**. "
            "A sample is in the repo: sample_syllabus.txt")
else:
    for w in plan.warnings:
        st.warning(w)
      
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Study weeks", plan.study_weeks)
    c2.metric("Revision weeks", plan.revision_weeks)
    c3.metric("Study hours needed", f"{plan.needed_hours:.0f}")
    c4.metric("Hours available", f"{plan.available_study_hours:.0f}")
    st.download_button("Download roadmap (.md)", plan_to_markdown(plan), "roadmap.md")


  
    for wk in plan.weeks:
        label = (f"Week {wk.number} | {wk.start:%d %b} - {wk.end:%d %b} | {wk.kind.title()} | "
                 f"{wk.hours:.1f} h")
        with st.expander(label, expanded=(wk.number == 1)):
            st.markdown(f"**Milestone:** {wk.milestone}")
            for it in wk.items:
              
                left, done_col, hard_col = st.columns([6, 1, 1])
                tag = " *(continued)*" if it.continued else (" *(continues next week)*" if it.continues else "")
                left.markdown(f"**{it.topic}**{tag}: ~{it.hours:.1f} h"
                              + (" 🔥 difficult" if it.difficult and it.key else ""))
                if it.links:
                    left.markdown(" · ".join(f"[{n}]({u})" for n, u in it.links))
                if it.key and not it.continued:
                    done_col.checkbox("Done", key=f"done::{it.key}",
                                      value=ss.status.get(it.key) == "completed")
                    hard_col.checkbox("Hard", key=f"hard::{it.key}",
                                      value=ss.status.get(it.key) == "difficult")

    if plan.unscheduled:
      
        with st.expander(f"⚠️ Not covered: {len(plan.unscheduled)} topics did not fit", expanded=True):
            for it in plan.unscheduled:
                st.markdown(f"- Unit {it.unit_number}: {it.topic} (~{it.hours:.1f} h)")
    if plan.completed:
        with st.expander(f"✅ Completed ({len(plan.completed)})"):
            for t in plan.completed:
                st.markdown(f"- Unit {t.unit_number}: {t.topic}")
        if st.button("Reset all progress marks"):
            ss.status = {}
            for k in [k for k in ss.keys() if str(k).startswith(("done::", "hard::"))]:
                del ss[k]
            rebuild(dt.date.today())
            st.rerun()

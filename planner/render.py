from __future__ import annotations

from .scheduler import Plan


def plan_to_markdown(plan: Plan) -> str:
    out = [f"# Study roadmap: {plan.course}", ""]
    out.append(f"- Study weeks: {plan.study_weeks} | Revision weeks: {plan.revision_weeks}")
    out.append(f"- Estimated study need: {plan.needed_hours:.1f} h | Available before revision: "
               f"{plan.available_study_hours:.1f} h")
    for w in plan.warnings:
        out.append(f"- WARNING: {w}")
    out.append("")
    for wk in plan.weeks:
        out.append(f"## Week {wk.number} ({wk.start:%d %b} - {wk.end:%d %b}) | {wk.kind.title()} | "
                   f"{wk.hours:.1f} h")
        out.append(f"**Milestone:** {wk.milestone}")
        out.append("")
        for it in wk.items:
            tag = " (continued)" if it.continued else (" (continues next week)" if it.continues else "")
            out.append(f"- {it.topic}{tag}: ~{it.hours:.1f} h" + (" [difficult]" if it.difficult and it.key else ""))
            if it.links:
                out.append("  - " + " | ".join(f"[{n}]({u})" for n, u in it.links))
        out.append("")
    if plan.unscheduled:
        out.append("## Not covered (not enough time)")
        out.extend(f"- Unit {i.unit_number}: {i.topic} (~{i.hours:.1f} h)" for i in plan.unscheduled)
        out.append("")
    if plan.completed:
        out.append("## Already completed")
        out.extend(f"- Unit {t.unit_number}: {t.topic}" for t in plan.completed)
        out.append("")
        
    return "\n".join(out)

"""Syllabus parsing: PDF / text -> Syllabus(units, topics).

Deterministic, rule-based. It handles the common Indian-university layout
("UNIT I - Title (8 Hours)" followed by a comma/semicolon separated topic
paragraph, or a bulleted list), and refuses (ParseError) rather than guessing
when it cannot find units.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


class ParseError(ValueError):
    """The syllabus could not be parsed. The message is safe to show the user."""


@dataclass
class Unit:
    number: str
    title: str
    topics: list[str]
    stated_hours: float | None = None  # lecture hours printed in the syllabus


@dataclass
class Syllabus:
    course: str
    credits: float | None
    units: list[Unit]
    warnings: list[str] = field(default_factory=list)


UNIT_RE = re.compile(
    r"^\s*(?:unit|module|chapter)\s*[-:.]?\s*(\d+|[ivx]+)\b\s*[:.\-–—)]*\s*(.*)$",
    re.I,
)
STOP_RE = re.compile(
    r"^\s*(text\s*books?|reference\s*books?|references?|course\s*outcomes?|"
    r"suggested\s*reading|recommended\s*books?|e-?resources)\b",
    re.I,
)
HOURS_RE = re.compile(r"[\(\[]?\s*(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|lectures?|periods?)\s*[\)\]]?", re.I)
HOURS_LINE_RE = re.compile(
    r"^\s*[\(\[]?\s*\d+(?:\.\d+)?\s*(?:hours?|hrs?|lectures?|periods?)\s*[\)\]]?\s*$", re.I
)
CREDIT_RE = re.compile(r"credits?\s*[:=\-]?\s*(\d+(?:\.\d+)?)", re.I)
BULLET_RE = re.compile(r"^\s*(?:[-–—*•·]|\d+[.)])\s+")


def extract_pdf_text(file) -> str:
    """Extract text from a PDF path or file-like object using pdfplumber."""
    try:
        import pdfplumber

        with pdfplumber.open(file) as pdf:
            return "\n".join((page.extract_text() or "") for page in pdf.pages)
    except ParseError:
        raise
    except Exception as exc:  # corrupt / encrypted / not a PDF
        raise ParseError(f"Could not read the PDF ({exc.__class__.__name__}). "
                         "Try pasting the syllabus text instead.") from exc


def _clean_split(text: str) -> list[str]:
    """Split on , ; bullets and newlines, but not inside parentheses."""
    parts, depth, cur = [], 0, []
    for ch in text:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if depth == 0 and ch in ",;•·\n":
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    out, seen = [], set()
    for p in parts:
        p = re.sub(r"^\s*(?:[-–—*•·]+|\d+[.)])\s*", "", p)
        p = re.sub(r"\s+", " ", p).strip(" .:-–—\t")
        if len(p) >= 2 and p.lower() not in seen:
            seen.add(p.lower())
            out.append(p)
    return out


def _extract_topics(lines: list[str]) -> list[str]:
    lines = [l.strip() for l in lines if l.strip()]
    if not lines:
        return []
    if any(c in l for l in lines for c in ",;"):
        # Paragraph style: PDF extraction hard-wraps lines, so re-join wrapped
        # lines unless the previous line ended a sentence or this one is a bullet.
        chunks: list[str] = []
        for l in lines:
            if chunks and not BULLET_RE.match(l) and not chunks[-1].rstrip().endswith((".", ";")):
                chunks[-1] += " " + l
            else:
                chunks.append(l)
        return _clean_split("\n".join(chunks))
    # One topic per line style.
    return _clean_split("\n".join(lines))


def parse_syllabus_text(text: str) -> Syllabus:
    text = (text or "").replace("\r", "\n").replace("\xa0", " ")
    if len(re.sub(r"\s+", "", text)) < 40:
        raise ParseError(
            "Almost no text could be read. If this is a scanned/image PDF, run OCR first "
            "or paste the syllabus text."
        )
    lines = text.split("\n")

    all_headers = [(i, UNIT_RE.match(l)) for i, l in enumerate(lines)]
    all_headers = [(i, m) for i, m in all_headers if m]
    if not all_headers:
        raise ParseError(
            "No units found. Expected headings like 'Unit 1', 'Unit I' or 'Module 2'. "
            "Check the file, or reformat the syllabus with one heading per unit."
        )
    first = all_headers[0][0]
    stop_idx = next((i for i in range(first + 1, len(lines)) if STOP_RE.match(lines[i])), len(lines))
    headers = [(i, m) for i, m in all_headers if i < stop_idx]

    pre = [l.strip() for l in lines[:first] if l.strip()]
    course = next((l for l in pre if not CREDIT_RE.fullmatch(l.strip())), "Course")
    cm = CREDIT_RE.search(text)
    credits = float(cm.group(1)) if cm else None

    units: list[Unit] = []
    warnings: list[str] = []
    for n, (idx, m) in enumerate(headers):
        end = headers[n + 1][0] if n + 1 < len(headers) else stop_idx
        rest = m.group(2)
        hours = None
        hm = HOURS_RE.search(rest)
        if hm:
            hours = float(hm.group(1))
            rest = (rest[: hm.start()] + rest[hm.end():]).strip(" -–—:,")
        title, inline = rest, ""
        if ":" in rest:
            title, inline = rest.split(":", 1)
        body = []
        for l in lines[idx + 1:end]:
            if HOURS_LINE_RE.match(l):
                hours = float(HOURS_RE.search(l).group(1))
            else:
                body.append(l)
        body_lines = ([inline] if inline.strip() else []) + body
        title = title.strip()
        if not title and body_lines:
            title = body_lines.pop(0).strip()
        topics = _extract_topics(body_lines)
        if not topics:
            warnings.append(f"Unit {m.group(1)} has no listed topics; treated '{title or 'the unit'}' as one topic.")
            topics = [title or f"Unit {m.group(1)}"]
        units.append(Unit(number=m.group(1).upper(), title=title or f"Unit {m.group(1)}",
                          topics=topics, stated_hours=hours))
    return Syllabus(course=course, credits=credits, units=units, warnings=warnings)

"""Free learning-resource links per topic.

Deliberately search-based: every link is a search on NPTEL / MIT OCW / YouTube
for the topic (plus the course name for disambiguation). These cannot 404 the
way hand-typed course URLs can, but they are *searches*, not hand-vetted videos.
"""
from __future__ import annotations

import re
from urllib.parse import quote_plus


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[\(\)\[\]]", " ", text)).strip()


def course_context(course: str) -> str:
    """'CS301 - Database Management Systems' -> 'Database Management Systems'."""
    return _clean(re.split(r"\s[-–—]\s", course)[-1])


def links_for(topic: str, course: str = "") -> list[tuple[str, str]]:
    q = _clean(topic)
    ctx = course_context(course) if course else ""
    full = f"{q} {ctx}".strip()
    return [
        ("NPTEL lectures", "https://www.youtube.com/results?search_query=" + quote_plus(f"NPTEL {full} lecture")),
        ("NPTEL site", "https://duckduckgo.com/?q=" + quote_plus(f"site:nptel.ac.in {full}")),
        ("MIT OCW", "https://ocw.mit.edu/search/?q=" + quote_plus(q)),
        ("YouTube (open)", "https://www.youtube.com/results?search_query=" + quote_plus(f"{full} explained full lecture")),
    ]

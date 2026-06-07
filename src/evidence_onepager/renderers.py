from __future__ import annotations

import json
from io import BytesIO
from urllib.parse import urlparse

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from .models import CompanyProfile, Fact, SourceRecord, UNVERIFIABLE


NAVY = HexColor("#14213D")
BLUE = HexColor("#2563EB")
PALE_BLUE = HexColor("#EAF1FF")
TEXT = HexColor("#1F2937")
MUTED = HexColor("#667085")
LINE = HexColor("#D9E2F2")
WHITE = HexColor("#FFFFFF")
AMBER = HexColor("#B45309")


def render_json(profile: CompanyProfile) -> str:
    return json.dumps(profile.to_dict(), indent=2, ensure_ascii=True)


def render_markdown(profile: CompanyProfile) -> str:
    source_index = {source.id: index for index, source in enumerate(profile.sources, start=1)}
    lines = [
        f"# {profile.resolved_name}",
        "",
        f"**Evidence coverage:** {profile.coverage_score}%  ",
        f"**Generated:** {profile.generated_at}",
        "",
    ]
    overview = profile.fact("overview") or profile.fact("official_description")
    if overview:
        lines.extend([overview.value, f"Sources: {_citations(overview, source_index)}", ""])

    core = [
        fact
        for fact in profile.facts
        if fact.category == "core" and fact.key != "official_description"
    ]
    lines.append("## Company facts")
    if core:
        for fact in core:
            conflict = (
                f" **Conflict:** {'; '.join(fact.conflict_values)}" if fact.conflict_values else ""
            )
            lines.append(
                f"- **{fact.label}:** {fact.value} "
                f"({_citations(fact, source_index)}, confidence {fact.confidence:.2f}){conflict}"
            )
    else:
        lines.append(f"- {UNVERIFIABLE}")

    lines.extend(["", "## Offerings"])
    offerings = profile.facts_in("offering")
    lines.extend(
        [
            f"- {fact.value} ({_citations(fact, source_index)})"
            for fact in offerings
        ]
        or [f"- {UNVERIFIABLE}"]
    )
    lines.extend(["", "## Recent headlines"])
    news = profile.facts_in("news")
    lines.extend(
        [f"- {fact.value} ({_citations(fact, source_index)})" for fact in news]
        or [f"- {UNVERIFIABLE}"]
    )

    lines.extend(["", "## Unsupported or conflicting information"])
    if profile.unsupported_fields:
        lines.extend(
            f"- **{field}:** {UNVERIFIABLE}" for field in profile.unsupported_fields
        )
    conflicts = [fact for fact in profile.facts if fact.status == "conflict"]
    lines.extend(
        f"- **{fact.label}:** selected `{fact.value}` by source quality; conflicting value(s): "
        f"{'; '.join(fact.conflict_values)}"
        for fact in conflicts
    )
    if not profile.unsupported_fields and not conflicts:
        lines.append("- None.")

    lines.extend(["", "## Sources"])
    for index, source in enumerate(profile.sources, start=1):
        lines.append(
            f"{index}. [{source.title}]({source.url}) - {source.source_type}, "
            f"retrieved {source.retrieved_at}"
        )
    return "\n".join(lines).strip() + "\n"


def select_pdf_facts(profile: CompanyProfile, max_sources: int = 9) -> list[Fact]:
    ordered: list[Fact] = []
    overview = profile.fact("overview") or profile.fact("official_description")
    if overview:
        ordered.append(overview)
    ordered.extend(
        fact
        for fact in profile.facts
        if fact.category == "core" and fact.key != "official_description"
    )
    ordered.extend(profile.facts_in("offering")[:3])
    ordered.extend(profile.facts_in("news")[:3])

    selected: list[Fact] = []
    used: set[str] = set()
    for fact in ordered:
        new_sources = used | set(fact.source_ids)
        if len(new_sources) <= max_sources:
            selected.append(fact)
            used = new_sources
    return selected


def render_pdf(profile: CompanyProfile) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    margin = 34
    y = height - margin

    pdf.setFillColor(NAVY)
    pdf.roundRect(margin, y - 74, width - 2 * margin, 74, 10, fill=1, stroke=0)
    pdf.setFillColor(WHITE)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(margin + 18, y - 28, _fit(profile.resolved_name, 36))
    pdf.setFont("Helvetica", 8.5)
    pdf.drawString(margin + 18, y - 47, "Evidence-first company one-pager")
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawRightString(width - margin - 18, y - 31, f"{profile.coverage_score}%")
    pdf.setFont("Helvetica", 7.5)
    pdf.drawRightString(width - margin - 18, y - 46, "core evidence coverage")
    y -= 90

    selected = select_pdf_facts(profile)
    source_map = {source.id: source for source in profile.sources}
    used_source_ids = list(
        dict.fromkeys(source_id for fact in selected for source_id in fact.source_ids)
    )
    source_index = {source_id: index for index, source_id in enumerate(used_source_ids, 1)}

    overview = next((fact for fact in selected if fact.category == "overview"), None)
    if overview:
        y = _section_heading(pdf, "Overview", margin, y)
        citation = _citation_text(overview, source_index)
        y = _draw_wrapped(
            pdf,
            f"{overview.value[:560]} {citation}",
            margin,
            y,
            width - 2 * margin,
            8.6,
            11,
            max_lines=5,
        )
        y -= 5

    core = [fact for fact in selected if fact.category == "core"]
    y = _section_heading(pdf, "Verified company facts", margin, y)
    column_gap = 16
    column_width = (width - 2 * margin - column_gap) / 2
    row_y = y
    for index, fact in enumerate(core[:6]):
        x = margin if index % 2 == 0 else margin + column_width + column_gap
        if index % 2 == 0 and index:
            row_y -= 50
        _draw_fact_box(pdf, fact, source_index, x, row_y, column_width)
    y = row_y - (50 if core else 4)

    offerings = [fact for fact in selected if fact.category == "offering"]
    news = [fact for fact in selected if fact.category == "news"]
    left_y = y
    right_y = y
    if offerings:
        left_y = _section_heading(pdf, "Offerings found", margin, left_y)
        for fact in offerings:
            left_y = _draw_bullet(pdf, fact, source_index, margin, left_y, column_width)
    else:
        left_y = _section_heading(pdf, "Offerings found", margin, left_y)
        left_y = _draw_plain(pdf, UNVERIFIABLE, margin, left_y, column_width)
    right_x = margin + column_width + column_gap
    right_y = _section_heading(pdf, "Recent signals", right_x, right_y)
    if news:
        for fact in news:
            right_y = _draw_bullet(pdf, fact, source_index, right_x, right_y, column_width)
    else:
        right_y = _draw_plain(pdf, UNVERIFIABLE, right_x, right_y, column_width)
    y = min(left_y, right_y) - 5

    y = _section_heading(pdf, "Transparency notes", margin, y)
    transparency = (
        ", ".join(profile.unsupported_fields[:5])
        if profile.unsupported_fields
        else "No required fields were unsupported."
    )
    if profile.unsupported_fields:
        transparency = f"{UNVERIFIABLE} Missing: {transparency}."
    conflicts = [fact.label for fact in selected if fact.status == "conflict"]
    if conflicts:
        transparency += f" Conflicts flagged: {', '.join(conflicts)}."
    y = _draw_wrapped(
        pdf,
        transparency,
        margin,
        y,
        width - 2 * margin,
        7.5,
        9.3,
        max_lines=2,
        color=AMBER if profile.unsupported_fields or conflicts else MUTED,
    )
    y -= 4

    y = _section_heading(pdf, "Sources", margin, y)
    for source_id in used_source_ids:
        source = source_map.get(source_id)
        if not source or y < 48:
            continue
        index = source_index[source_id]
        domain = (urlparse(source.url).hostname or source.publisher).removeprefix("www.")
        label = _fit(f"[{index}] {source.title} - {domain}", 86)
        pdf.setFont("Helvetica", 6.7)
        pdf.setFillColor(BLUE)
        pdf.drawString(margin, y, label)
        text_width = stringWidth(label, "Helvetica", 6.7)
        pdf.linkURL(source.url, (margin, y - 2, margin + text_width, y + 7), relative=0)
        y -= 9

    pdf.setStrokeColor(LINE)
    pdf.line(margin, 30, width - margin, 30)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica", 6.6)
    pdf.drawString(margin, 20, f"Generated {profile.generated_at} | No generative AI used")
    pdf.drawRightString(width - margin, 20, "Unsupported facts are never filled by inference")
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _citations(fact: Fact, source_index: dict[str, int]) -> str:
    citations = [f"[{source_index[source_id]}]" for source_id in fact.source_ids if source_id in source_index]
    return " ".join(citations)


def _citation_text(fact: Fact, source_index: dict[str, int]) -> str:
    return _citations(fact, source_index)


def _section_heading(pdf: canvas.Canvas, title: str, x: float, y: float) -> float:
    pdf.setFillColor(NAVY)
    pdf.setFont("Helvetica-Bold", 9.5)
    pdf.drawString(x, y, title.upper())
    return y - 14


def _draw_fact_box(
    pdf: canvas.Canvas,
    fact: Fact,
    source_index: dict[str, int],
    x: float,
    y: float,
    width: float,
) -> None:
    pdf.setFillColor(PALE_BLUE)
    pdf.roundRect(x, y - 42, width, 40, 5, fill=1, stroke=0)
    pdf.setFillColor(MUTED)
    pdf.setFont("Helvetica-Bold", 6.7)
    pdf.drawString(x + 8, y - 13, fact.label.upper())
    pdf.setFillColor(TEXT)
    text = f"{_fit(fact.value, 56)} {_citation_text(fact, source_index)}"
    _draw_wrapped(pdf, text, x + 8, y - 25, width - 16, 8, 9, max_lines=2)


def _draw_bullet(
    pdf: canvas.Canvas,
    fact: Fact,
    source_index: dict[str, int],
    x: float,
    y: float,
    width: float,
) -> float:
    pdf.setFillColor(BLUE)
    pdf.circle(x + 3, y - 3, 1.7, fill=1, stroke=0)
    text = f"{fact.value} {_citation_text(fact, source_index)}"
    return _draw_wrapped(pdf, text, x + 10, y, width - 10, 7.5, 9.2, max_lines=2) - 3


def _draw_plain(
    pdf: canvas.Canvas, text: str, x: float, y: float, width: float
) -> float:
    return _draw_wrapped(pdf, text, x, y, width, 7.5, 9.2, max_lines=2, color=MUTED)


def _draw_wrapped(
    pdf: canvas.Canvas,
    text: str,
    x: float,
    y: float,
    width: float,
    font_size: float,
    leading: float,
    max_lines: int,
    color=TEXT,
) -> float:
    lines = _wrap(text, width, "Helvetica", font_size)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = _fit(lines[-1], max(8, len(lines[-1]) - 3)) + "..."
    pdf.setFillColor(color)
    pdf.setFont("Helvetica", font_size)
    for line in lines:
        pdf.drawString(x, y, line)
        y -= leading
    return y


def _wrap(text: str, width: float, font: str, size: float) -> list[str]:
    words = text.replace("\n", " ").split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if current and stringWidth(trial, font, size) > width:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines or [""]


def _fit(text: str, max_chars: int) -> str:
    clean = " ".join(text.split())
    return clean if len(clean) <= max_chars else clean[: max_chars - 1].rstrip() + "..."


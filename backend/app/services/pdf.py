"""Audit report PDF (fpdf2, Unicode font bundled in app/assets)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SEV_RGB = {"high": (200, 30, 30), "medium": (220, 120, 0), "low": (40, 90, 200)}


class _PDF(FPDF):
    def __init__(self, org_name: str, ref: str):
        super().__init__(format="A4")
        self.org_name, self.ref = org_name, ref
        self.add_font("dv", "", str(ASSETS / "DejaVuSans.ttf"))
        self.add_font("dv", "B", str(ASSETS / "DejaVuSans-Bold.ttf"))
        self.set_auto_page_break(True, margin=18)
        self.set_margins(16, 16, 16)

    def header(self):
        self.set_font("dv", "B", 9)
        self.set_text_color(90, 90, 90)
        self.cell(0, 6, f"SiteGuard · {self.org_name}", new_x=XPos.LMARGIN, new_y=YPos.TOP)
        self.cell(0, 6, self.ref, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(220, 220, 220)
        self.line(16, self.get_y() + 1, 194, self.get_y() + 1)
        self.ln(5)

    def footer(self):
        self.set_y(-12)
        self.set_font("dv", "", 8)
        self.set_text_color(130, 130, 130)
        self.cell(0, 6, "Faces blurred before storage. For safety coaching, not discipline. "
                        f"Page {self.page_no()}/{{nb}}", align="C")


def _h(pdf: _PDF, text: str) -> None:
    pdf.ln(3)
    pdf.set_font("dv", "B", 12)
    pdf.set_text_color(20, 20, 20)
    pdf.cell(0, 8, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def _p(pdf: _PDF, text: str, size: int = 10) -> None:
    pdf.set_font("dv", "", size)
    pdf.set_text_color(40, 40, 40)
    pdf.multi_cell(0, 5.5, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def render(*, org_name: str, report_ref: str, audit_ref: str, site: dict, content: dict,
           incidents: list[dict], approved_by: str | None, approved_at: datetime | None,
           photos: list[tuple[str, bytes]] | None = None) -> bytes:
    pdf = _PDF(org_name, report_ref)
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_font("dv", "B", 18)
    pdf.cell(0, 10, "Site safety audit report", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    _p(pdf, f"Site: {site['name']}  ·  {site.get('location') or ''}\n"
            f"Audit: {audit_ref}  ·  Report: {report_ref}\n"
            f"Overall risk: {content.get('overall_risk', '-').upper()}\n"
            + (f"Approved by {approved_by} on {approved_at:%d %b %Y %H:%M} UTC"
               if approved_by and approved_at else "DRAFT: not yet approved"))

    _h(pdf, "Executive summary")
    _p(pdf, content.get("executive_summary", ""))

    _h(pdf, f"Confirmed incidents ({len(incidents)})")
    if not incidents:
        _p(pdf, "No confirmed incidents.")
    for i in incidents:
        r, g, b = SEV_RGB.get(i["severity"], (60, 60, 60))
        pdf.set_font("dv", "B", 10)
        pdf.set_text_color(r, g, b)
        pdf.cell(0, 6, f"{i['reference']} · {i['category'].replace('_', ' ')} · {i['severity']}",
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        _p(pdf, f"{i['description']}\nRule: {i['rule_id']} {i.get('rule_title', '')}", 9)
        pdf.ln(1)

    if content.get("key_findings"):
        _h(pdf, "Key findings")
        _p(pdf, "\n".join(f"• {f}" for f in content["key_findings"]))

    _h(pdf, "Corrective actions")
    acts = content.get("corrective_actions") or []
    _p(pdf, "\n".join(f"{n}. {a['action']}  (owner: {a.get('owner', '-')}, {a.get('timing', '-')})"
                      for n, a in enumerate(acts, 1)) or "None required.")

    if content.get("positive_observations"):
        _h(pdf, "Positive observations")
        _p(pdf, "\n".join(f"• {o}" for o in content["positive_observations"]))

    if content.get("officer_notes"):
        _h(pdf, "Officer notes")
        _p(pdf, content["officer_notes"])

    for caption, jpeg in photos or []:
        pdf.add_page()
        _h(pdf, caption)
        import io
        pdf.image(io.BytesIO(jpeg), w=178)
    return bytes(pdf.output())

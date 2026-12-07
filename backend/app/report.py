"""PDF inspection report (ReportLab): confirmed findings only, with annotated before/after evidence."""
from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape as esc

import cv2
import numpy as np
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

DISCLAIMER = ("AI output is decision support, not proof of damage or guest responsibility. "
              "Every finding in this report was reviewed and confirmed by staff.")
NAVY = colors.HexColor("#1b365d")
H1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=16, textColor=NAVY, spaceAfter=6)
H2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11, textColor=NAVY, spaceBefore=8, spaceAfter=4)
BODY = ParagraphStyle("b", fontName="Helvetica", fontSize=9, leading=12)
SMALL = ParagraphStyle("s", fontName="Helvetica-Oblique", fontSize=8, leading=10, textColor=colors.grey)
PAD = 40


def _evidence(img: np.ndarray | None, box: dict | None, color) -> Image | Paragraph:
    """Crop around the box (padded) with the box drawn; whole frame if there is no box."""
    if img is None:
        return Paragraph("(no image)", SMALL)
    img = img.copy()
    if box:
        x1, y1, x2, y2 = (int(box[k]) for k in ("x1", "y1", "x2", "y2"))
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 3)
        h, w = img.shape[:2]
        img = img[max(0, y1 - PAD):min(h, y2 + PAD), max(0, x1 - PAD):min(w, x2 + PAD)]
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    ih, iw = img.shape[:2]
    width = 80 * mm
    return Image(BytesIO(buf.tobytes()), width=width, height=min(70 * mm, width * ih / max(1, iw)), kind="proportional")


def build_report(room_name: str, comparison: dict, findings: list[dict], before_imgs: dict, after_imgs: dict,
                 missing_views: list[str]) -> bytes:
    """findings: confirmed, non-unchanged rows as dicts. *_imgs: view_id -> BGR keyframe."""
    out = BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm,
                            bottomMargin=15 * mm, title=f"Inspection report - {room_name}", pageCompression=0)
    story = [Paragraph("Room Inspection Report", H1),
             Paragraph(f"Room: <b>{esc(room_name)}</b> &nbsp; | &nbsp; Comparison #{comparison['id']} &nbsp; | &nbsp; "
                       f"Created: {comparison['created_at'][:16].replace('T', ' ')} UTC &nbsp; | &nbsp; Report generated: "
                       f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC", BODY),
             Spacer(1, 6)]

    sev = Counter(f["severity"] or "-" for f in findings)
    kinds = Counter(f["type"] for f in findings)
    summary = [["Confirmed findings", str(len(findings))]]
    summary += [[f"Type: {k}", str(v)] for k, v in sorted(kinds.items())]
    summary += [[f"Severity: {k}", str(sev[k])] for k in ("high", "medium", "low") if sev[k]]
    summary += [["Views not captured", ", ".join(missing_views) or "none"]]
    t = Table(summary, colWidths=[60 * mm, 110 * mm])
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 9), ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
                           ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef2f8"))]))
    story += [Paragraph("Summary", H2), t]

    story.append(Paragraph("Confirmed findings", H2))
    if not findings:
        story.append(Paragraph("No issues were confirmed for this stay.", BODY))
    for n, f in enumerate(findings, 1):
        head = (f"<b>{n}. {f['type'].replace('_', ' ').title()}: {esc(f['label'])}</b> &nbsp; view <i>{esc(f['view_id'])}</i> &nbsp; "
                f"severity <b>{f['severity'] or '-'}</b> &nbsp; AI confidence {f['confidence']:.2f}")
        note = f"Reviewer note: {esc(f['reviewer_note'])}" if f.get("reviewer_note") else "Reviewer note: -"
        reviewed = (f["reviewed_at"] or "")[:16].replace("T", " ")
        pics = Table([[Paragraph("Before (check-in)", SMALL), Paragraph("After (check-out)", SMALL)],
                      # boxes are per-frame (vision projects missing/new items onto the other frame when aligned);
                      # without a box the whole frame is shown
                      [_evidence(before_imgs.get(f["view_id"]), f["box_before"], (0, 160, 0)),
                       _evidence(after_imgs.get(f["view_id"]), f["box_after"], (0, 0, 220))]],
                     colWidths=[88 * mm, 88 * mm])
        pics.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(KeepTogether([Paragraph(head, BODY), Paragraph(f"{note} &nbsp; (confirmed {reviewed} UTC)", SMALL),
                                   pics, Spacer(1, 8)]))

    story += [Spacer(1, 10), Paragraph(DISCLAIMER, SMALL)]
    doc.build(story)
    return out.getvalue()

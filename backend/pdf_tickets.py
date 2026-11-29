"""Builds the PDF that is emailed to buyers: realistic raffle tickets, 3 per A4 page.
Uses only reportlab's built-in fonts, so no font files are needed."""
import io
import random
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, white
from reportlab.pdfbase.pdfmetrics import stringWidth

PAPER = {"pink": "#f7d4da", "yellow": "#f8e6a0", "blue": "#cde2f5", "green": "#cfe9cf"}
INK = {"yellow": "#b3261e", "green": "#b3261e"}      # every other colour uses red ink
W, H = 170 * mm, 63 * mm                              # one ticket
STUB = W * 0.24                                       # width of the left stub
PER_PAGE = 3
ORD = ["1st", "2nd", "3rd"]
DARK = HexColor("#2b2430")
GREY = HexColor("#6b5560")


def _t(s):
    """Built-in PDF fonts only cover Latin-1; swap anything else for '?' so a name can never break the PDF."""
    return str(s or "").encode("latin-1", "replace").decode("latin-1")


def _fit(text, font, size, max_w):
    text = _t(text)
    while text and stringWidth(text, font, size) > max_w:
        text = text[:-1]
    return text


def _money(cents):
    s = f"${cents / 100:.2f}"
    return s[:-3] if s.endswith(".00") else s


def _ticket(c, x, y, info, number, name):
    paper = HexColor(PAPER.get(info.get("tone"), PAPER["pink"]))
    ink = HexColor(INK.get(info.get("tone"), "#c8102e"))
    price = _money(info["price_cents"])
    c.saveState()
    c.translate(x, y)

    # paper + punched notches (white circles over the edge) + perforation line
    c.setFillColor(paper); c.setStrokeColor(DARK); c.setLineWidth(.6)
    c.roundRect(0, 0, W, H, 2 * mm, stroke=1, fill=1)
    n = 3.2 * mm
    c.setFillColor(white)
    for cx, cy in [(0, H / 2), (W, H / 2), (STUB, 0), (STUB, H)]:
        c.circle(cx, cy, n, stroke=0, fill=1)
    c.setStrokeColor(GREY); c.setLineWidth(.6); c.setDash([1.5, 1.5], 0)
    c.line(STUB, n, STUB, H - n)
    c.setDash([], 0)

    # ----- stub -----
    c.setFillColor(DARK); c.setFont("Helvetica-Bold", 5.5)
    c.drawCentredString(STUB / 2, H - 8 * mm, "KEEP THIS STUB")
    c.setFillColor(ink); c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(STUB / 2, H / 2 + 7 * mm, "No.")
    c.setFont("Courier-Bold", 17)
    c.drawCentredString(STUB / 2, H / 2 - .5 * mm, f"{number:06d}")
    c.setStrokeColor(DARK); c.setLineWidth(.5)
    c.line(5 * mm, 17 * mm, STUB - 5 * mm, 17 * mm)
    c.line(5 * mm, 11 * mm, STUB - 5 * mm, 11 * mm)
    c.setFillColor(DARK); c.setFont("Helvetica-Oblique", 8)
    c.drawString(5 * mm, 18.2 * mm, _fit(name, "Helvetica-Oblique", 8, STUB - 10 * mm))
    c.setFillColor(ink); c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(STUB / 2, 4 * mm, price)

    # ----- main panel -----
    mx0, mx1, my0, my1 = STUB + 5 * mm, W - 6 * mm, 5 * mm, H - 5 * mm
    cx = (mx0 + mx1) / 2
    c.setStrokeColor(DARK); c.setFillColor(DARK)
    c.setLineWidth(1.2); c.roundRect(mx0, my0, mx1 - mx0, my1 - my0, 2.5 * mm, stroke=1, fill=0)
    c.setLineWidth(.4); c.roundRect(mx0 + 1.2 * mm, my0 + 1.2 * mm, mx1 - mx0 - 2.4 * mm, my1 - my0 - 2.4 * mm, 2 * mm, stroke=1, fill=0)

    c.setFillColor(ink); c.setFont("Helvetica-Bold", 25)
    c.drawCentredString(cx, my1 - 12 * mm, "FGA RAFFLE")
    c.setStrokeColor(DARK); c.setLineWidth(.6)
    c.line(mx0 + 4 * mm, my1 - 15.5 * mm, mx1 - 4 * mm, my1 - 15.5 * mm)
    c.line(mx0 + 4 * mm, my1 - 22 * mm, mx1 - 4 * mm, my1 - 22 * mm)
    c.setFillColor(DARK); c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(cx, my1 - 20.2 * mm, _fit(str(info["title"]).upper(), "Helvetica-Bold", 8, mx1 - mx0 - 10 * mm))

    # prizes (first three) and price seal
    for i, p in enumerate(info["prizes"][:3]):
        py = my1 - 28 * mm - i * 5.5 * mm
        c.setFillColor(ink); c.setFont("Helvetica-Bold", 10)
        c.drawString(mx0 + 7 * mm, py, ORD[i])
        c.setFillColor(DARK); c.setFont("Times-Bold", 11)
        c.drawString(mx0 + 17 * mm, py, _fit(p.get("value") or p.get("name"), "Times-Bold", 11, 70 * mm))
    sx, sy, sr = mx1 - 17 * mm, H / 2 - 5 * mm, 8 * mm
    c.setFillColor(ink); c.circle(sx, sy, sr, stroke=0, fill=1)
    c.setStrokeColor(ink); c.setLineWidth(.6); c.setDash([2, 1.5], 0)
    c.circle(sx, sy, sr + 1.4 * mm, stroke=1, fill=0)
    c.setDash([], 0)
    c.setFillColor(paper); c.setFont("Helvetica-Bold", 14 if len(price) <= 5 else 11)
    c.drawCentredString(sx, sy - .5 * mm, price)
    c.setFont("Helvetica-Bold", 4.5)
    c.drawCentredString(sx, sy - 4 * mm, "PER TICKET")

    # number, barcode, small print
    c.setFillColor(ink); c.setFont("Helvetica-Bold", 7)
    c.drawString(mx0 + 5 * mm, my0 + 10.5 * mm, "No.")
    c.setFont("Courier-Bold", 15)
    c.drawString(mx0 + 11 * mm, my0 + 6.5 * mm, f"{number:06d}")
    rng = random.Random(number)
    bx, end = mx0 + 44 * mm, mx1 - 5 * mm
    c.setFillColor(DARK)
    while True:
        w = rng.choice([.3, .3, .6, .9]) * mm
        if bx + w > end:
            break
        c.rect(bx, my0 + 6 * mm, w, 6 * mm, stroke=0, fill=1)
        bx += w + rng.choice([.3, .6, .9]) * mm
    c.setFont("Helvetica", 4.6)
    c.drawCentredString(cx, my0 + 2.6 * mm, "Need not be present to win. Winners notified by email. Void where prohibited.")
    c.restoreState()


def make_tickets_pdf(info, tickets):
    """info = {title, tone, price_cents, prizes:[{name,value}]}; tickets = [{number, name}]. Returns PDF bytes."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle("FGA Raffle tickets - " + _t(info["title"])); c.setAuthor("FGA Raffle")
    pw, ph = A4
    x = (pw - W) / 2
    pages = [tickets[i:i + PER_PAGE] for i in range(0, len(tickets), PER_PAGE)] or [[]]
    for p, chunk in enumerate(pages, 1):
        c.setFillColor(DARK); c.setFont("Helvetica-Bold", 13)
        c.drawString(x, ph - 22 * mm, "FGA Raffle")
        c.setFont("Helvetica", 9)
        c.drawString(x, ph - 28 * mm, f"{_t(info['title'])} - {len(tickets)} ticket{'' if len(tickets) == 1 else 's'}")
        for i, t in enumerate(chunk):
            _ticket(c, x, ph - 36 * mm - H - i * (H + 9 * mm), info, t["number"], t["name"])
        c.setFont("Helvetica", 7.5); c.setFillColor(GREY)
        c.drawString(x, 12 * mm, "Keep this PDF as your proof of entry. Good luck!")
        c.drawRightString(x + W, 12 * mm, f"Page {p} of {len(pages)}")
        c.showPage()
    c.save()
    return buf.getvalue()

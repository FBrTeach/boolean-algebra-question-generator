"""Common styles and helpers shared across all rendering modules."""
from __future__ import annotations

import os

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# ── Unicode-capable font registration ────────────────────────────────────────
# Helvetica (built-in) is Latin-1 only — ∧/∨/¬/≡ won't render.
# DejaVu Sans is bundled inside matplotlib (already a dependency via schemdraw)
# and covers the full Unicode range we need.

def _register_fonts() -> tuple[str, str, str, str]:
    """Register DejaVu Sans from matplotlib's bundled fonts.
    Falls back to Helvetica if matplotlib is not found (shouldn't happen).
    """
    try:
        import matplotlib
        font_dir = os.path.join(
            os.path.dirname(matplotlib.__file__), 'mpl-data', 'fonts', 'ttf'
        )
        paths = {
            'DocFont':        os.path.join(font_dir, 'DejaVuSans.ttf'),
            'DocFont-Bold':   os.path.join(font_dir, 'DejaVuSans-Bold.ttf'),
            'DocFont-Italic': os.path.join(font_dir, 'DejaVuSans-Oblique.ttf'),
            'DocFont-BoldIt': os.path.join(font_dir, 'DejaVuSans-BoldOblique.ttf'),
        }
        if all(os.path.isfile(p) for p in paths.values()):
            for name, path in paths.items():
                pdfmetrics.registerFont(TTFont(name, path))
            pdfmetrics.registerFontFamily(
                'DocFont',
                normal='DocFont',
                bold='DocFont-Bold',
                italic='DocFont-Italic',
                boldItalic='DocFont-BoldIt',
            )
            return ('DocFont', 'DocFont-Bold', 'DocFont-Italic', 'DocFont-BoldIt')
    except Exception:
        pass
    return ('Helvetica', 'Helvetica-Bold', 'Helvetica-Oblique', 'Helvetica-BoldOblique')


_F, _FB, _FI, _FBI = _register_fonts()


# ── colour palette ────────────────────────────────────────────────────────────

HEADING_BG   = colors.HexColor('#1a1a2e')
HEADING_FG   = colors.white
SUBHEAD_BG   = colors.HexColor('#16213e')
RULE_COLOUR  = colors.HexColor('#0f3460')
MARKS_COLOUR = colors.HexColor('#e94560')

GROUP_COLOURS = [
    colors.Color(1,   0.2, 0.2, alpha=0.25),
    colors.Color(0.2, 0.5, 1,   alpha=0.25),
    colors.Color(0.2, 0.8, 0.2, alpha=0.25),
    colors.Color(1,   0.6, 0.1, alpha=0.25),
    colors.Color(0.7, 0.2, 0.9, alpha=0.25),
]


# ── paragraph styles ──────────────────────────────────────────────────────────

_base = getSampleStyleSheet()

STYLE_BODY = ParagraphStyle(
    'body',
    parent=_base['Normal'],
    fontName=_F,
    fontSize=11,
    leading=15,
    spaceAfter=4,
)

STYLE_QUESTION = ParagraphStyle(
    'question',
    parent=STYLE_BODY,
    fontSize=12,
    leading=17,
    spaceAfter=6,
)

STYLE_BOLD = ParagraphStyle(
    'bold',
    parent=STYLE_BODY,
    fontName=_FB,
    fontSize=11,
)

STYLE_SMALL = ParagraphStyle(
    'small',
    parent=STYLE_BODY,
    fontSize=9,
    leading=12,
)

STYLE_RULE = ParagraphStyle(
    'rule',
    parent=STYLE_BODY,
    fontName=_FI,
    fontSize=9,
    textColor=RULE_COLOUR,
)

STYLE_MARKS = ParagraphStyle(
    'marks',
    parent=STYLE_BODY,
    fontName=_FB,
    fontSize=10,
    alignment=TA_RIGHT,
    textColor=MARKS_COLOUR,
)

STYLE_HEADING = ParagraphStyle(
    'heading',
    parent=_base['Heading2'],
    fontName=_FB,
    fontSize=13,
    textColor=HEADING_FG,
    backColor=HEADING_BG,
    leading=18,
    spaceBefore=12,
    spaceAfter=6,
    leftIndent=-6,
    rightIndent=-6,
    borderPad=4,
)

STYLE_QNUM = ParagraphStyle(
    'qnum',
    parent=STYLE_BODY,
    fontName=_FB,
    fontSize=11,
)


# ── table style helpers ───────────────────────────────────────────────────────

TABLE_STYLE_BASE = [
    ('FONTNAME',       (0, 0), (-1, -1), _F),
    ('FONTSIZE',       (0, 0), (-1, -1), 10),
    ('GRID',           (0, 0), (-1, -1), 0.5, colors.grey),
    ('ALIGN',          (0, 0), (-1, -1), 'CENTER'),
    ('VALIGN',         (0, 0), (-1, -1), 'MIDDLE'),
    ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.white, colors.HexColor('#f8f8f8')]),
    ('FONTNAME',       (0, 0), (-1, 0),  _FB),
    ('BACKGROUND',     (0, 0), (-1, 0),  colors.HexColor('#dde3f0')),
]


def marks_str(marks: int) -> str:
    return f"[{marks} mark{'s' if marks != 1 else ''}]"

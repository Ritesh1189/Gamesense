"""Fonts for the PDF report.

Body text uses the built-in Helvetica family (always available, consistent look). Helvetica cannot draw
Devanagari (Marathi/Hindi names), the rupee sign and similar characters, so any text containing such a
character is drawn with a Unicode font found on the machine (Windows: Nirmala UI / Segoe UI; Linux: Noto /
DejaVu). Fonts are loaded from the operating system and are NOT bundled with GameSense.

If no Unicode font exists, unsupported characters are replaced with "?" rather than printing boxes, and the
report still generates.
"""
import os
from xml.sax.saxutils import escape

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

UNI = "GSUnicode"
UNI_BOLD = "GSUnicode-Bold"

_CANDIDATES = [
    # (regular, bold)
    ("C:/Windows/Fonts/Nirmala.ttf", "C:/Windows/Fonts/NirmalaB.ttf"),                       # Devanagari + Latin + rupee
    ("C:/Windows/Fonts/mangal.ttf", "C:/Windows/Fonts/mangalb.ttf"),
    ("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf"),
]

_state = {"loaded": False, "available": False}


def ensure_fonts():
    """Register the Unicode font once. Returns True if one is available."""
    if _state["loaded"]:
        return _state["available"]
    _state["loaded"] = True
    for regular, bold in _CANDIDATES:
        if os.path.exists(regular):
            try:
                pdfmetrics.registerFont(TTFont(UNI, regular))
                pdfmetrics.registerFont(TTFont(UNI_BOLD, bold if os.path.exists(bold) else regular))
                _state["available"] = True
                break
            except Exception:  # a broken font file must never stop a report from being generated
                continue
    return _state["available"]


def needs_unicode(text) -> bool:
    """True if Helvetica (Windows-1252) cannot draw every character of `text`."""
    try:
        str(text).encode("cp1252")
        return False
    except UnicodeEncodeError:
        return True


def markup(text, bold=False) -> str:
    """Escape text for a reportlab Paragraph and switch to the Unicode font only where needed."""
    text = "" if text is None else str(text)
    if not needs_unicode(text):
        return escape(text)
    if ensure_fonts():
        return f'<font name="{UNI_BOLD if bold else UNI}">{escape(text)}</font>'
    safe = "".join(c if not needs_unicode(c) else "?" for c in text)
    return escape(safe)


def canvas_font(text, bold=False):
    """(font name, text) to use with canvas.drawString for possibly non-Latin text."""
    text = "" if text is None else str(text)
    if not needs_unicode(text):
        return ("Helvetica-Bold" if bold else "Helvetica"), text
    if ensure_fonts():
        return (UNI_BOLD if bold else UNI), text
    return ("Helvetica-Bold" if bold else "Helvetica"), "".join(c if not needs_unicode(c) else "?" for c in text)

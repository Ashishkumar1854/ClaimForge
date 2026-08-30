from __future__ import annotations

from typing import Iterable, Optional

import fitz


def _wrap_text_lines(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def build_pdf_bytes(title: str, body: str) -> bytes:
    """Render a small PDF containing the provided text."""

    document = fitz.open()
    page = document.new_page(width=612, height=792)

    header = title.strip()
    content = _wrap_text_lines(body)
    text = f"{header}\n\n{content}" if header else content

    rect = fitz.Rect(54, 54, 558, 738)
    overflow = page.insert_textbox(
        rect,
        text,
        fontsize=11,
        fontname="helv",
        lineheight=1.25,
    )

    if overflow < 0:
        page2 = document.new_page(width=612, height=792)
        page2.insert_textbox(
            fitz.Rect(54, 54, 558, 738),
            text,
            fontsize=10,
            fontname="helv",
            lineheight=1.2,
        )

    return document.tobytes()

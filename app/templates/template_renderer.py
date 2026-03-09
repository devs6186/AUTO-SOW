"""Render agent output into .docx and optionally PDF documents."""
import io
import logging
import re
import shutil
from pathlib import Path

logger = logging.getLogger("app.templates.template_renderer")

_PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Z0-9_]+)\s*\}\}")


class TemplateRenderer:
    """Fill a .docx template with extracted field values and export."""

    def __init__(self, template_path: str) -> None:
        self._template = Path(template_path)
        if not self._template.exists():
            raise FileNotFoundError(f"Template not found: {template_path}")

    def render_docx(
        self,
        field_values: dict[str, str],
        output_path: str,
    ) -> str:
        """
        Replace all {{FIELD}} placeholders in the template with *field_values*.

        Args:
            field_values: Mapping of placeholder name → replacement text.
            output_path: Destination .docx file path.

        Returns:
            Absolute path to the written file.
        """
        try:
            from docx import Document  # type: ignore[import]
        except ImportError as exc:
            raise RuntimeError("python-docx is required. Run: pip install python-docx") from exc

        doc = Document(str(self._template))

        # Replace in paragraphs
        for para in doc.paragraphs:
            _replace_in_paragraph(para, field_values)

        # Replace in tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        _replace_in_paragraph(para, field_values)

        # Replace in headers / footers
        for section in doc.sections:
            for part in (section.header, section.footer):
                if part:
                    for para in part.paragraphs:
                        _replace_in_paragraph(para, field_values)

        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(dest))
        logger.info("Rendered DOCX: %s (%d fields)", dest, len(field_values))
        return str(dest)

    def render_txt(self, content: str, output_path: str) -> str:
        """Write *content* as a plain-text file (no template substitution)."""
        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        return str(dest)

    def render_pdf(self, docx_path: str, output_path: str) -> str:
        """
        Convert *docx_path* to PDF using docx2pdf (requires Microsoft Word on Windows/macOS
        or LibreOffice on Linux).

        Returns the PDF path.
        """
        try:
            from docx2pdf import convert  # type: ignore[import]
        except ImportError as exc:
            raise RuntimeError(
                "docx2pdf is required. Run: pip install docx2pdf"
            ) from exc

        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        convert(docx_path, str(dest))
        logger.info("Exported PDF: %s", dest)
        return str(dest)


# ── Run-level helpers ──────────────────────────────────────────────────────────


def _replace_in_paragraph(para, values: dict[str, str]) -> None:
    """Replace {{KEY}} placeholders in a paragraph, preserving run formatting."""
    full_text = "".join(run.text for run in para.runs)
    if "{{" not in full_text:
        return

    def _replacer(m: re.Match) -> str:
        key = m.group(1)
        return values.get(key, m.group(0))   # leave untouched if key not in values

    new_text = _PLACEHOLDER_RE.sub(_replacer, full_text)
    if new_text == full_text:
        return

    # Put everything in the first run, clear the rest
    if para.runs:
        para.runs[0].text = new_text
        for run in para.runs[1:]:
            run.text = ""

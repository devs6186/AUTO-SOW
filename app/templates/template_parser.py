"""Parse .docx templates to extract placeholder fields."""
import re
import logging
from pathlib import Path

logger = logging.getLogger("app.templates.template_parser")

# Matches {{FIELD_NAME}} or {{ FIELD_NAME }}
_PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Z0-9_]+)\s*\}\}")


class TemplateParser:
    """Extract placeholder field names from a .docx template."""

    def __init__(self, template_path: str) -> None:
        self._path = Path(template_path)
        if not self._path.exists():
            raise FileNotFoundError(f"Template not found: {template_path}")

    def extract_fields(self) -> list[str]:
        """
        Return all unique placeholder names found in the template.

        Scans paragraph text, table cells, and headers/footers.
        """
        try:
            from docx import Document  # type: ignore[import]
        except ImportError as exc:
            raise RuntimeError("python-docx is required. Run: pip install python-docx") from exc

        doc = Document(str(self._path))
        found: set[str] = set()

        # Body paragraphs
        for para in doc.paragraphs:
            found.update(_PLACEHOLDER_RE.findall(para.text))

        # Tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        found.update(_PLACEHOLDER_RE.findall(para.text))

        # Headers and footers
        for section in doc.sections:
            for part in (section.header, section.footer):
                if part:
                    for para in part.paragraphs:
                        found.update(_PLACEHOLDER_RE.findall(para.text))

        logger.info("Found %d fields in %s: %s", len(found), self._path.name, sorted(found))
        return sorted(found)

    def as_field_dict(self) -> dict[str, str]:
        """Return a dict of {field_name: ''} for use as template_sow / template_mom."""
        return {f: "" for f in self.extract_fields()}

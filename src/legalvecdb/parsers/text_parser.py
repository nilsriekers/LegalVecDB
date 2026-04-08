"""
Text parser for court decisions.

Converts HTML/PDF to plain text and segments into standard sections.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from legalvecdb.schemas.decision import DecisionRaw, DecisionSection

logger = logging.getLogger(__name__)


@dataclass
class ParsedSection:
    """A parsed section of a court decision."""
    
    section_type: DecisionSection
    text: str
    start_pos: int
    end_pos: int


class TextParser:
    """Parser for court decision text.
    
    Handles:
    - HTML to plain text conversion
    - PDF text extraction
    - Section segmentation (Tenor, Tatbestand, Gründe)
    """
    
    # German section headers (case-insensitive patterns)
    SECTION_PATTERNS = {
        DecisionSection.TENOR: [
            r"(?:^|\n)\s*(?:Tenor|TENOR|Im Namen des Volkes|Urteilsformel)\s*[:.]?\s*(?:\n|$)",
            r"(?:^|\n)\s*(?:hat\s+(?:das\s+)?(?:Gericht|Amtsgericht|Landgericht).*?(?:erkannt|beschlossen))\s*[:.]?\s*",
        ],
        DecisionSection.TATBESTAND: [
            r"(?:^|\n)\s*(?:Tatbestand|TATBESTAND|Sachverhalt|I\.\s*Sachverhalt)\s*[:.]?\s*(?:\n|$)",
            r"(?:^|\n)\s*(?:Zum Sachverhalt|Die Staatsanwaltschaft\s+(?:wirft|legt))\s*",
        ],
        DecisionSection.GRUENDE: [
            r"(?:^|\n)\s*(?:Gründe|GRÜNDE|Entscheidungsgründe|ENTSCHEIDUNGSGRÜNDE)\s*[:.]?\s*(?:\n|$)",
            r"(?:^|\n)\s*(?:II\.\s*Gründe|Zur Begründung|Die Berufung)\s*",
        ],
    }
    
    def __init__(self):
        """Initialize the parser."""
        # Compile patterns for efficiency
        self._compiled_patterns: dict[DecisionSection, list[re.Pattern]] = {}
        for section, patterns in self.SECTION_PATTERNS.items():
            self._compiled_patterns[section] = [
                re.compile(p, re.IGNORECASE | re.MULTILINE) for p in patterns
            ]
    
    def parse_html(self, html_content: str) -> str:
        """Convert HTML to plain text.
        
        Args:
            html_content: Raw HTML string.
            
        Returns:
            Extracted plain text.
        """
        try:
            from bs4 import BeautifulSoup
            
            soup = BeautifulSoup(html_content, "html.parser")
            
            # Remove script and style elements
            for element in soup(["script", "style", "nav", "footer", "header"]):
                element.decompose()
            
            # Get text with newlines preserved
            text = soup.get_text(separator="\n", strip=True)
            
            # Clean up excessive whitespace
            text = re.sub(r"\n{3,}", "\n\n", text)
            text = re.sub(r"[ \t]+", " ", text)
            
            return text.strip()
            
        except ImportError:
            logger.warning("BeautifulSoup not available, returning raw content")
            return html_content
    
    def parse_pdf(self, pdf_path: str) -> str:
        """Extract text from a PDF file.
        
        Args:
            pdf_path: Path to the PDF file.
            
        Returns:
            Extracted plain text.
        """
        try:
            import fitz  # PyMuPDF
            
            doc = fitz.open(pdf_path)
            text_parts = []
            
            for page in doc:
                text_parts.append(page.get_text())
            
            doc.close()
            
            text = "\n".join(text_parts)
            
            # Clean up
            text = re.sub(r"\n{3,}", "\n\n", text)
            
            return text.strip()
            
        except ImportError:
            logger.error("PyMuPDF not available for PDF parsing")
            raise
    
    def segment_sections(self, text: str) -> dict[DecisionSection, str]:
        """Segment text into standard decision sections.
        
        Args:
            text: Full decision text.
            
        Returns:
            Dict mapping section types to text content.
        """
        sections: dict[DecisionSection, str] = {}
        
        # Find section boundaries
        boundaries: list[tuple[int, DecisionSection]] = []
        
        for section_type, patterns in self._compiled_patterns.items():
            for pattern in patterns:
                match = pattern.search(text)
                if match:
                    boundaries.append((match.start(), section_type))
                    break  # Use first matching pattern
        
        if not boundaries:
            # No sections found, treat entire text as full
            sections[DecisionSection.FULL] = text
            return sections
        
        # Sort by position
        boundaries.sort(key=lambda x: x[0])
        
        # Extract text for each section
        for i, (start_pos, section_type) in enumerate(boundaries):
            # End is either start of next section or end of text
            if i + 1 < len(boundaries):
                end_pos = boundaries[i + 1][0]
            else:
                end_pos = len(text)
            
            section_text = text[start_pos:end_pos].strip()
            
            # Remove the header itself from the section text
            for pattern in self._compiled_patterns[section_type]:
                section_text = pattern.sub("", section_text, count=1).strip()
            
            if section_text:
                sections[section_type] = section_text
        
        # Also store full text
        sections[DecisionSection.FULL] = text
        
        return sections
    
    def enrich_decision(self, decision: DecisionRaw) -> DecisionRaw:
        """Enrich a decision with parsed sections if missing.
        
        Args:
            decision: Raw decision with full_text.
            
        Returns:
            Decision with sections populated.
        """
        if decision.sections:
            # Already has sections
            return decision
        
        # Try to segment the full text
        sections = self.segment_sections(decision.full_text)
        
        # Update decision
        decision.sections = sections
        
        return decision

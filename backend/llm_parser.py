import re
from typing import List
from .utils.models import ParsedLLMOutput
from .utils.logger import get_logger

logger = get_logger(__name__)

def _extract_section_content(section_title: str, text: str) -> str:
    """Extracts content from a specific markdown section."""
    pattern = re.compile(
        rf"###\s*{re.escape(section_title)}\s*\n(.*?)(?=\n###\s*|\Z)",
        re.DOTALL | re.IGNORECASE
    )
    match = pattern.search(text)
    return match.group(1).strip() if match else ""

def _clean_markdown(text: str) -> str:
    """Converts basic markdown formatting to clean plain text."""
    if not text:
        return ""
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)  # bold -> plain
    text = re.sub(r"`([^`]+)`", r"\1", text)      # inline code -> plain
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)  # remove fenced code blocks
    text = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", text)  # markdown links -> text
    return text.strip()

def _parse_list_from_section(content: str) -> List[str]:
    """Parses a markdown list into a list of strings, supporting -, *, +, and numbered lists."""
    if not content:
        return []

    lines = []
    buffer = ""
    for line in content.splitlines():
        stripped = line.strip()
        if re.match(r"^(\s*[-*+]|\s*\d+\.)\s+", stripped):
            if buffer:
                lines.append(buffer.strip())
                buffer = ""
            cleaned = re.sub(r"^(\s*[-*+]|\s*\d+\.)\s+", "", stripped)
            buffer = cleaned
        elif stripped == "":
            if buffer:
                lines.append(buffer.strip())
                buffer = ""
        else:
            # continuation of a multi-line list item
            buffer += " " + stripped
    if buffer:
        lines.append(buffer.strip())

    return [_clean_markdown(item) for item in lines if item]

def parse_llm_markdown(text: str) -> ParsedLLMOutput:
    """Parses the raw markdown output from the LLM into a structured ParsedLLMOutput object."""
    logger.info("Parsing LLM markdown output.")
    try:
        summary = _clean_markdown(_extract_section_content("Summary of Changes", text))
        risks_content = _extract_section_content("Potential Issues and Risks", text)
        security_content = _clean_markdown(_extract_section_content("Security Analysis", text))
        suggestions_content = _extract_section_content("Suggestions for Improvement", text)

        potential_issues_and_risks = _parse_list_from_section(risks_content)
        suggestions_for_improvement = _parse_list_from_section(suggestions_content)

        parsed_output = ParsedLLMOutput(
            summary_of_changes=summary,
            potential_issues_and_risks=potential_issues_and_risks,
            security_analysis=security_content,
            suggestions_for_improvement=suggestions_for_improvement
        )
        logger.info("Successfully parsed LLM markdown.")
        return parsed_output

    except Exception as e:
        logger.error(f"Failed to parse LLM markdown content: {e}", exc_info=True)
        return ParsedLLMOutput(
            summary_of_changes="Error: Could not parse the LLM's response.",
            security_analysis="Parsing failed. See raw output for details.",
            potential_issues_and_risks=[],
            suggestions_for_improvement=[]
        )

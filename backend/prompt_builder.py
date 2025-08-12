from pathlib import Path
from typing import List, Dict, Any
from .utils.models import Issue
from .utils.logger import get_logger

logger = get_logger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def _build_prompt_from_template(template_name: str, context: Dict[str, Any]) -> str:
    """
    A generic helper to build a prompt from a given template and context.

    Args:
        template_name: The filename of the prompt template (e.g., "summary_template.txt").
        context: A dictionary with keys matching the placeholders in the template.

    Returns:
        The formatted prompt string, or a fallback string on error.
    """
    template_path = PROMPTS_DIR / template_name
    logger.info(f"Building prompt using template: {template_path}")

    try:
        with open(template_path, "r", encoding="utf-8") as f:
            template = f.read()
    except FileNotFoundError:
        logger.error(f"Prompt template not found at {template_path}. Returning error message.")
        return f"Error: Prompt template '{template_name}' not found."

    try:
        prompt = template.format(**context)
        logger.info(f"Successfully built prompt from '{template_name}'.")
        return prompt
    except KeyError as e:
        logger.error(f"Failed to format template '{template_name}'. Missing key: {e}", exc_info=True)
        return f"Error: Prompt template '{template_name}' is missing a key: {e}"


def _format_sast_issues(issues: List[Issue]) -> str:
    """Formats a list of SAST issues into a readable string for the prompt."""
    if not issues:
        return "No SAST issues found."

    formatted = []
    for issue in issues:
        formatted.append(
            f"- **File:** `{issue.file_path}:{issue.line}`\n"
            f"  **Severity:** {issue.severity.upper()}\n"
            f"  **Description:** {issue.description}"
        )
    return "\n".join(formatted)


def build_summary_prompt(diff_hunk: str, retrieved_docs: List[str], sast_issues: List[Issue]) -> str:
    """Builds the main analysis prompt for a commit."""
    context = {
        "diff_hunk": diff_hunk,
        "retrieved_context": "\n---\n".join(retrieved_docs) if retrieved_docs else "No relevant context was found.",
        "sast_issues": _format_sast_issues(sast_issues)
    }
    return _build_prompt_from_template("summary_template.txt", context)


def build_issue_analysis_prompt(issue: Issue, vulnerable_code: str) -> str:
    """Builds a prompt to analyze a single security issue."""
    context = {
        "issue_description": issue.description,
        "file_path": f"{issue.file_path}:{issue.line}",
        "severity": issue.severity.upper(),
        "vulnerable_code": vulnerable_code
    }
    return _build_prompt_from_template("issue_template.txt", context)


def build_conflict_resolution_prompt(file_path: str, our_changes: str, their_changes: str) -> str:
    """Builds a prompt to help resolve a merge conflict."""
    context = {
        "file_path": file_path,
        "our_changes": our_changes,
        "their_changes": their_changes
    }
    return _build_prompt_from_template("conflict_template.txt", context)


def build_sast_prompt(diff_hunk: str) -> str:
    """Builds a prompt for LLM-based SAST analysis."""
    context = {
        "diff_hunk": diff_hunk
    }
    return _build_prompt_from_template("sast_template.txt", context)

import re
from .utils.logger import get_logger

logger = get_logger(__name__)

def generate_heuristic_summary(file_content: str, language: str = 'python') -> str:
    """
    Generates a simple, heuristic-based summary of a source code file.

    For Python, it extracts class and function definitions to create a
    "table of contents" view of the file. For other languages, it provides
    basic file statistics.

    Args:
        file_content: The full content of the source file as a string.
        language: The programming language of the file.

    Returns:
        A string containing the summary.
    """
    lines = file_content.splitlines()
    total_lines = len(lines)

    if language.lower() != 'python':
        logger.info(f"Generating basic stats summary for non-Python file ({language}).")
        char_count = len(file_content)
        return f"File Summary ({language}):\n- Total Lines: {total_lines}\n- Total Characters: {char_count}"

    logger.info("Generating heuristic summary for Python file.")

    # Regex to find class and function definitions (supports async).
    # This is a pragmatic regex and may not cover all edge cases perfectly.
    definition_pattern = re.compile(r"^\s*(?:async\s+)?(?:class|def)\s+([a-zA-Z_][a-zA-Z0-9_]*)")

    definitions = []
    for line in lines:
        match = definition_pattern.match(line)
        if match:
            # Add indentation to roughly represent structure
            indent_level = len(line) - len(line.lstrip(' '))
            indent_str = " " * indent_level
            definitions.append(f"{indent_str}- {line.strip()}")

    if not definitions:
        return f"This Python file has {total_lines} lines, but no top-level class or function definitions were found."

    summary_header = f"This Python file has {total_lines} lines.\n\nKey Structures Found:\n"
    summary_body = "\n".join(definitions)

    logger.info(f"Generated summary with {len(definitions)} definitions.")
    return summary_header + summary_body

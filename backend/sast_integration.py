import json
import asyncio
import re # Added this import
from typing import List
from pydantic import ValidationError
from .utils.models import Issue
from .utils.logger import get_logger
from .ollama_client import OllamaClient
from . import prompt_builder

logger = get_logger(__name__)

async def get_sast_issues(diff_hunk: str) -> List[Issue]:
    """
    Analyzes code diffs using the LLM to identify potential security vulnerabilities
    and parses them into a structured format.
    """
    logger.info("Starting LLM-based SAST issue analysis.")

    if not diff_hunk.strip():
        logger.info("No diff content provided for SAST analysis.")
        return []

    try:
        # Build the prompt for LLM-based SAST analysis
        prompt = prompt_builder.build_sast_prompt(diff_hunk=diff_hunk)

        ollama_client = OllamaClient()
        # Run the synchronous Ollama client call in a separate thread to avoid blocking the event loop
        llm_raw_output = await asyncio.to_thread(ollama_client.generate_text, prompt)

        # Extract JSON string from markdown code block
        json_match = re.search(r"```json\s*([\s\S]*?)\s*```", llm_raw_output)
        if json_match:
            json_string = json_match.group(1)
        else:
            # If no markdown block, assume the entire output is JSON
            json_string = llm_raw_output
            logger.warning("LLM output did not contain a JSON markdown block. Attempting to parse raw output.")

        # Attempt to parse the LLM's JSON output
        try:
            parsed_issues_data = json.loads(json_string)
            if not isinstance(parsed_issues_data, list):
                raise ValueError("LLM output is not a JSON array.")

            issues: List[Issue] = []
            for issue_data in parsed_issues_data:
                try:
                    issues.append(Issue(**issue_data))
                except ValidationError as e:
                    logger.warning(f"Skipping invalid issue from LLM output: {issue_data}. Error: {e}")
            
            logger.info(f"Completed LLM-based SAST issue analysis. Found {len(issues)} issues.")
            return issues

        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode LLM response as JSON: {e}. Raw output: {llm_raw_output[:500]}...")
            return []
        except ValueError as e:
            logger.error(f"LLM response parsing error: {e}. Raw output: {llm_raw_output[:500]}...")
            return []

    except Exception as e:
        logger.error(f"An unexpected error occurred during LLM-based SAST analysis: {e}", exc_info=True)
        return []

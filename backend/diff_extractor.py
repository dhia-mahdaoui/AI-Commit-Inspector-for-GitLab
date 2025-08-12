import ast
import re
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

from .utils.logger import get_logger
from . import config

logger = get_logger(__name__)

class ExtractedChunk(BaseModel):
    """
    Represents a structured chunk of code extracted from a diff.
    This chunk is the primary unit for indexing and analysis.
    """
    file_path: str
    chunk_type: str = Field(..., description="The type of code chunk, e.g., 'function', 'class', or 'context_hunk'.")
    content: str = Field(..., description="The full source code of the chunk (e.g., the entire function).")
    diff_hunk: str = Field(..., description="The raw diff hunk that overlaps with this chunk.")
    start_line: int
    end_line: int
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadata like function/class name.")

HUNK_HEADER_RE = re.compile(r"^@@ \-(\d+),(\d+) \+(\d+),(\d+) @@.*$")

def _extract_python_chunks(file_path: str, diff_content: str, new_file_content: str) -> List[ExtractedChunk]:
    """Extracts chunks from Python files using AST parsing."""
    try:
        root = ast.parse(new_file_content)
    except SyntaxError as e:
        logger.warning(f"Could not parse AST for '{file_path}': {e}. Cannot perform AST-based chunking.")
        return []

    extracted_chunks = []
    processed_node_names = set()

    diff_lines = diff_content.splitlines()
    hunk_boundaries = [i for i, line in enumerate(diff_lines) if HUNK_HEADER_RE.match(line)]
    hunk_boundaries.append(len(diff_lines))

    for i in range(len(hunk_boundaries) - 1):
        hunk_header_line_idx = hunk_boundaries[i]
        hunk_header = diff_lines[hunk_header_line_idx]
        match = HUNK_HEADER_RE.match(hunk_header)
        if not match:
            continue

        new_start_line = int(match.group(3))
        hunk_content = "\n".join(diff_lines[hunk_header_line_idx:hunk_boundaries[i+1]])

        # Find the innermost FunctionDef or ClassDef node containing the start of the hunk.
        # Since ast.walk is depth-first, the last node found will be the innermost.
        enclosing_node = None
        for node in ast.walk(root):
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                # Ensure node has line number info, which it should for these types.
                if hasattr(node, 'end_lineno') and node.lineno <= new_start_line <= node.end_lineno:
                    enclosing_node = node

        if enclosing_node:
            node_name = getattr(enclosing_node, 'name', 'unknown')
            unique_node_id = f"{file_path}::{node_name}"

            if unique_node_id not in processed_node_names:
                processed_node_names.add(unique_node_id)

                chunk_type = "function" if isinstance(enclosing_node, ast.FunctionDef) else "class"

                try:
                    # ast.get_source_segment requires Python 3.8+
                    source_segment = ast.get_source_segment(new_file_content, enclosing_node)
                except Exception:
                    # Fallback for any issues with get_source_segment
                    lines = new_file_content.splitlines()
                    source_segment = "\n".join(lines[enclosing_node.lineno - 1:enclosing_node.end_lineno])

                chunk = ExtractedChunk(
                    file_path=file_path,
                    chunk_type=chunk_type,
                    content=source_segment,
                    diff_hunk=hunk_content,
                    start_line=enclosing_node.lineno,
                    end_line=enclosing_node.end_lineno,
                    metadata={"name": enclosing_node.name}
                )
                extracted_chunks.append(chunk)

    return extracted_chunks

def _extract_context_hunks(file_path: str, diff_content: str) -> List[ExtractedChunk]:
    """Fallback extractor for non-Python files or files with syntax errors."""
    extracted_chunks = []
    diff_lines = diff_content.splitlines()
    hunk_boundaries = [i for i, line in enumerate(diff_lines) if HUNK_HEADER_RE.match(line)]
    hunk_boundaries.append(len(diff_lines))

    for i in range(len(hunk_boundaries) - 1):
        hunk_header_line_idx = hunk_boundaries[i]
        hunk_header = diff_lines[hunk_header_line_idx]
        match = HUNK_HEADER_RE.match(hunk_header)
        if not match:
            continue

        start_line = int(match.group(3))
        num_lines = int(match.group(4))
        hunk_content = "\n".join(diff_lines[hunk_header_line_idx:hunk_boundaries[i+1]])

        chunk = ExtractedChunk(
            file_path=file_path,
            chunk_type='context_hunk',
            content=hunk_content,  # For simple hunks, content is the hunk itself
            diff_hunk=hunk_content,
            start_line=start_line,
            end_line=start_line + num_lines -1,
            metadata={"description": "Raw diff hunk with context."}
        )
        extracted_chunks.append(chunk)

    return extracted_chunks

def extract_chunks(file_path: str, diff_content: str, new_file_content: str) -> List[ExtractedChunk]:
    """
    Extracts structured chunks from a file's diff and content.
    It attempts AST-based extraction for Python files and falls back to hunk-based
    extraction for other file types or on error.
    """
    if file_path.endswith(".py"):
        chunks = _extract_python_chunks(file_path, diff_content, new_file_content)
        if chunks:
            logger.info(f"Extracted {len(chunks)} AST-based chunks from '{file_path}'.")
            return chunks

        logger.warning(f"AST-based extraction yielded no chunks for '{file_path}'. Falling back to context hunks.")

    # Fallback for non-Python files or Python files where AST parsing failed/found nothing
    hunk_chunks = _extract_context_hunks(file_path, diff_content)
    logger.info(f"Extracted {len(hunk_chunks)} context hunk chunks from '{file_path}'.")
    return hunk_chunks


def chunk_python_file(file_path: str, file_content: str) -> List[Dict[str, Any]]:
    """
    Chunks a Python file into a list of functions and classes using AST parsing.
    This is used for initial repository indexing.
    """
    chunks = []
    try:
        root = ast.parse(file_content)
        for node in ast.walk(root):
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                # Ensure the node has a name and line numbers
                if not hasattr(node, 'name') or not hasattr(node, 'lineno') or not hasattr(node, 'end_lineno'):
                    continue

                source_segment = ast.get_source_segment(file_content, node)
                if source_segment:
                    chunks.append({
                        "content": source_segment,
                        "metadata": {
                            "file_path": file_path,
                            "type": "function" if isinstance(node, ast.FunctionDef) else "class",
                            "name": node.name,
                            "start_line": node.lineno,
                            "end_line": node.end_lineno,
                        }
                    })
    except SyntaxError as e:
        logger.warning(f"Could not parse AST for '{file_path}' during chunking: {e}")
    except Exception as e:
        logger.error(f"Failed to chunk Python file '{file_path}': {e}", exc_info=True)

    logger.info(f"Chunked '{file_path}' into {len(chunks)} AST-based chunks.")
    return chunks

import os
import argparse
import sys

# This is a script, so we need to adjust the path to import from the backend package
# This assumes the script is run from the project root, e.g., python -m backend.embeddings.index_builder .
sys.path.append(os.getcwd())

from backend import diff_extractor
from backend import retriever
from backend.utils.logger import get_logger
from backend import config

logger = get_logger(__name__)

def index_repository(repo_path: str):
    """
    Scans a repository, chunks Python files using AST, and adds them to the vector index.
    """
    logger.info(f"Starting to index repository at: {repo_path}")

    if not os.path.isdir(repo_path):
        logger.error(f"Provided path is not a valid directory: {repo_path}")
        return

    for root, dirs, files in os.walk(repo_path):
        # Exclude common non-code directories
        dirs[:] = [d for d in dirs if d not in ['.git', '__pycache__', 'node_modules', 'dist', 'build']]

        for file in files:
            file_path = os.path.join(root, file)

            # Filter based on exclusion patterns from config
            if any(pattern in file_path for pattern in config.INDEX_EXCLUDE_PATTERNS):
                logger.debug(f"Skipping file due to exclusion pattern: {file_path}")
                continue

            if file.endswith(".py"):
                logger.info(f"Processing Python file: {file_path}")
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()

                    if not content.strip():
                        logger.debug(f"Skipping empty file: {file_path}")
                        continue

                    chunks = diff_extractor.chunk_python_file(file_path, content)

                    if chunks:
                        documents = [chunk['content'] for chunk in chunks]
                        metadatas = [chunk['metadata'] for chunk in chunks]
                        # Create unique IDs for each chunk to make them addressable
                        ids = [f"{meta['file_path']}::{meta['name']}" for meta in metadatas]

                        retriever.add_documents_to_index(documents, metadatas, ids)
                except Exception as e:
                    logger.error(f"Failed to process or index file {file_path}: {e}", exc_info=True)
            else:
                logger.debug(f"Skipping non-Python file: {file_path}")

    logger.info("Repository indexing complete.")

if __name__ == "__main__":
    # This allows the script to be run from the command line.
    # Example: python -m backend.embeddings.index_builder /path/to/your/repo
    parser = argparse.ArgumentParser(description="Build a vector index for a code repository.")
    parser.add_argument("repo_path", type=str, help="The local file path to the repository to be indexed.")
    args = parser.parse_args()

    index_repository(args.repo_path)

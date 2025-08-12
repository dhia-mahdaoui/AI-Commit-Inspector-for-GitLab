from dotenv import load_dotenv; load_dotenv()
import os

# GitLab Configuration
GITLAB_URL = os.getenv("GITLAB_URL")
GITLAB_PRIVATE_TOKEN = os.getenv("GITLAB_PRIVATE_TOKEN")
GITLAB_WEBHOOK_SECRET = os.getenv("GITLAB_WEBHOOK_SECRET")

# Ollama Configuration
OLLAMA_API_URL = os.getenv("OLLAMA_API_URL")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gpt-oss:20b")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")

# Vector Database (Chroma) and RAG Configuration
VECTOR_DB_PATH = os.getenv("VECTOR_DB_PATH", "./chroma_db")
VECTOR_DB_COLLECTION = "code_embeddings"
RETRIEVER_TOP_K = 5
CHUNK_SIZE = 1000  # Character size for text chunking
CHUNK_OVERLAP = 200  # Character overlap for text chunking
INDEX_EXCLUDE_PATTERNS = [
    "tests/",
    "test/",
    "docs/",
    "__init__.py",
    ".md",
    ".txt",
    "test_",
    "_test.py"
]


# Diff and Context Configuration
DIFF_CONTEXT_LINES = 3

# SAST (Snyk) Configuration
# Assumes 'snyk' is in the system PATH after global installation.
SNYK_CLI_PATH = "snyk"
SNYK_ORG = os.getenv("SNYK_ORG") # Optional: Your Snyk organization slug

# Project settings
# This resolves to the project's root directory.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

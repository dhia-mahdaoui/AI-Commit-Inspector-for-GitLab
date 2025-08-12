from typing import List
from ..ollama_client import OllamaClient
from .. import config
from ..utils.logger import get_logger

logger = get_logger(__name__)

class Embedder:
    """
    A wrapper class for the embedding model client.
    This abstracts the source of embeddings (e.g., Ollama, SentenceTransformers)
    and provides a consistent interface for the application.
    """
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Embedder, cls).__new__(cls)
            try:
                # Initialize the client that will be used for embeddings.
                cls._instance.client = OllamaClient()
                cls._instance.model = config.OLLAMA_EMBED_MODEL
                logger.info(f"Embedder singleton initialized with Ollama client and model: {cls._instance.model}")
            except Exception as e:
                logger.error(f"Failed to initialize Embedder's OllamaClient: {e}", exc_info=True)
                # This makes the embedder non-functional.
                cls._instance.client = None
        return cls._instance

    def get_embeddings(self, documents: List[str]) -> List[List[float]]:
        """
        Generates and returns embeddings for a list of documents.

        :param documents: A list of strings to be embedded.
        :return: A list of embeddings, where each embedding is a list of floats.
        """
        if not self.client:
            logger.error("Embedder client is not available. Cannot generate embeddings.")
            return []

        if not documents:
            logger.debug("No documents provided to embed.")
            return []

        logger.info(f"Requesting embeddings for {len(documents)} documents.")
        embeddings = self.client.generate_embeddings_batch(texts=documents, model=self.model)
        return embeddings

def get_embeddings(documents: List[str]) -> List[List[float]]:
    """
    A convenience function to get embeddings using the singleton embedder instance.
    This is the primary function that should be used by other modules.
    """
    embedder = Embedder()
    return embedder.get_embeddings(documents)

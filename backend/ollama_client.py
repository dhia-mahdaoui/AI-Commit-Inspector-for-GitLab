import ollama
from tenacity import retry, stop_after_attempt, wait_exponential, RetryError
from typing import List, Dict, Any

from . import config
from .utils.logger import get_logger

logger = get_logger(__name__)

class OllamaClient:
    """
    A client for interacting with the Ollama API, featuring retry logic for robustness.
    """
    def __init__(self, host: str = config.OLLAMA_API_URL):
        """
        Initializes the Ollama client.
        :param host: The URL of the Ollama API host.
        """
        try:
            self.client = ollama.Client(host=host)
            # A simple check to see if the client can connect to the server
            self.client.list()
            logger.info(f"Ollama client initialized and connected to host: {host}")
        except Exception as e:
            logger.error(f"Failed to connect to Ollama at {host}. Please ensure Ollama is running. Error: {e}")
            # Depending on the application's needs, you might want to raise the exception
            # or handle it in a way that allows the app to start but with limited functionality.
            raise

    @retry(
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(3),
        before_sleep=lambda retry_state: logger.warning(
            f"Retrying Ollama chat request, attempt {retry_state.attempt_number}..."
        )
    )
    def generate_text(self, prompt: str, model: str = config.OLLAMA_MODEL) -> str:
        """
        Generates text using the specified Ollama model with retry logic.
        """
        logger.info(f"Generating text with model '{model}'. Prompt length: {len(prompt)} chars.")
        try:
            response = self.client.chat(
                model=model,
                messages=[{'role': 'user', 'content': prompt}],
                options={
                    'num_predict': 4096,  # Set a higher token limit for the response
                    'temperature': 0.5   # Adjust temperature for more detailed output
                }
            )
            content = response['message']['content']
            logger.info("Successfully generated text from Ollama.")
            return content
        except Exception as e:
            logger.error(f"An error occurred during Ollama text generation: {e}", exc_info=True)
            raise

    @retry(
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(3),
        before_sleep=lambda retry_state: logger.warning(
            f"Retrying Ollama embedding request, attempt {retry_state.attempt_number}..."
        )
    )
    def generate_embedding(self, text: str, model: str = config.OLLAMA_EMBED_MODEL) -> List[float]:
        """
        Generates an embedding for a single piece of text.
        """
        logger.debug(f"Generating embedding for text with model '{model}'.")
        try:
            response = self.client.embeddings(model=model, prompt=text)
            return response['embedding']
        except Exception as e:
            logger.error(f"An error occurred during Ollama embedding generation: {e}", exc_info=True)
            raise

    @retry(
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(3),
        before_sleep=lambda retry_state: logger.warning(
            f"Retrying Ollama batch embedding request, attempt {retry_state.attempt_number}..."
        )
    )
    def generate_embeddings_batch(self, texts: List[str], model: str = config.OLLAMA_EMBED_MODEL) -> List[List[float]]:
        """
        Generates embeddings for a batch of texts using a single API call if supported,
        or by iterating if not.
        """
        if not texts:
            return []

        logger.info(f"Generating embeddings for a batch of {len(texts)} documents with model '{model}'.")
        try:
            # Ollama's embeddings endpoint can take a list of prompts for batch processing
            all_embeddings = []
            for text in texts:
                response = self.client.embeddings(model=model, prompt=text)
                all_embeddings.append(response['embedding'])
            logger.info(f"Successfully generated embeddings for {len(all_embeddings)} documents in batch.")
            return all_embeddings
        except Exception as e:
            logger.error(f"An error occurred during Ollama batch embedding generation: {e}", exc_info=True)
            raise

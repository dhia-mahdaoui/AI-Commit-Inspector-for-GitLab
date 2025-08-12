import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from typing import List, Optional, Dict, Any

from . import config
from .utils.logger import get_logger
from .embeddings import embedder

logger = get_logger(__name__)

class OllamaEmbeddingFunction(EmbeddingFunction):
    """
    A custom embedding function for ChromaDB that uses our application's
    Ollama-based embedder.
    """
    def __call__(self, texts: Documents) -> Embeddings:
        return embedder.get_embeddings(texts)

def _recursive_text_splitter(text: str, chunk_size: int, chunk_overlap: int) -> List[str]:
    """A simple recursive text splitter."""
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - chunk_overlap
    return chunks

class Retriever:
    """
    Manages interactions with the Chroma vector database. Implements a
    multi-vector retriever with a parent document store.
    """
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Retriever, cls).__new__(cls)
            try:
                logger.info(f"Initializing ChromaDB persistent client at path: {config.VECTOR_DB_PATH}")
                cls._instance.client = chromadb.PersistentClient(path=config.VECTOR_DB_PATH)

                embedding_function = OllamaEmbeddingFunction()
                logger.info(f"Loading or creating ChromaDB collection: '{config.VECTOR_DB_COLLECTION}'")
                cls._instance.collection = cls._instance.client.get_or_create_collection(
                    name=config.VECTOR_DB_COLLECTION,
                    embedding_function=embedding_function,
                )

                # Simple in-memory store for parent documents
                cls._instance.doc_store = {}
                logger.info("Retriever singleton initialized successfully.")
            except Exception as e:
                logger.error(f"Failed to initialize Retriever and connect to ChromaDB: {e}", exc_info=True)
                cls._instance.client = None
                cls._instance.collection = None
        return cls._instance

    def add_documents(self, documents: List[str], metadatas: List[Dict[str, Any]], ids: List[str]):
        """
        Adds documents to the index. It filters out excluded files, splits large
        documents into smaller chunks for embedding, and stores the original
        full documents for parent-document retrieval.
        """
        if not self.collection:
            logger.error("ChromaDB collection is not available. Cannot add documents.")
            return

        # 1. Filter documents based on exclusion patterns in metadata
        filtered_docs, filtered_metadatas, filtered_ids = [], [], []
        for doc, meta, doc_id in zip(documents, metadatas, ids):
            file_path = meta.get("file_path", "")
            if any(pattern in file_path for pattern in config.INDEX_EXCLUDE_PATTERNS):
                logger.debug(f"Skipping document '{file_path}' due to exclusion pattern.")
                continue
            filtered_docs.append(doc)
            filtered_metadatas.append(meta)
            filtered_ids.append(doc_id)

        if not filtered_docs:
            logger.info("No documents to add after filtering.")
            return

        # 2. Store parent documents and prepare sub-chunks for ChromaDB
        child_docs, child_metadatas, child_ids = [], [], []
        for doc, meta, doc_id in zip(filtered_docs, filtered_metadatas, filtered_ids):
            self.doc_store[doc_id] = doc

            sub_chunks = _recursive_text_splitter(doc, config.CHUNK_SIZE, config.CHUNK_OVERLAP)
            for i, chunk in enumerate(sub_chunks):
                child_id = f"{doc_id}_{i}"
                child_docs.append(chunk)
                child_meta = meta.copy()
                child_meta["parent_id"] = doc_id
                child_metadatas.append(child_meta)
                child_ids.append(child_id)

        # 3. Add the child chunks to the vector store
        if child_docs:
            try:
                self.collection.add(documents=child_docs, metadatas=child_metadatas, ids=child_ids)
                logger.info(f"Successfully added/updated {len(child_docs)} child chunks to collection '{self.collection.name}'.")
            except Exception as e:
                logger.error(f"Failed to add documents to ChromaDB: {e}", exc_info=True)

    def query(self, query_text: str, n_results: int = config.RETRIEVER_TOP_K) -> List[str]:
        """
        Queries for relevant sub-chunks and returns their full parent documents.
        """
        if not self.collection:
            logger.error("ChromaDB collection is not available. Cannot query.")
            return []

        try:
            # 1. Query ChromaDB to get the most relevant sub-chunks
            results = self.collection.query(query_texts=[query_text], n_results=n_results)

            # 2. Retrieve the parent documents using the metadata
            parent_ids = set()
            if results and results['metadatas'] and results['metadatas'][0]:
                for metadata in results['metadatas'][0]:
                    if 'parent_id' in metadata:
                        parent_ids.add(metadata['parent_id'])

            # 3. Fetch the full documents from the document store
            parent_docs = [self.doc_store[pid] for pid in parent_ids if pid in self.doc_store]
            logger.info(f"Query returned {len(parent_docs)} unique parent documents.")
            return parent_docs

        except Exception as e:
            logger.error(f"Failed to query ChromaDB: {e}", exc_info=True)
            return []

# Convenience functions remain for easy access from other modules
def add_documents_to_index(documents: List[str], metadatas: List[Dict[str, Any]], ids: List[str]):
    retriever = Retriever()
    retriever.add_documents(documents, metadatas, ids)

def query_index(query_text: str, n_results: int = config.RETRIEVER_TOP_K) -> List[str]:
    retriever = Retriever()
    return retriever.query(query_text, n_results)

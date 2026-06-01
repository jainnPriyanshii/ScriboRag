import numpy as np
from typing import List
from sentence_transformers import SentenceTransformer
from app.config import settings
from app.utils.logger import logger

class EmbeddingService:
    """Handles text embedding generation using SentenceTransformers locally."""
    
    def __init__(self, model_name: str = settings.EMBEDDING_MODEL_NAME):
        self.model_name = model_name
        self.model = None
        
    def load_model(self) -> None:
        """Lazily loads the model to avoid blocking initial startup if needed."""
        if self.model is None:
            try:
                logger.info(f"Loading local embedding model: {self.model_name}...")
                # This will load locally. On Windows, HuggingFace downloads to C:\Users\DeLL\.cache\huggingface\hub
                self.model = SentenceTransformer(self.model_name)
                # Verify get_embedding_dimension
                dim = self.model.get_sentence_embedding_dimension()
                logger.info(f"Embedding model loaded successfully. Dimension: {dim}")
            except Exception as e:
                logger.error(f"Failed to load embedding model {self.model_name}: {e}")
                raise e

    def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generates list of embeddings (lists of floats) for a list of texts."""
        if self.model is None:
            self.load_model()
        
        try:
            logger.info(f"Generating embeddings for {len(texts)} chunks...")
            embeddings = self.model.encode(texts, show_progress_bar=False)
            logger.info(f"Generated embeddings of shape {embeddings.shape}")
            return embeddings.tolist()
        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            raise e

    def get_query_embedding(self, query: str) -> List[float]:
        """Generates embedding for a single query string."""
        if self.model is None:
            self.load_model()
        try:
            embedding = self.model.encode(query, show_progress_bar=False)
            return embedding.tolist()
        except Exception as e:
            logger.error(f"Error generating query embedding: {e}")
            raise e

# Instantiate as a singleton
embedding_service = EmbeddingService()

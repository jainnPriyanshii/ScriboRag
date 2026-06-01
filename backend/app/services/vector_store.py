import os
import chromadb
from typing import List, Dict, Any, Optional
from app.config import settings
from app.utils.logger import logger

class VectorStoreService:
    """Manages ChromaDB collections, chunk insertion, similarity search, and deletion."""
    
    def __init__(self):
        self.client = None
        self.collection = None
        
    def initialize_store(self) -> None:
        """Initializes the persistent ChromaDB client and gets/creates the collection."""
        if self.client is None:
            try:
                logger.info(f"Initializing ChromaDB persistent client at: {settings.CHROMA_DB_DIR}")
                self.client = chromadb.PersistentClient(path=settings.CHROMA_DB_DIR)
                
                # Create or get collection
                self.collection = self.client.get_or_create_collection(
                    name=settings.COLLECTION_NAME,
                    metadata={"description": "Indexed PDF documents and metadata for QA RAG app"}
                )
                logger.info(f"ChromaDB collection '{settings.COLLECTION_NAME}' ready. Current count: {self.collection.count()}")
            except Exception as e:
                logger.error(f"Error initializing vector store: {e}")
                raise e

    def get_collection(self):
        if self.collection is None:
            self.initialize_store()
        return self.collection

    def add_chunks(
        self,
        chunk_texts: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]],
        ids: List[str]
    ) -> None:
        """Adds text chunks with embeddings and metadata to ChromaDB."""
        collection = self.get_collection()
        try:
            logger.info(f"Adding {len(chunk_texts)} chunks to ChromaDB...")
            collection.add(
                ids=ids,
                embeddings=embeddings,
                metadatas=metadatas,
                documents=chunk_texts
            )
            logger.info(f"Successfully added {len(chunk_texts)} chunks to ChromaDB. New total: {collection.count()}")
        except Exception as e:
            logger.error(f"Error adding chunks to vector store: {e}")
            raise e

    def is_file_hash_exists(self, file_hash: str) -> bool:
        """Checks if a PDF with the given SHA-256 hash is already in the database."""
        collection = self.get_collection()
        try:
            # Query collection metadatas for this file hash
            results = collection.get(
                where={"file_hash": file_hash},
                limit=1,
                include=["metadatas"]
            )
            return len(results.get("ids", [])) > 0
        except Exception as e:
            logger.error(f"Error checking file hash existence: {e}")
            return False

    def list_unique_documents(self) -> List[Dict[str, Any]]:
        """Lists unique ingested documents with their metadata by parsing the DB."""
        collection = self.get_collection()
        try:
            # Fetch all metadatas (fast operation without content/embeddings)
            results = collection.get(include=["metadatas"])
            metadatas = results.get("metadatas", [])
            
            docs_dict = {}
            for meta in metadatas:
                doc_id = meta.get("document_id")
                if not doc_id:
                    continue
                
                if doc_id not in docs_dict:
                    docs_dict[doc_id] = {
                        "document_id": doc_id,
                        "filename": meta.get("filename"),
                        "upload_timestamp": meta.get("upload_timestamp"),
                        "file_hash": meta.get("file_hash"),
                        "chunk_count": 0
                    }
                docs_dict[doc_id]["chunk_count"] += 1
                
            return list(docs_dict.values())
        except Exception as e:
            logger.error(f"Error listing unique documents: {e}")
            return []

    def delete_document(self, document_id: str) -> bool:
        """Deletes all chunks associated with a specific document_id."""
        collection = self.get_collection()
        try:
            logger.info(f"Deleting document with ID: {document_id}")
            # Delete from collection where document_id matches
            collection.delete(where={"document_id": document_id})
            logger.info(f"Deletion complete. New count: {collection.count()}")
            return True
        except Exception as e:
            logger.error(f"Error deleting document {document_id}: {e}")
            return False

    def query_similarity(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        document_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Queries the vector database for similar chunks, with optional document_id filtering."""
        collection = self.get_collection()
        try:
            where_clause = None
            if document_id:
                where_clause = {"document_id": document_id}
                
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=where_clause,
                include=["documents", "metadatas", "distances"]
            )
            
            # Format results
            formatted_chunks = []
            if results["documents"] and results["documents"][0]:
                for i in range(len(results["documents"][0])):
                    formatted_chunks.append({
                        "text": results["documents"][0][i],
                        "metadata": results["metadatas"][0][i],
                        "distance": results["distances"][0][i]
                    })
                    
            logger.info(f"Query returned {len(formatted_chunks)} similar chunks.")
            return formatted_chunks
        except Exception as e:
            logger.error(f"Error querying similarity: {e}")
            raise e

    def get_total_chunks(self) -> int:
        """Returns the total number of chunks across all documents."""
        try:
            collection = self.get_collection()
            return collection.count()
        except Exception as e:
            logger.error(f"Error getting total chunks: {e}")
            return 0

# Instantiate as singleton
vector_store_service = VectorStoreService()

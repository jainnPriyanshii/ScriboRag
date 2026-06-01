import hashlib
import os
import uuid
from datetime import datetime
from typing import List, Dict, Any, Tuple
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.config import settings
from app.utils.logger import logger

class DocumentService:
    """Handles PDF file parsing, chunking, and duplicate verification via file hashes."""
    
    @staticmethod
    def calculate_sha256(file_bytes: bytes) -> str:
        """Calculates the SHA-256 hash of file bytes to uniquely identify the document content."""
        sha256_hash = hashlib.sha256()
        sha256_hash.update(file_bytes)
        return sha256_hash.hexdigest()

    @staticmethod
    def load_pdf_pages(file_path: str) -> List[Any]:
        """Loads a PDF and returns page documents containing content and page metadatas."""
        try:
            logger.info(f"Loading PDF pages from file: {file_path}")
            loader = PyPDFLoader(file_path)
            pages = loader.load()
            logger.info(f"Loaded {len(pages)} pages from PDF.")
            return pages
        except Exception as e:
            logger.error(f"Error loading PDF file: {e}")
            raise e

    @staticmethod
    def chunk_documents(
        pages: List[Any],
        document_id: str,
        filename: str,
        file_hash: str,
        chunk_size: int = settings.CHUNK_SIZE,
        chunk_overlap: int = settings.CHUNK_OVERLAP
    ) -> Tuple[List[str], List[Dict[str, Any]], List[str]]:
        """Splits page documents into chunks and returns texts, metadatas, and generated IDs."""
        try:
            logger.info(f"Splitting {len(pages)} pages using RecursiveCharacterTextSplitter (size={chunk_size}, overlap={chunk_overlap})...")
            
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                length_function=len,
                separators=["\n\n", "\n", " ", ""]
            )
            
            # Split the loaded pages
            split_docs = text_splitter.split_documents(pages)
            logger.info(f"Split completed. Created {len(split_docs)} text chunks.")
            
            chunk_texts = []
            metadatas = []
            ids = []
            
            upload_time = datetime.utcnow().isoformat() + "Z"
            
            for idx, doc in enumerate(split_docs):
                # Retrieve standard metadata fields from PyPDFLoader
                # page is 0-indexed in langchain, let's store page_number as 1-indexed for citation readability
                raw_page = doc.metadata.get("page", 0)
                page_num = raw_page + 1
                
                chunk_texts.append(doc.page_content)
                
                # Construct metadata payload matching requirements
                metadata = {
                    "document_id": document_id,
                    "filename": filename,
                    "page_number": page_num,
                    "chunk_index": idx,
                    "upload_timestamp": upload_time,
                    "file_hash": file_hash
                }
                metadatas.append(metadata)
                
                # Generate unique ID for ChromaDB
                chunk_uuid = f"chunk_{document_id}_{idx}"
                ids.append(chunk_uuid)
                
            return chunk_texts, metadatas, ids
            
        except Exception as e:
            logger.error(f"Error chunking documents: {e}")
            raise e

# Instantiate as singleton
document_service = DocumentService()

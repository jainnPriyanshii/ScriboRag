import os
import shutil
from typing import List
from fastapi import APIRouter, File, UploadFile, HTTPException, status
from app.config import settings
from app.utils.logger import logger
from app.services.document_service import document_service
from app.services.embedding_service import embedding_service
from app.services.vector_store import vector_store_service
import uuid

router = APIRouter(prefix="/api/documents", tags=["documents"])

@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile = File(...)):
    """Uploads a PDF, hashes it, splits it, embeds chunks, and indexes in ChromaDB."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported."
        )

    # 1. Read file bytes to calculate hash and verify duplicate uploads
    try:
        file_bytes = await file.read()
        file_hash = document_service.calculate_sha256(file_bytes)
    except Exception as e:
        logger.error(f"Failed to read upload file bytes: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to read uploaded file."
        )

    # Reset file read position for saving later
    await file.seek(0)

    # 2. Check if hash exists in vector store
    if vector_store_service.is_file_hash_exists(file_hash):
        logger.warning(f"File upload rejected: Duplicate hash found for file '{file.filename}'")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This document has already been uploaded."
        )

    # 3. Generate UUIDs and paths
    document_id = str(uuid.uuid4())
    temp_filename = f"{document_id}.pdf"
    temp_filepath = os.path.join(settings.UPLOAD_DIR, temp_filename)

    try:
        # Save uploaded file
        with open(temp_filepath, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        logger.info(f"File saved temporarily to {temp_filepath}")

        # 4. Load pages using PyPDFLoader
        pages = document_service.load_pdf_pages(temp_filepath)
        
        if not pages:
            # Clean up empty file
            if os.path.exists(temp_filepath):
                os.remove(temp_filepath)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PDF appears to be empty or un-extractable."
            )

        # 5. Chunk text content
        chunk_texts, metadatas, ids = document_service.chunk_documents(
            pages=pages,
            document_id=document_id,
            filename=file.filename,
            file_hash=file_hash
        )

        # 6. Generate embeddings for all chunks
        embeddings = embedding_service.get_embeddings(chunk_texts)

        # 7. Index in ChromaDB
        vector_store_service.add_chunks(
            chunk_texts=chunk_texts,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids
        )

        # Return metadata summary
        return {
            "document_id": document_id,
            "filename": file.filename,
            "file_hash": file_hash,
            "chunk_count": len(chunk_texts),
            "status": "success",
            "message": f"Successfully processed and indexed {file.filename} into {len(chunk_texts)} chunks."
        }

    except HTTPException as he:
        # Re-raise HTTP exceptions
        raise he
    except Exception as e:
        # Clean up temp file on failure
        if os.path.exists(temp_filepath):
            os.remove(temp_filepath)
        logger.error(f"Error during document ingestion: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred during document ingestion: {str(e)}"
        )

@router.get("")
def list_documents():
    """Lists all unique uploaded documents."""
    try:
        documents = vector_store_service.list_unique_documents()
        return documents
    except Exception as e:
        logger.error(f"Failed to list documents: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list documents."
        )

@router.delete("/{document_id}")
def delete_document(document_id: str):
    """Deletes a document from vector store and removes its saved file."""
    try:
        # Verify the file exists under uploads and delete it
        pdf_file = os.path.join(settings.UPLOAD_DIR, f"{document_id}.pdf")
        if os.path.exists(pdf_file):
            os.remove(pdf_file)
            logger.info(f"Removed document file: {pdf_file}")
            
        success = vector_store_service.delete_document(document_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found or delete failed."
            )
            
        return {
            "document_id": document_id,
            "status": "success",
            "message": "Document successfully deleted."
        }
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(f"Failed to delete document {document_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete document."
        )

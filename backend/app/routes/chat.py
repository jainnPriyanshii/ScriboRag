import time
import json
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from app.utils.logger import logger
from app.services.embedding_service import embedding_service
from app.services.vector_store import vector_store_service
from app.services.llm_service import llm_service
from app.services.metrics_service import metrics_service

router = APIRouter(prefix="/api/chat", tags=["chat"])

class QueryRequest(BaseModel):
    question: str
    document_id: Optional[str] = None
    stream: bool = True

class QueryResponse(BaseModel):
    answer: str
    sources: List[Dict[str, Any]]
    retrieved_chunks: int
    retrieval_time_ms: int
    generation_time_ms: int

@router.post("/ask")
def ask_question(request: QueryRequest):
    """Processes user questions, queries ChromaDB, and returns answer (streaming or JSON)."""
    if not request.question.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question cannot be empty."
        )

    if request.stream:
        # Return Streaming Response with Server-Sent Events (SSE)
        return StreamingResponse(
            event_generator(request.question, request.document_id),
            media_type="text/event-stream"
        )
    else:
        # Non-streaming JSON response
        try:
            start_retrieval = time.time()
            query_embedding = embedding_service.get_query_embedding(request.question)
            chunks = vector_store_service.query_similarity(
                query_embedding, 
                top_k=5, 
                document_id=request.document_id
            )
            retrieval_time_ms = int((time.time() - start_retrieval) * 1000)

            # Build sources list
            sources = []
            seen_sources = set()
            for chunk in chunks:
                meta = chunk["metadata"]
                source_key = (meta.get("document_id"), meta.get("filename"), meta.get("page_number"))
                if source_key not in seen_sources:
                    seen_sources.add(source_key)
                    sources.append({
                        "document_id": meta.get("document_id"),
                        "filename": meta.get("filename"),
                        "page_number": meta.get("page_number")
                    })

            prompt = llm_service.build_rag_prompt(request.question, chunks)
            
            start_generation = time.time()
            # Consume stream to assemble full text
            answer_parts = []
            for token in llm_service.generate_response_stream(prompt):
                answer_parts.append(token)
            answer = "".join(answer_parts)
            generation_time_ms = int((time.time() - start_generation) * 1000)

            total_time_ms = retrieval_time_ms + generation_time_ms
            metrics_service.record_query(total_time_ms)

            return QueryResponse(
                answer=answer,
                sources=sources,
                retrieved_chunks=len(chunks),
                retrieval_time_ms=retrieval_time_ms,
                generation_time_ms=generation_time_ms
            )

        except Exception as e:
            logger.error(f"Error in chat QA: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"An error occurred: {str(e)}"
            )

def event_generator(question: str, document_id: Optional[str]):
    """Generates Server-Sent Events for real-time answer streaming and diagnostics."""
    try:
        # 1. Retrieval
        start_retrieval = time.time()
        query_embedding = embedding_service.get_query_embedding(question)
        chunks = vector_store_service.query_similarity(
            query_embedding, 
            top_k=5, 
            document_id=document_id
        )
        retrieval_time_ms = int((time.time() - start_retrieval) * 1000)

        # 2. Extract sources
        sources = []
        seen_sources = set()
        for chunk in chunks:
            meta = chunk["metadata"]
            source_key = (meta.get("document_id"), meta.get("filename"), meta.get("page_number"))
            if source_key not in seen_sources:
                seen_sources.add(source_key)
                sources.append({
                    "document_id": meta.get("document_id"),
                    "filename": meta.get("filename"),
                    "page_number": meta.get("page_number")
                })

        # Yield metadata first
        metadata_payload = {
            "retrieved_chunks": len(chunks),
            "retrieval_time_ms": retrieval_time_ms,
            "sources": sources
        }
        yield f"event: metadata\ndata: {json.dumps(metadata_payload)}\n\n"

        # 3. LLM Generation
        prompt = llm_service.build_rag_prompt(question, chunks)
        
        start_generation = time.time()
        for token in llm_service.generate_response_stream(prompt):
            token_payload = {"token": token}
            yield f"event: token\ndata: {json.dumps(token_payload)}\n\n"

        generation_time_ms = int((time.time() - start_generation) * 1000)
        total_time_ms = retrieval_time_ms + generation_time_ms
        
        # Record query metrics
        metrics_service.record_query(total_time_ms)

        # Yield final diagnostics
        done_payload = {
            "generation_time_ms": generation_time_ms,
            "total_time_ms": total_time_ms
        }
        yield f"event: done\ndata: {json.dumps(done_payload)}\n\n"

    except Exception as e:
        logger.error(f"Error in chat streaming event loop: {e}")
        error_payload = {"detail": str(e)}
        yield f"event: error\ndata: {json.dumps(error_payload)}\n\n"

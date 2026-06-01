from fastapi import APIRouter, HTTPException, status
from app.services.vector_store import vector_store_service
from app.services.embedding_service import embedding_service
from app.services.llm_service import llm_service
from app.services.metrics_service import metrics_service
from app.utils.logger import logger

router = APIRouter(tags=["monitoring"])

@router.get("/health")
def health_check():
    """Verifies connection health of vector database, embedding model, and LLM configuration."""
    health_status = {
        "status": "healthy",
        "services": {
            "chromadb": "unhealthy",
            "embeddings": "unhealthy",
            "llm": "unhealthy"
        }
    }
    
    # 1. Check ChromaDB
    try:
        # Just call a quick collection count
        vector_store_service.get_total_chunks()
        health_status["services"]["chromadb"] = "healthy"
    except Exception as e:
        logger.error(f"Health check: ChromaDB failed: {e}")
        health_status["status"] = "unhealthy"
        
    # 2. Check Embeddings
    try:
        embedding_service.load_model()
        health_status["services"]["embeddings"] = "healthy"
    except Exception as e:
        logger.error(f"Health check: Embeddings failed: {e}")
        health_status["status"] = "unhealthy"

    # 3. Check LLM Service (Gemini API)
    try:
        # Check health without throwing HTTP exception
        if llm_service.is_healthy():
            health_status["services"]["llm"] = "healthy"
        else:
            health_status["services"]["llm"] = "unconfigured_or_unhealthy"
            # We don't mark the whole server unhealthy just because LLM API key isn't set,
            # but we report it transparently.
    except Exception as e:
        logger.error(f"Health check: LLM failed: {e}")
        health_status["services"]["llm"] = "unhealthy"
        
    if health_status["status"] == "unhealthy":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=health_status
        )
        
    return health_status

@router.get("/metrics")
def get_metrics():
    """Retrieves operational metrics (total docs, chunks, queries, average latency)."""
    try:
        return metrics_service.get_metrics_payload()
    except Exception as e:
        logger.error(f"Failed to fetch metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve metrics."
        )

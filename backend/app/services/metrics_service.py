import time
from typing import Dict, Any
from app.services.vector_store import vector_store_service
from app.utils.logger import logger

class MetricsService:
    """Tracks in-memory application metrics for monitoring dashboard."""
    
    def __init__(self):
        self.total_queries: int = 0
        self.total_response_time_ms: float = 0.0

    def record_query(self, response_time_ms: float) -> None:
        """Records a completed query and its response time in milliseconds."""
        self.total_queries += 1
        self.total_response_time_ms += response_time_ms
        logger.info(f"Recorded query. Latency: {response_time_ms:.2f}ms. Total queries: {self.total_queries}")

    def get_average_response_time(self) -> float:
        """Calculates average response time in milliseconds."""
        if self.total_queries == 0:
            return 0.0
        return self.total_response_time_ms / self.total_queries

    def get_metrics_payload(self) -> Dict[str, Any]:
        """Gathers collection metrics and service logs to return as JSON."""
        total_chunks = vector_store_service.get_total_chunks()
        unique_docs = vector_store_service.list_unique_documents()
        total_documents = len(unique_docs)
        
        return {
            "total_documents": total_documents,
            "total_chunks": total_chunks,
            "total_queries": self.total_queries,
            "average_response_time_ms": round(self.get_average_response_time(), 2)
        }

# Instantiate as singleton
metrics_service = MetricsService()

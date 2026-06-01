from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import settings
from app.utils.logger import logger
from app.routes import documents, chat, monitoring
from app.services.vector_store import vector_store_service
from app.services.embedding_service import embedding_service
from app.services.llm_service import llm_service

app = FastAPI(
    title="RAG-based PDF Question Answering System",
    description="Production-grade API for PDF uploading, parsing, indexing, and context-grounded Q&A.",
    version="1.0.0"
)

# Enable CORS (necessary for local frontend to call local API)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(monitoring.router)

@app.on_event("startup")
def startup_event():
    """Initializes services on server startup."""
    logger.info("Starting up FastAPI application...")
    
    # 1. Initialize Vector Store
    try:
        vector_store_service.initialize_store()
    except Exception as e:
        logger.error(f"Startup: Vector store initialization failed: {e}")
        
    # 2. Load Local Embedding Model
    try:
        embedding_service.load_model()
    except Exception as e:
        logger.error(f"Startup: Embedding model load failed: {e}")
        
    # 3. Configure Gemini LLM
    try:
        llm_service.configure()
    except Exception as e:
        logger.error(f"Startup: LLM service configuration failed: {e}")
        
    logger.info("FastAPI application startup complete.")

@app.on_event("shutdown")
def shutdown_event():
    """Closes connections on server shutdown."""
    logger.info("Shutting down FastAPI application...")

@app.get("/", tags=["root"])
def read_root():
    """Root endpoint returning basic API metadata."""
    return {
        "app": "RAG-based PDF QA API",
        "version": "1.0.0",
        "docs_url": "/docs",
        "redoc_url": "/redoc",
        "status": "online"
    }

# Global Exception Handlers
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catches all unhandled exceptions and returns a structured JSON error response."""
    logger.error(f"Global Exception Handler: Unhandled error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An unexpected error occurred on the server.",
            "error_type": exc.__class__.__name__,
            "message": str(exc)
        }
    )

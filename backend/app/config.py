import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # Google Gemini API Key
    GEMINI_API_KEY: str = ""

    # ChromaDB Configuration
    CHROMA_DB_DIR: str = "../data/vector_store"
    COLLECTION_NAME: str = "pdf_documents"

    # Chunking Configuration
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200

    # Server Configuration
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # Model Configuration
    EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"
    LLM_MODEL_NAME: str = "gemini-2.5-flash"

    # Directory Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    UPLOAD_DIR: Path = BASE_DIR / "uploads"

    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    def model_post_init(self, __context) -> None:
        # Ensure directories exist
        os.makedirs(self.UPLOAD_DIR, exist_ok=True)
        
        # Resolve Chroma DB path relative to BASE_DIR if it's relative
        chroma_path = Path(self.CHROMA_DB_DIR)
        if not chroma_path.is_absolute():
            chroma_path = (self.BASE_DIR / chroma_path).resolve()
            self.CHROMA_DB_DIR = str(chroma_path)
        os.makedirs(self.CHROMA_DB_DIR, exist_ok=True)

settings = Settings()

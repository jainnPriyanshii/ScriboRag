# ScriboRAG: Production-Ready Multi-PDF Question Answering Hub

ScriboRAG is a production-grade Retrieval-Augmented Generation (RAG) application. It enables users to upload multiple PDF documents, process and index their contents into a persistent vector database (ChromaDB), and ask natural language questions. The answers are generated in real time (streamed token-by-token) and strictly grounded in the document context, complete with page-level citations and search diagnostics.

## System Architecture Flow

```
+------------------------------------------------------------+
|                       PDF UPLOAD FLOW                      |
+------------------------------------------------------------+
|  PDF Document                                              |
|       │                                                    |
|       ▼                                                    |
|  SHA-256 Hashing ────► Check Duplicate Ingestion           |
|       │                                                    |
|       ▼                                                    |
|  PyPDFLoader (Text Extraction)                             |
|       │                                                    |
|       ▼                                                    |
|  RecursiveCharacterTextSplitter (Semantic Chunking)        |
|       │                                                    |
|       ▼                                                    |
|  SentenceTransformers (Local Embedding Generation)         |
|       │                                                    |
|       ▼                                                    |
|  ChromaDB (Vector Storage & Metadata)                      |
+------------------------------------------------------------+

+------------------------------------------------------------+
|                       QUERY & RAG FLOW                     |
+------------------------------------------------------------+
|  User Question                                             |
|       │                                                    |
|       ▼                                                    |
|  SentenceTransformers (Query Embedding Generation)         |
|       │                                                    |
|       ▼                                                    |
|  ChromaDB Similarity Search ────► Filter by Document ID    |
|       │                           (Optional Focus)         |
|       ▼                                                    |
|  Context Retrieval & Source Citation Assembly              |
|       │                                                    |
|       ▼                                                    |
|  Gemini 2.5 Flash LLM (Context-Grounded Inference)         |
|       │                                                    |
|       ▼                                                    |
|  SSE Streaming Tokens + Citations + Latency Diagnostics    |
+------------------------------------------------------------+
```

---

## Features

- **Duplicate upload prevention**: Computes SHA-256 hashes of files before processing to prevent double indexing.
- **Recursive semantic splitting**: Chunks documents dynamically using LangChain's `RecursiveCharacterTextSplitter`.
- **Local offline embeddings**: Generates high-quality vector representations locally using `SentenceTransformer("all-MiniLM-L6-v2")` without requiring external API calls.
- **Streaming answer delivery**: Uses FastAPI's `StreamingResponse` (Server-Sent Events) to stream response tokens to the client in real time.
- **Strict grounding prompt**: Forces the LLM (Gemini 2.5 Flash) to respond using only the provided document context, explicitly handling out-of-scope questions.
- **Metadata-rich citations**: Displays source documents and exact page numbers directly under answers.
- **Health & Monitoring**: Provides `/health` and `/metrics` API endpoints for diagnosing server state, database counts, and average response latency.
- **Premium Glassmorphic UI**: High-fidelity dark theme with file uploading status bars, recent questions shortcuts, loading skeletons, and connection lights.

---

## Project Structure

```
C:\Users\DeLL\Desktop\RAG\
├── backend/
│   ├── app/
│   │   ├── routes/
│   │   │   ├── chat.py          # Q&A route (SSE streaming / JSON)
│   │   │   ├── documents.py     # PDF upload, listing, and deletion
│   │   │   └── monitoring.py    # Health & Metrics endpoints
│   │   ├── services/
│   │   │   ├── document_service.py # PDF extraction and recursive splitting
│   │   │   ├── embedding_service.py# SentenceTransformer model wrapper
│   │   │   ├── llm_service.py      # Google Gemini client config and generator
│   │   │   ├── metrics_service.py  # Latency and API statistics monitor
│   │   │   └── vector_store.py     # ChromaDB wrapper
│   │   ├── utils/
│   │   │   └── logger.py        # Rotating log utility
│   │   ├── config.py            # Pydantic configuration loader
│   │   └── main.py              # FastAPI startup and CORS settings
│   ├── .env.example             # Configuration templates
│   ├── .env                     # Local environment settings (GEMINI_API_KEY)
│   └── requirements.txt         # Server requirements list
├── frontend/
│   ├── css/
│   │   └── styles.css           # Premium glassmorphic styling
│   ├── js/
│   │   └── app.js               # UI controller and SSE streaming parser
│   └── index.html               # Main dashboard structure
├── data/
│   ├── pdf/                     # Temporarily cached files
│   └── vector_store/            # ChromaDB local persistence files
├── notebook/                    # Research and development notebooks
├── rag/                         # Virtual environment files
└── README.md                    # System documentation
```

---

## Installation & Setup

### Prerequisites
- Python 3.10+
- A Google Gemini API Key (get one from [Google AI Studio](https://aistudio.google.com/))

### 1. Activate the Virtual Environment
Activate your existing `rag` virtualenv from the project root:

*On Windows (Command Prompt):*
```cmd
rag\Scripts\activate.bat
```

*On Windows (PowerShell):*
```powershell
.\rag\Scripts\Activate.ps1
```

### 2. Install Backend Dependencies
Run pip install targeting the backend directory:
```bash
pip install -r backend/requirements.txt
```

### 3. Setup Environment Variables
Copy `.env.example` in the `backend/` directory to `.env` and enter your Gemini API Key:

```env
# backend/.env
GEMINI_API_KEY="AIzaSyYourKeyHere..."
CHROMA_DB_DIR="../data/vector_store"
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
```

---

## Running the Application

### 1. Launch the Backend Server
Start the Uvicorn server in reload mode from the `backend/` folder:
```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
The interactive Swagger API documentation will be available at: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### 2. Launch the Frontend
Simply open the static file `frontend/index.html` in any web browser of choice, or serve it using a lightweight server (e.g. `npx serve frontend` or VS Code Live Server).

---

## API Documentation

### Document Upload
- **URL**: `/api/documents/upload`
- **Method**: `POST`
- **Content-Type**: `multipart/form-data`
- **Request Payload**: `file` (PDF file)
- **Response (201 Created)**:
```json
{
  "document_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "filename": "smart_home_report.pdf",
  "file_hash": "2ef7bde608ce5404e97d5f042f95f89f1c232871",
  "chunk_count": 16,
  "status": "success",
  "message": "Successfully processed and indexed smart_home_report.pdf into 16 chunks."
}
```

### Ask Question (Streaming)
- **URL**: `/api/chat/ask`
- **Method**: `POST`
- **Content-Type**: `application/json`
- **Request Body**:
```json
{
  "question": "What is the market share of SmartTech Co.?",
  "document_id": null,
  "stream": true
}
```
- **Response (Server-Sent Events `text/event-stream`)**:
```
event: metadata
data: {"retrieved_chunks": 5, "retrieval_time_ms": 45, "sources": [{"document_id": "...", "filename": "report.pdf", "page_number": 4}]}

event: token
data: {"token": "Smart"}

event: token
data: {"token": "Tech Co. holds a 35% market share."}

event: done
data: {"generation_time_ms": 280, "total_time_ms": 325}
```

### Health & Metrics
- **URL**: `/health` | `/metrics`
- **Method**: `GET`
- **Metrics Response (200 OK)**:
```json
{
  "total_documents": 2,
  "total_chunks": 32,
  "total_queries": 4,
  "average_response_time_ms": 380.5
}
```

---

## Future Roadmap

1. **Hybrid Retrieval**: Combine dense vector retrieval (ChromaDB) with sparse keyword retrieval (BM25) to increase search accuracy.
2. **Conversation History Memory**: Provide full, context-aware conversational history by passing past messages to the LLM.
3. **Advanced Chunking**: Parse structural tables and images using Vision-based models (such as Gemini 2.5 Flash Multimodal features).
4. **Document Re-ranking**: Integrate a Cross-Encoder Re-ranker (like Cohere or local HuggingFace re-rankers) to select the absolute best contexts before passing them to the LLM.

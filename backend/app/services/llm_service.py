import time
from typing import Generator, List, Dict, Any
import google.generativeai as genai
from app.config import settings
from app.utils.logger import logger

class LLMService:
    """Manages Gemini LLM configuration, prompt construction, and response streaming."""
    
    def __init__(self):
        self.configured = False
        self.model_name = settings.LLM_MODEL_NAME
        
    def configure(self) -> None:
        """Configures the Google Generative AI client with the configured API key."""
        if not self.configured:
            api_key = settings.GEMINI_API_KEY
            if not api_key:
                logger.warning("GEMINI_API_KEY is not set in configuration. LLM Service will be unavailable.")
                self.configured = False
                return
            
            try:
                genai.configure(api_key=api_key)
                self.configured = True
                logger.info(f"Gemini API configured successfully. Using model: {self.model_name}")
            except Exception as e:
                logger.error(f"Failed to configure Gemini API: {e}")
                self.configured = False

    def is_healthy(self) -> bool:
        """Verifies if the LLM service is properly configured and can reach the API."""
        self.configure()
        if not self.configured:
            return False
        
        try:
            # Try a lightweight model list or test request
            model = genai.GenerativeModel(self.model_name)
            # We do a tiny test call
            model.generate_content("ping", generation_config={"max_output_tokens": 5})
            return True
        except Exception as e:
            logger.error(f"LLM Service health check failed: {e}")
            return False

    def build_rag_prompt(self, query: str, chunks: List[Dict[str, Any]]) -> str:
        """Builds a structured prompt anchoring the LLM response to retrieved chunks."""
        context_str = ""
        for i, chunk in enumerate(chunks):
            meta = chunk.get("metadata", {})
            filename = meta.get("filename", "Unknown file")
            page = meta.get("page_number", "Unknown page")
            context_str += f"--- CONTEXT CHUNK {i+1} (Source: {filename}, Page: {page}) ---\n"
            context_str += f"{chunk['text']}\n\n"
            
        system_instruction = (
            "You are an expert Q&A assistant. Your task is to answer the user's question using ONLY the provided document context chunks.\n"
            "Strictly follow these rules:\n"
            "1. Ground all claims in the provided context. Do not use external knowledge.\n"
            "2. If the provided context does not contain enough information to answer the question, state: "
            "\"I am sorry, but the provided documents do not contain the information needed to answer this question.\"\n"
            "3. Keep your answers concise, clear, and professional."
        )
        
        prompt = (
            f"{system_instruction}\n\n"
            f"Here is the context retrieved from the uploaded PDFs:\n"
            f"{context_str}"
            f"User Question: {query}\n"
            f"Answer:"
        )
        return prompt

    def generate_response_stream(self, prompt: str) -> Generator[str, None, None]:
        """Generates a stream of token strings from Gemini."""
        self.configure()
        if not self.configured:
            yield "Error: Gemini API key is not configured. Please add GEMINI_API_KEY in the backend .env file."
            return

        try:
            logger.info("Initializing streaming call to Gemini...")
            model = genai.GenerativeModel(self.model_name)
            
            # Start streaming content
            response = model.generate_content(
                prompt,
                generation_config={
                    "temperature": 0.2, # Low temperature for grounding
                    "max_output_tokens": 1000
                },
                stream=True
            )
            
            for chunk in response:
                if chunk.text:
                    yield chunk.text
                    
        except Exception as e:
            logger.error(f"Error during Gemini streaming generation: {e}")
            yield f"\n[Generation Error: {str(e)}]"

# Instantiate as singleton
llm_service = LLMService()

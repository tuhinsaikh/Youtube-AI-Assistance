import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
env_path = Path(__file__).parent / ".env"
load_dotenv(env_path)

# Ollama settings
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://192.168.1.202:11434")

# Fallback models if connection works
DEFAULT_LLAMA_MODEL = os.getenv("DEFAULT_LLAMA_MODEL", "llama3:latest")
DEFAULT_GEMMA_MODEL = os.getenv("DEFAULT_GEMMA_MODEL", "gemma3:latest")

# Set to True if Ollama server is offline or unreachable to allow testing the UI/workflow with mock data
MOCK_LLM = os.getenv("MOCK_LLM", "True") == "True"

# YouTube Data API Key (Retrieve from Google Cloud Console)
# If left empty, the system will fall back to channel RSS feeds automatically.
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")

# Groq API Key
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

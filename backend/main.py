import requests
import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

from backend.config import OLLAMA_BASE_URL, MOCK_LLM, GROQ_API_KEY
from backend.graph import (
    app_graph,
    generate_script_llm,
    refine_script_llm,
    generate_scenes_llm
)

app = FastAPI(title="YouTube Assistance API")

# Enable CORS for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For local testing, allow all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request schemas
class TrendsRequest(BaseModel):
    model: str = "llama3:latest"

class ScriptGenerateRequest(BaseModel):
    topic: str
    model: str = "llama3:latest"
    duration_type: str = "short"

class ScriptRefineRequest(BaseModel):
    current_script: str
    feedback: str
    model: str = "llama3:latest"

class ScenesGenerateRequest(BaseModel):
    script: str
    model: str = "llama3:latest"

@app.get("/api/models")
async def get_models():
    """
    Get a list of models available on the remote Ollama server.
    If in mock mode or server is offline, returns a default set.
    """
    default_models = ["llama3:latest", "gemma3:latest"]
    groq_api_key = os.getenv("GROQ_API_KEY") or GROQ_API_KEY
    groq_models = []
    if groq_api_key:
        groq_models = [
            "groq:llama-3.3-70b-versatile",
            "groq:gemma2-9b-it",
            "groq:mixtral-8x7b-32768"
        ]
        
    if MOCK_LLM:
        return {"models": default_models + groq_models, "mocked": True}
        
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=3)
        if response.status_code == 200:
            data = response.json()
            names = [m.get("name") for m in data.get("models", [])]
            return {"models": (names or default_models) + groq_models, "mocked": False}
    except Exception as e:
        print(f"Ollama offline, returning fallback models: {e}")
        
    return {"models": default_models + groq_models, "mocked": True}

@app.post("/api/trends/fetch")
async def fetch_trends(request: TrendsRequest):
    """
    Execute LangGraph Topic Finder to aggregate, filter out politics, and rank topics.
    """
    try:
        inputs = {
            "raw_topics": [],
            "ranked_topics": [],
            "selected_topic": "",
            "model": request.model,
            "script_history": [],
            "current_script": "",
            "scene_breakdown": []
        }
        # Run LangGraph pipeline
        result = app_graph.invoke(inputs)
        return {
            "success": True,
            "ranked_topics": result.get("ranked_topics", [])
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Topic Finder failed: {str(e)}")

@app.post("/api/script/generate")
async def generate_script(request: ScriptGenerateRequest):
    """
    Generate YouTube script in Bengali using selected LLM.
    """
    try:
        script = generate_script_llm(request.topic, request.model, request.duration_type)
        return {
            "success": True,
            "script": script
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Script generation failed: {str(e)}")

@app.post("/api/script/refine")
async def refine_script(request: ScriptRefineRequest):
    """
    Refine Bengali script based on user feedback.
    """
    try:
        updated_script = refine_script_llm(request.current_script, request.feedback, request.model)
        return {
            "success": True,
            "script": updated_script
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Script refinement failed: {str(e)}")

@app.post("/api/scenes/generate")
async def generate_scenes(request: ScenesGenerateRequest):
    """
    Deconstruct Bengali script into a list of scenes with image prompts.
    """
    try:
        scenes = generate_scenes_llm(request.script, request.model)
        return {
            "success": True,
            "scenes": scenes
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Scene breakdown failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)

import os
import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, Any

# Mocking ADK components as they are typically used in this architecture
class InMemorySessionService:
    def __init__(self):
        self.sessions = {}
    def get_or_create(self, session_id: str):
        if session_id not in self.sessions:
            self.sessions[session_id] = {"history": []}
        return self.sessions[session_id]

class InMemoryMemoryService:
    def __init__(self):
        self.memory = {}
    def save(self, key: str, value: Any):
        self.memory[key] = value
    def get(self, key: str):
        return self.memory.get(key)

class Runner:
    def __init__(self, agent, session_service, memory_service):
        self.agent = agent
        self.session_service = session_service
        self.memory_service = memory_service

    async def run(self, session_id: str, message: str):
        # Retrieve session
        session = self.session_service.get_or_create(session_id)
        # Execute agent
        result = await self.agent.run(message)
        # Update session history
        session["history"].append({"role": "user", "content": message})
        session["history"].append({"role": "assistant", "content": result})
        return result

# Import the agent
from agent import github_card_agent

app = FastAPI(title="GitHub Dev Card Generator")

# 7. Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. Setup Services
session_service = InMemorySessionService()
memory_service = InMemoryMemoryService()

# 3. Create Runner
runner = Runner(
    agent=github_card_agent,
    session_service=session_service,
    memory_service=memory_service
)

# Ensure static directory exists
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
CARDS_DIR = os.path.join(STATIC_DIR, "cards")
os.makedirs(CARDS_DIR, exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

class GenerateRequest(BaseModel):
    username: str

# 4. POST /generate endpoint
@app.post("/generate")
async def generate_card(request: GenerateRequest):
    username = request.username
    if not username:
        raise HTTPException(status_code=400, detail="Username is required")
    
    try:
        # Run the agent via the runner
        # session_id is bound to username for reuse
        result_text = await runner.run(
            session_id=username,
            message=f"Generate a dev card for {username}"
        )
        
        # Construct the expected URL
        card_url = f"/static/cards/{username}.html"
        
        # Check if file exists (the agent should have saved it)
        file_path = os.path.join(CARDS_DIR, f"{username}.html")
        html_content = ""
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                html_content = f.read()
        
        return {
            "status": "success",
            "username": username,
            "card_url": card_url,
            "html_content": html_content,
            "agent_response": result_text
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 5. GET /card/{username} endpoint
@app.get("/card/{username}")
async def get_card(username: str):
    file_path = os.path.join(CARDS_DIR, f"{username}.html")
    if os.path.exists(file_path):
        return FileResponse(file_path)
    raise HTTPException(status_code=404, detail="Card not found. Please generate it first.")

# 6. GET /health endpoint
@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "github-card-generator"}

if __name__ == "__main__":
    import uvicorn
    # 8080 as per prompt for Cloud Run
    uvicorn.run(app, host="0.0.0.0", port=8080)

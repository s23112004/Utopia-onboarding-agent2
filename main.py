from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from AiModule import run_onboarding_agent

app = FastAPI(title="Utopia Studio Tech Integration Agent")

# Define the request schema with a specific example for the Tech Lead
class OnboardRequest(BaseModel):
    fellow_name: str = Field(..., example="Omar")
    # Ensuring the date follows the YYYY-MM-DD format
    start_date: str = Field(..., example="2026-05-20")

@app.get("/")
def home():
    return {
        "status": "online",
        "agent": "Tech Integration Specialist",
        "timezone": "Doha (UTC+3)"
    }

@app.post("/onboard")
def onboard(data: OnboardRequest):
    try:
        # Run the agent logic
        result = run_onboarding_agent(data.fellow_name, data.start_date)
        return result
    except Exception as e:
        # If something breaks, we return a clear tech error instead of a crash
        raise HTTPException(status_code=500, detail=f"Agent Execution Error: {str(e)}")
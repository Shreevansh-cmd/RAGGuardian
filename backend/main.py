from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, field_validator

from security import analyze_security

app = FastAPI(
    title="RAGGuardian API",
    version="0.1.0",
)


class PromptRequest(BaseModel):
    prompt: str

    @field_validator("prompt")
    @classmethod
    def prompt_must_not_be_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Prompt must not be empty or whitespace only.")
        return value


class ThreatFinding(BaseModel):
    detector: str
    attack_type: str
    label: str
    severity: Literal["low", "medium", "high", "critical"]
    match_type: Literal["exact", "regex", "fuzzy"] = "exact"
    matched_pattern: str
    matched_text: str = ""
    confidence: float = 1.0
    explanation: str


class AnalyzeResponse(BaseModel):
    prompt: str
    risk_level: Literal["low", "medium", "high", "critical"]
    security_score: int
    blocked: bool
    detected_threats: list[ThreatFinding]
    explanation: str
    recommendations: list[str]
    analysis_time_ms: float


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/about")
def about():
    return {
        "name": "Ragguardian",
        "type": "AI security platform",
        "version": "0.1.0",
    }


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze_prompt(request: PromptRequest):
    result = analyze_security(request.prompt)
    return {
        "prompt": request.prompt,
        **result,
    }
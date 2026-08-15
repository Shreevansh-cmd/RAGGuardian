from fastapi import FastAPI 
from pydantic import BaseModel
from security import check_prompt
app=FastAPI()
class PromptRequest(BaseModel):
    prompt:str

        

@app.get("/health")
def health_check():
    return{"status":"healthy"} 

@app.get("/about")
def about():
    return{
        "name":"Ragguardian",
        "type":"AI security platform",
        "version":"0.1.0"
    }
@app.post("/analyze")
def analyze_prompt(request:PromptRequest):
    risk=check_prompt(request.prompt)
    return{

        "prompt":request.prompt,
        "security":risk
    }
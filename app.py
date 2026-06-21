"""
HR Agent FastAPI Application with LangGraph Integration
Rewritten to use LangGraph workflow while maintaining all existing functionalities
"""

from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request
import logging
import json
from typing import Dict, List
import uvicorn

# Import database manager
from database import db_manager

# Import LangGraph workflow
from hr_langgraph_main import (
    hr_workflow, 
    process_resumes_langgraph, 
    generate_keywords_langgraph,
    send_interview_langgraph,
    send_bulk_interviews_langgraph,
    send_offer_langgraph,
    send_rejections_langgraph
)

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="static")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    filename='resume_processor.log',
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    """Initialize database connection and tables on startup"""
    try:
        db_manager.create_tables()
        logging.info("Database initialized successfully")
    except Exception as e:
        logging.error(f"Database startup error: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    """Close database connection on shutdown"""
    db_manager.close_connection()

@app.get("/")
async def serve_index(request: Request):
    """Serve the main index page"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/generate_keywords")
async def generate_keywords(description: str = Form(...)):
    """Generate keywords for job description using LangGraph workflow"""
    try:
        result = generate_keywords_langgraph(description)
        return result
    except Exception as e:
        logging.error(f"Error in generate_keywords endpoint: {e}")
        return {"status": "error", "message": f"Error generating keywords: {str(e)}"}

@app.post("/process_resumes")
async def process_resumes(
    description: str = Form(...),
    keywords: str = Form(...),
    required_frameworks: str = Form(...),
    batch_size: int = Form(...),
    days: int = Form(...),
    top_candidates: int = Form(...)
):
    """Process resumes using LangGraph workflow"""
    try:
        # Validate input
        if top_candidates < 1 or top_candidates > 10:
            raise HTTPException(status_code=400, detail="Number of Top Candidates must be between 1 and 10")
        
        # Execute LangGraph workflow
        result = process_resumes_langgraph(
            job_description=description,
            keywords=keywords,
            required_frameworks=required_frameworks,
            batch_size=batch_size,
            days=days,
            top_candidates=top_candidates
        )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        error_msg = f"Error processing resumes: {e}"
        logging.error(error_msg)
        raise HTTPException(status_code=500, detail=error_msg)

@app.post("/send_interview")
async def send_interview(
    email: str = Form(...),
    candidate_name: str = Form(...),
    position: str = Form(...),
    date: str = Form(...),
    time: str = Form(...),
    location: str = Form(...)
):
    """Send individual interview invitation using LangGraph workflow"""
    try:
        result = send_interview_langgraph(
            email=email,
            candidate_name=candidate_name,
            position=position,
            date=date,
            time=time,
            location=location
        )
        return result
    except Exception as e:
        error_msg = f"Error sending interview invitation: {e}"
        logging.error(error_msg)
        raise HTTPException(status_code=500, detail=error_msg)

@app.post("/send_interview_bulk")
async def send_interview_bulk(
    candidates: str = Form(...),
    position: str = Form(...)
):
    """Send interview invitations to multiple candidates using LangGraph workflow"""
    try:
        candidates_list = json.loads(candidates)
        
        result = send_bulk_interviews_langgraph(
            candidates=candidates_list,
            position=position
        )
        return result
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid candidates JSON data")
    except Exception as e:
        error_msg = f"Error sending bulk interview invitations: {e}"
        logging.error(error_msg)
        raise HTTPException(status_code=500, detail=error_msg)

@app.post("/send_offer")
async def send_offer(
    candidate_name: str = Form(...),
    candidate_email: str = Form(...),
    position: str = Form(...),
    department: str = Form(...),
    start_date: str = Form(...),
    employment_type: str = Form(...),
    location: str = Form(...),
    monthly_salary: str = Form(...),
    benefits: str = Form(...),
    acceptance_deadline: str = Form(...)
):
    """Generate and send offer letter using LangGraph workflow"""
    try:
        result = send_offer_langgraph(
            candidate_name=candidate_name,
            candidate_email=candidate_email,
            position=position,
            department=department,
            start_date=start_date,
            employment_type=employment_type,
            location=location,
            monthly_salary=monthly_salary,
            benefits=benefits,
            acceptance_deadline=acceptance_deadline
        )
        return result
    except Exception as e:
        error_msg = f"Error sending offer letter: {e}"
        logging.error(error_msg)
        raise HTTPException(status_code=500, detail=error_msg)

@app.post("/send_rejection")
async def send_rejection(
    rejected_candidates: str = Form(...),
    position: str = Form(...)
):
    """Send rejection emails to rejected candidates using LangGraph workflow"""
    try:
        candidates_list = json.loads(rejected_candidates)
        
        result = send_rejections_langgraph(
            rejected_candidates=candidates_list,
            position=position
        )
        return result
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid candidates JSON data")
    except Exception as e:
        error_msg = f"Error sending rejection emails: {e}"
        logging.error(error_msg)
        raise HTTPException(status_code=500, detail=error_msg)

# Additional utility endpoints for workflow management
@app.get("/workflow_status")
async def get_workflow_status():
    """Get the status of the LangGraph workflow"""
    try:
        # You could add workflow state tracking here if needed
        return {
            "status": "active",
            "workflow_type": "langgraph",
            "message": "LangGraph HR Agent workflow is running"
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "HR Agent with LangGraph",
        "database_connected": db_manager.connection is not None
    }

# Legacy endpoint compatibility for any frontend that might depend on them
@app.post("/legacy/process_resumes")
async def legacy_process_resumes(
    description: str = Form(...),
    keywords: str = Form(...),
    required_frameworks: str = Form(...),
    batch_size: int = Form(100),
    days: int = Form(7),
    top_candidates: int = Form(2)
):
    """Legacy endpoint that forwards to the new LangGraph implementation"""
    return await process_resumes(
        description, keywords, required_frameworks, 
        batch_size, days, top_candidates
    )

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=True)
"""
FastAPI Data Ingestion API for Survey Processing Pipeline.

This API receives survey submissions with varying dimensionalities and dispatches
them to an async LLM processing queue for column mapping and clustering.
"""

from fastapi import FastAPI, status, HTTPException, Depends
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import uuid
from typing import Dict, Any, List
from api.models import SurveySubmission, TaskResponse, TaskStatus
from api.worker import dispatch_llm_task, check_task_status, map_columns_with_llm

# Import Modal functions
import modal
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
try:
    from modal_storage import write_survey_data, read_survey_data, get_existing_columns
except ImportError:
    write_survey_data = None
    read_survey_data = None
    get_existing_columns = None

# Mock in-memory task store (replace with Redis/Database in production)
TASK_STORE: Dict[str, Dict[str, Any]] = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup/shutdown events."""
    # Startup
    print("Survey Data Ingestion API starting up...")
    print("Ready to receive survey submissions")
    yield
    # Shutdown
    print("API shutting down...")


app = FastAPI(
    title="Survey Data Ingestion API",
    description="Flexible API for receiving survey data with dynamic schemas and dispatching LLM-based processing",
    version="1.0.0",
    lifespan=lifespan
)


@app.post(
    "/api/v1/survey/submit", 
    response_model=TaskResponse,
    status_code=status.HTTP_202_ACCEPTED
)
async def submit_survey(submission: SurveySubmission):
    """
    Receives survey data, maps columns using LLM to match existing schema,
    and stores in Modal volume.
    
    Flow:
    1. Get existing columns from Modal volume
    2. Use LLM to map incoming question names to existing column names
    3. Rename responses to use existing column names
    4. Save to Modal volume
    
    Args:
        submission: SurveySubmission containing metadata and dynamic responses
        
    Returns:
        TaskResponse with task_id for status tracking
    """
    try:
        # 1. Convert Pydantic model to dict for processing/storage
        submission_data = submission.model_dump()
        
        # 2. Generate unique task ID
        task_id = str(uuid.uuid4())
        
        # 3. Store initial task status
        TASK_STORE[task_id] = {
            "task_id": task_id,
            "status": "pending",
            "survey_id": submission.survey_id,
            "respondent_id": submission.respondent_id,
            "submission_data": submission_data
        }
        
        try:
            # 4. Get existing columns from Modal volume
            existing_cols_result = None
            if get_existing_columns:
                print("📊 Getting existing columns from Modal volume...")
                existing_cols_result = get_existing_columns.remote()
                existing_columns = existing_cols_result.get("columns", [])
                print(f"   Found {len(existing_columns)} existing columns")
            else:
                existing_columns = []
            
            # 5. Get incoming question names
            incoming_questions = list(submission_data.get("responses", {}).keys())
            print(f"📝 Incoming survey has {len(incoming_questions)} questions")
            
            # 6. Map columns using LLM (only if we have existing columns to match to)
            mapped_responses = submission_data["responses"].copy()
            column_mapping = {}
            
            if existing_columns and incoming_questions:
                print("🤖 Calling LLM to match columns...")
                try:
                    # LLM maps: incoming question -> existing column name
                    # Uses cloud LLM (Groq/Together/OpenAI) based on LLM_PROVIDER env var
                    column_mapping = map_columns_with_llm(
                        source_cols=incoming_questions,
                        target_cols=existing_columns
                    )
                    
                    # Apply the mapping: rename incoming questions to existing column names
                    mapped_responses = {}
                    for incoming_q, answer in submission_data["responses"].items():
                        if incoming_q in column_mapping:
                            # Use the existing column name
                            mapped_responses[column_mapping[incoming_q]] = answer
                            print(f"   ✓ '{incoming_q}' → '{column_mapping[incoming_q]}'")
                        else:
                            # No match found, keep original name (new column)
                            mapped_responses[incoming_q] = answer
                            print(f"   + '{incoming_q}' (new column)")
                    
                    print(f"✅ Mapped {len(column_mapping)} columns")
                    
                except Exception as llm_error:
                    print(f"⚠️ LLM mapping failed, using original names: {llm_error}")
                    # Fall back to original column names
                    mapped_responses = submission_data["responses"]
            else:
                print("ℹ️ No existing columns to match - this is the first entry or LLM skipped")
            
            # 7. Build the mapped submission data
            mapped_submission = {
                "survey_id": submission_data["survey_id"],
                "client_key": submission_data["client_key"],
                "respondent_id": submission_data.get("respondent_id"),
                "responses": mapped_responses
            }
            
            # 8. Save to Modal volume
            if write_survey_data:
                print("💾 Saving to Modal volume...")
                storage_result = write_survey_data.remote(mapped_submission)
            else:
                raise Exception("Modal storage function not available")
            
            # 9. Update task status with results
            TASK_STORE[task_id].update({
                "status": "completed" if storage_result.get("status") == "success" else "failed",
                "storage_result": storage_result,
                "column_mapping": column_mapping,
                "columns_mapped": len(column_mapping)
            })
            
        except Exception as processing_error:
            print(f"❌ Processing error: {processing_error}")
            TASK_STORE[task_id].update({
                "status": "failed",
                "error": f"Processing failed: {str(processing_error)}"
            })
        
        # 10. Return 202 ACCEPTED
        return TaskResponse(
            message="Survey submitted successfully. Processing started.",
            task_id=task_id,
            survey_id=submission.survey_id,
            respondent_id=submission.respondent_id
        )
        
    except Exception as e:
        print(f"❌ Error submitting survey: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process survey submission: {str(e)}"
        )


@app.get(
    "/api/v1/task/status/{task_id}",
    response_model=TaskStatus
)
async def get_task_status(task_id: str):
    """
    Check the status of a submitted survey processing task.
    
    Args:
        task_id: The task ID returned from the submit endpoint
        
    Returns:
        TaskStatus with current processing state and results if complete
    """
    # Check in-memory store (replace with actual database query)
    if task_id not in TASK_STORE:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task {task_id} not found"
        )
    
    task_data = TASK_STORE[task_id]
    
    # In a real system, you'd query your queue/worker system for status
    # For now, return the stored status
    return TaskStatus(
        task_id=task_id,
        status=task_data.get("status", "unknown"),
        progress=task_data.get("progress"),
        result=task_data.get("result"),
        error=task_data.get("error")
    )


@app.get("/api/v1/tasks")
async def list_tasks(limit: int = 100):
    """
    List recent tasks (useful for debugging/monitoring).
    
    Args:
        limit: Maximum number of tasks to return
    """
    tasks = list(TASK_STORE.values())[-limit:]
    return {
        "total": len(TASK_STORE),
        "showing": len(tasks),
        "tasks": [
            {
                "task_id": t["task_id"],
                "status": t["status"],
                "survey_id": t.get("survey_id")
            }
            for t in tasks
        ]
    }


@app.get("/api/v1/data/summary")
async def get_data_summary():
    """
    Get summary of stored survey data from Modal volume.
    """
    try:
        if read_survey_data:
            summary = read_survey_data.remote()
        else:
            raise Exception("Modal read function not available")
        return summary
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read data summary: {str(e)}"
        )


# Export the TASK_STORE so worker.py can update it
def get_task_store():
    """Dependency injection for task store access."""
    return TASK_STORE


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
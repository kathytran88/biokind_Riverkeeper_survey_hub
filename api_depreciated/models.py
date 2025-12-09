"""
Pydantic models for API request/response validation.
"""
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
from fastapi import UploadFile


class SurveySubmission(BaseModel):
    """
    Flexible survey submission model that accommodates varying dimensionalities.
    
    Since survey questions (columns) can change over time, we use a Dict[str, Any]
    for the actual responses to support dynamic schemas.
    """
    # Metadata for tracking and context
    survey_id: str = Field(
        ...
    )
    client_key: str = Field(
        ..., 
        description="API key or client identifier for authentication/tracking"
    )
    respondent_id: Optional[str] = Field(
        None, 
        description="Optional unique identifier for the respondent (e.g., 'Constituent ID')"
    )
    
    # Key = Question Label (e.g., "Q1_Satisfaction", "What is your age?")
    # Value = Answer (has to be boolean)
    responses: Dict[str, bool] = Field(
        ..., 
        description="Dynamic key-value pairs of question labels and their responses"
    )


class TaskResponse(BaseModel):
    """
    Response model for async task submission.
    """
    message: str = Field(..., description="Human-readable status message")
    task_id: str = Field(..., description="Unique identifier for the background task")
    survey_id: str = Field(..., description="Echo back the survey_id for tracking")
    respondent_id: Optional[str] = Field(None, description="Echo back respondent_id if provided")


class TaskStatus(BaseModel):
    """
    Response model for task status checks.
    """
    task_id: str
    status: str = Field(..., description="Status: 'pending', 'processing', 'completed', 'failed'")
    progress: Optional[float] = Field(None, description="Progress percentage (0-100)")
    result: Optional[Dict[str, Any]] = Field(None, description="Final result if completed")
    error: Optional[str] = Field(None, description="Error message if failed")

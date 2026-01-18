"""Pydantic schemas for API requests and responses."""

from typing import List, Optional, Literal, Union, Any
from pydantic import BaseModel, Field, field_validator
from datetime import datetime


class UserStory(BaseModel):
    """User story model."""
    id: str
    title: str
    description: str
    size: Literal["small", "medium", "large", "epic"]
    created_at: Union[datetime, str]  # Accept both datetime and string
    
    @field_validator('created_at', mode='before')
    @classmethod
    def parse_datetime(cls, v: Any) -> datetime:
        """Parse datetime from string if needed."""
        if isinstance(v, datetime):
            return v
        if isinstance(v, str):
            try:
                # Try ISO format (handles Z and +00:00)
                v_clean = v.replace('Z', '+00:00')
                if '+' in v_clean or v_clean.count('-') > 2:
                    return datetime.fromisoformat(v_clean)
                # Try without timezone
                return datetime.fromisoformat(v)
            except:
                try:
                    # Try common formats
                    for fmt in ['%Y-%m-%dT%H:%M:%S.%f', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S']:
                        try:
                            return datetime.strptime(v, fmt)
                        except:
                            continue
                except:
                    pass
            # If all parsing fails, use current time
            return datetime.now()
        # If it's already a datetime or something else, return as-is or use now
        return v if isinstance(v, datetime) else datetime.now()
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if isinstance(v, datetime) else v
        }
    
    @classmethod
    def parse_from_dict(cls, data: dict):
        """Parse UserStory from dict, handling datetime conversion."""
        if isinstance(data, dict):
            # Handle datetime if it's a string
            if 'created_at' in data and isinstance(data['created_at'], str):
                try:
                    data['created_at'] = datetime.fromisoformat(data['created_at'].replace('Z', '+00:00'))
                except Exception as e:
                    # If parsing fails, use current time
                    data['created_at'] = datetime.now()
        return cls(**data)


class Task(BaseModel):
    """Task model."""
    id: str
    title: str
    description: str
    acceptance_criteria: List[str]
    estimated_hours: Optional[float] = None
    dependencies: List[str] = Field(default_factory=list)
    created_at: datetime


class ChatRequest(BaseModel):
    """Request model for chat endpoint."""
    message: str = Field(..., description="User input describing the feature or requirement")
    session_id: Optional[str] = Field(None, description="Optional session ID for conversation continuity")
    user_id: Optional[str] = Field(None, description="Optional user ID for multi-user support")


class ChatResponse(BaseModel):
    """Response model for chat endpoint."""
    session_id: str
    user_story: Optional[UserStory] = None
    message: str
    status: Literal["pending_approval", "processing", "error"]
    error: Optional[str] = None


class ApprovalRequest(BaseModel):
    """Request model for approval endpoint."""
    session_id: str = Field(..., description="Session ID from chat response")
    approved: bool = Field(..., description="Whether the user story is approved")
    feedback: Optional[str] = Field(None, description="Optional feedback on the user story")
    user_story: Optional[UserStory] = Field(None, description="Optional user story to recreate state if missing")


class ApprovalResponse(BaseModel):
    """Response model for approval endpoint."""
    session_id: str
    status: Literal["approved", "rejected", "processing", "error"]
    message: str
    error: Optional[str] = None
    validation_status: Optional[Literal["validated", "warnings", "error"]] = None
    validation_message: Optional[str] = None
    validation_issues: Optional[str] = None
    tasks_count: Optional[int] = None


class TasksResponse(BaseModel):
    """Response model for tasks endpoint."""
    session_id: str
    tasks: List[Task]
    user_story: UserStory
    validation_status: Literal["validated", "warnings", "error"]
    validation_message: Optional[str] = None
    validation_issues: Optional[str] = None


class WorkflowState(BaseModel):
    """Internal workflow state model."""
    session_id: str
    user_id: Optional[str] = None  # User identifier for multi-user support
    user_input: str
    user_story: Optional[UserStory] = None
    approved: Optional[bool] = None
    tasks: List[Task] = Field(default_factory=list)
    current_step: Literal["input", "story_generated", "pending_approval", "approved", "tasks_generated", "validated", "error"] = "input"
    validation_status: Optional[Literal["validated", "warnings", "error"]] = None
    validation_message: Optional[str] = None
    validation_issues: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

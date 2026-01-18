"""FastAPI main application."""

import uuid
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from loguru import logger
from contextlib import asynccontextmanager
import os

from models.schemas import (
    ChatRequest,
    ChatResponse,
    ApprovalRequest,
    ApprovalResponse,
    TasksResponse
)
from services.state_manager import state_manager
from services.workflow_service import workflow_service
from config.settings import settings


# Configure logging
logger.add("logs/app.log", rotation="10 MB", retention="7 days", level=settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown."""
    # Startup
    logger.info("Starting Scrum Helper API...")
    logger.info(f"Ollama URL: {settings.ollama_base_url}")
    logger.info(f"Ollama Model: {settings.ollama_model}")
    logger.info(f"ClickHouse: {settings.clickhouse_host}:{settings.clickhouse_port}")
    yield
    # Shutdown
    logger.info("Shutting down Scrum Helper API...")


# Create FastAPI app
app = FastAPI(
    title="Scrum Helper API",
    description="AI-powered user story and task generation system",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
async def root():
    """Root endpoint - serve frontend."""
    static_file = os.path.join(static_dir, "index.html")
    if os.path.exists(static_file):
        return FileResponse(static_file)
    return {
        "message": "Scrum Helper API",
        "version": "1.0.0",
        "endpoints": {
            "chat": "/chat",
            "approve": "/approve",
            "tasks": "/tasks"
        }
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.get("/debug/state/{session_id}")
async def debug_state(session_id: str):
    """Debug endpoint to check state for a session."""
    state = state_manager.get_state(session_id)
    all_sessions = state_manager.list_sessions()
    
    return {
        "session_id": session_id,
        "state_exists": state is not None,
        "has_user_story": state.user_story is not None if state else False,
        "current_step": state.current_step if state else None,
        "all_sessions": all_sessions,
        "total_sessions": len(all_sessions),
        "state": {
            "session_id": state.session_id if state else None,
            "user_id": state.user_id if state else None,
            "user_story_id": state.user_story.id if state and state.user_story else None,
            "user_story_title": state.user_story.title if state and state.user_story else None,
            "tasks_count": len(state.tasks) if state else 0,
            "approved": state.approved if state else None,
        } if state else None
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Endpoint for sending user input and generating user story.
    
    This endpoint:
    1. Accepts user input describing a feature/requirement
    2. Generates a user story using the Product Owner agent
    3. Returns the story for user approval
    """
    try:
        # Generate or use existing session ID
        session_id = request.session_id or str(uuid.uuid4())
        user_id = request.user_id  # Support multi-user
        
        # Create or get state
        state = state_manager.get_state(session_id)
        if not state:
            state = state_manager.create_state(session_id, request.message, user_id=user_id)
            logger.info(f"Created new state for session: {session_id}, user_id: {user_id}")
        else:
            state_manager.update_state(session_id, user_input=request.message, user_id=user_id)
            logger.info(f"Updated existing state for session: {session_id}, user_id: {user_id}")
        
        # Verify state exists
        verify_state = state_manager.get_state(session_id)
        logger.info(f"State verification - exists: {verify_state is not None}, session_id: {session_id}")
        logger.info(f"Available sessions before story generation: {state_manager.list_sessions()}")
        
        logger.info(f"Processing chat request for session: {session_id}")
        
        # Generate user story
        user_story = workflow_service.generate_user_story(session_id, request.message)
        
        # Check state after story generation
        logger.info(f"Available sessions after story generation: {state_manager.list_sessions()}")
        
        if not user_story:
            return ChatResponse(
                session_id=session_id,
                user_story=None,
                message="Failed to generate user story. Please try again.",
                status="error",
                error="Story generation failed"
            )
        
        # Verify state was saved - if not, save it now
        state_after = state_manager.get_state(session_id)
        if not state_after or not state_after.user_story:
            logger.warning(f"State not found after story generation, creating/updating state for session: {session_id}")
            if not state_after:
                state_manager.create_state(session_id, request.message, user_id=user_id)
            state_manager.update_state(
                session_id=session_id,
                user_story=user_story,
                current_step="story_generated"
            )
            # Verify again
            state_after = state_manager.get_state(session_id)
            logger.info(f"State after manual update - has story: {state_after.user_story is not None if state_after else False}")
        else:
            logger.info(f"State verified - has story: {state_after.user_story.id}")
        
        # Final verification - ensure state is definitely saved
        final_state = state_manager.get_state(session_id)
        if not final_state or not final_state.user_story:
            logger.error(f"CRITICAL: State not persisted after all attempts for session: {session_id}")
            logger.error(f"Available sessions: {state_manager.list_sessions()}")
            # Force save one more time
            if not final_state:
                final_state = state_manager.create_state(session_id, request.message, user_id=user_id)
            state_manager.update_state(
                session_id=session_id,
                user_story=user_story,
                current_step="story_generated"
            )
            final_state = state_manager.get_state(session_id)
            if final_state and final_state.user_story:
                logger.info(f"State force-saved successfully on final attempt")
            else:
                logger.error(f"FAILED to save state even on final attempt!")
        
        return ChatResponse(
            session_id=session_id,
            user_story=user_story,
            message=f"User story generated. Please review and approve to generate tasks.",
            status="pending_approval"
        )
    
    except Exception as e:
        logger.error(f"Error in chat endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/approve", response_model=ApprovalResponse)
async def approve(request: ApprovalRequest):
    """
    Endpoint for approving or rejecting user story.
    
    This endpoint:
    1. Accepts approval/rejection decision
    2. If approved, triggers task generation
    3. Returns status of the approval process
    """
    try:
        state = state_manager.get_state(request.session_id)
        logger.info(f"Approval request for session: {request.session_id}")
        logger.info(f"State exists: {state is not None}")
        if state:
            logger.info(f"State has user_story: {state.user_story is not None}")
            logger.info(f"Current step: {state.current_step}")
        
        # If state doesn't exist or doesn't have user_story, try to recover
        if not state or not state.user_story:
            logger.warning(f"State not found for session {request.session_id}, attempting recovery")
            available_sessions = state_manager.list_sessions()
            logger.warning(f"Available sessions: {available_sessions}")
            
            # Try to recover from user_story in request (fallback from frontend)
            # Check both request.user_story and raw dict (in case Pydantic parsing failed)
            request_dict = request.dict()
            user_story_data = None
            
            if request.user_story:
                user_story_data = request.user_story
                logger.info(f"User story found in parsed request")
            elif 'user_story' in request_dict and request_dict['user_story'] is not None:
                # Try to parse manually if Pydantic failed
                logger.warning(f"User story in dict but not parsed, attempting manual parsing")
                try:
                    from models.schemas import UserStory
                    user_story_dict = request_dict['user_story']
                    logger.info(f"User story dict type: {type(user_story_dict)}, keys: {user_story_dict.keys() if isinstance(user_story_dict, dict) else 'not a dict'}")
                    # Try parse_from_dict first, then fallback to direct instantiation
                    try:
                        user_story_data = UserStory.parse_from_dict(user_story_dict)
                    except:
                        user_story_data = UserStory(**user_story_dict)
                    logger.info(f"Successfully parsed user_story from dict: {user_story_data.title}")
                except Exception as e:
                    logger.error(f"Failed to parse user_story from dict: {e}")
                    import traceback
                    logger.error(traceback.format_exc())
                    logger.error(f"User story data: {request_dict.get('user_story')}")
            
            if user_story_data:
                logger.info(f"Recovering state from user_story for session: {request.session_id}")
                logger.info(f"User story title: {user_story_data.title}")
                try:
                    if not state:
                        state = state_manager.create_state(request.session_id, user_story_data.description, user_id=None)
                        logger.info(f"Created new state for recovery")
                    updated = state_manager.update_state(
                        session_id=request.session_id,
                        user_story=user_story_data,
                        current_step="story_generated"
                    )
                    if updated:
                        state = state_manager.get_state(request.session_id)
                        logger.info(f"State recovered successfully: {state is not None}, has story: {state.user_story is not None if state else False}")
                    else:
                        logger.error(f"Failed to update state during recovery")
                except Exception as e:
                    logger.error(f"Error during state recovery: {e}")
                    import traceback
                    logger.error(traceback.format_exc())
            else:
                logger.warning(f"No user_story found in request. Keys: {list(request_dict.keys())}")
                logger.warning(f"user_story value: {request_dict.get('user_story')}")
                logger.warning(f"request.user_story: {request.user_story}")
            
            # If still no state, raise error with helpful message
            if not state or not state.user_story:
                error_msg = f"No user story found for session {request.session_id}. "
                if not request.user_story:
                    error_msg += "Please regenerate the story and try again."
                else:
                    error_msg += "State recovery failed. Please try regenerating the story."
                logger.error(error_msg)
                raise HTTPException(
                    status_code=404,
                    detail=error_msg
                )
        
        logger.info(f"Processing approval for session: {request.session_id}, approved: {request.approved}")
        
        # Update state with approval
        state_manager.update_state(
            session_id=request.session_id,
            approved=request.approved,
            current_step="approved" if request.approved else "pending_approval"
        )
        
        if not request.approved:
            return ApprovalResponse(
                session_id=request.session_id,
                status="rejected",
                message="User story rejected. You can generate a new story by sending a new chat message."
            )
        
        # If approved, generate tasks
        tasks = workflow_service.generate_tasks(request.session_id)
        
        if tasks is None:
            return ApprovalResponse(
                session_id=request.session_id,
                status="error",
                message="Failed to generate tasks. Please try again.",
                error="Task generation failed"
            )
        
        # Validate tasks
        validation = workflow_service.validate_tasks(request.session_id)
        
        # Get updated state to check validation results
        updated_state = state_manager.get_state(request.session_id)
        
        # Build response message based on validation status
        validation_status = validation.get('status', 'error')
        validation_message = validation.get('message', 'Validation completed')
        validation_issues = validation.get('issues', 'none')
        
        if validation_status == 'validated':
            message = f"User story approved. {len(tasks)} tasks generated and validated successfully."
        elif validation_status == 'warnings':
            message = f"User story approved. {len(tasks)} tasks generated with warnings. Please review validation details."
        else:
            message = f"User story approved. {len(tasks)} tasks generated but validation found errors. Please review validation details."
        
        return ApprovalResponse(
            session_id=request.session_id,
            status="approved",
            message=message,
            validation_status=validation_status,
            validation_message=validation_message,
            validation_issues=validation_issues if validation_issues != 'none' else None,
            tasks_count=len(tasks)
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in approve endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/tasks/{session_id}", response_model=TasksResponse)
async def get_tasks(session_id: str):
    """
    Endpoint for retrieving final validated tasks.
    
    This endpoint:
    1. Retrieves generated tasks for a session
    2. Returns tasks with validation status
    """
    try:
        state = state_manager.get_state(session_id)
        if not state:
            raise HTTPException(
                status_code=404,
                detail="Session not found. Please start with /chat endpoint."
            )
        
        if not state.user_story:
            raise HTTPException(
                status_code=404,
                detail="No user story found for this session."
            )
        
        if not state.tasks:
            raise HTTPException(
                status_code=404,
                detail="No tasks found. Please approve the user story first."
            )
        
        # Get validation status from state
        validation_status = state.validation_status or ("validated" if state.current_step == "validated" else "warnings")
        validation_message = state.validation_message or "Tasks have been validated and are ready for implementation."
        validation_issues = state.validation_issues
        
        return TasksResponse(
            session_id=session_id,
            tasks=state.tasks,
            user_story=state.user_story,
            validation_status=validation_status,
            validation_message=validation_message,
            validation_issues=validation_issues
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in tasks endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True
    )

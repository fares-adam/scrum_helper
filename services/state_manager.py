"""State management service for workflow sessions."""

from typing import Dict, Optional, List
from datetime import datetime
from threading import Lock
from models.schemas import WorkflowState
from loguru import logger


class StateManager:
    """Manages workflow state for different sessions with thread-safe operations."""
    
    def __init__(self):
        """Initialize state manager with in-memory storage and thread lock."""
        self._states: Dict[str, WorkflowState] = {}
        self._lock = Lock()  # Thread lock for concurrent access
    
    def get_state(self, session_id: str) -> Optional[WorkflowState]:
        """Get workflow state for a session (thread-safe)."""
        with self._lock:
            return self._states.get(session_id)
    
    def create_state(self, session_id: str, user_input: str, user_id: Optional[str] = None) -> WorkflowState:
        """Create a new workflow state (thread-safe)."""
        with self._lock:
            state = WorkflowState(
                session_id=session_id,
                user_id=user_id,
                user_input=user_input,
                current_step="input"
            )
            self._states[session_id] = state
            logger.info(f"Created new state for session: {session_id}, user_id: {user_id}")
            return state
    
    def get_states_by_user(self, user_id: str) -> List[WorkflowState]:
        """Get all states for a specific user (thread-safe)."""
        with self._lock:
            return [state for state in self._states.values() if state.user_id == user_id]
    
    def update_state(self, session_id: str, **kwargs) -> Optional[WorkflowState]:
        """Update workflow state with new values (thread-safe)."""
        with self._lock:
            state = self._states.get(session_id)
            if not state:
                logger.warning(f"Attempted to update non-existent session: {session_id}, creating new state")
                # Create a basic state if it doesn't exist
                user_input = kwargs.get('user_input', '')
                state = WorkflowState(
                    session_id=session_id,
                    user_id=kwargs.get('user_id'),
                    user_input=user_input,
                    current_step="input"
                )
            
            # Update provided fields
            for key, value in kwargs.items():
                if hasattr(state, key):
                    setattr(state, key, value)
            
            state.updated_at = datetime.now()
            # Force save to dictionary
            self._states[session_id] = state
            logger.info(f"Updated state for session: {session_id}, step: {state.current_step}")
            logger.info(f"State storage now has {len(self._states)} sessions: {list(self._states.keys())[:5]}...")  # Show first 5
            # Verify it was saved
            verify = self._states.get(session_id)
            if verify:
                logger.debug(f"State verified in dictionary for session: {session_id}")
            else:
                logger.error(f"CRITICAL: State NOT in dictionary after save! Session: {session_id}")
            return state
    
    def delete_state(self, session_id: str) -> bool:
        """Delete workflow state for a session (thread-safe)."""
        with self._lock:
            if session_id in self._states:
                del self._states[session_id]
                logger.info(f"Deleted state for session: {session_id}")
                return True
            return False
    
    def list_sessions(self) -> list:
        """List all active session IDs (thread-safe)."""
        with self._lock:
            return list(self._states.keys())


# Global state manager instance
state_manager = StateManager()

"""Workflow service for orchestrating CrewAI agents and tasks."""

import re
import uuid
from typing import Dict, Any, Optional
from datetime import datetime
from crewai import Crew, Process
from loguru import logger
from models.schemas import UserStory, Task, WorkflowState
from tasks.workflow_tasks import (
    create_story_generation_task,
    create_task_generation_task,
    create_validation_task
)
from services.clickhouse_service import clickhouse_service
from services.state_manager import state_manager


class WorkflowService:
    """Service for orchestrating the CrewAI workflow."""
    
    def __init__(self):
        """Initialize workflow service."""
        self.logger = logger
    
    def _parse_user_story(self, output: str) -> Optional[Dict[str, Any]]:
        """Parse user story from agent output with multiple format support."""
        try:
            # Log the raw output for debugging
            logger.debug(f"Raw agent output: {output[:500]}...")
            
            # Check if output is just an error message
            if not output or len(output.strip()) < 10:
                logger.error("Agent output is empty or too short")
                return None
            
            # Check for timeout/limit messages
            if "stopped due to iteration limit" in output.lower() or "stopped due to time limit" in output.lower():
                logger.warning("Agent hit iteration or time limit. Output may be incomplete.")
                # Try to extract any useful information from partial output
                if len(output) < 50:
                    return None
            
            # Try multiple parsing strategies
            
            # Strategy 1: Exact format TITLE: ... DESCRIPTION: ... SIZE: ...
            title_match = re.search(r'TITLE:\s*(.+?)(?:\n|DESCRIPTION:|$)', output, re.IGNORECASE | re.DOTALL)
            desc_match = re.search(r'DESCRIPTION:\s*(.+?)(?=SIZE:|$)', output, re.IGNORECASE | re.DOTALL)
            size_match = re.search(r'SIZE:\s*(small|medium|large|epic)', output, re.IGNORECASE)
            
            # Strategy 2: Alternative formats
            if not title_match:
                title_match = re.search(r'(?:Title|Story Title):\s*(.+?)(?:\n|$)', output, re.IGNORECASE | re.DOTALL)
            if not desc_match:
                desc_match = re.search(r'(?:Description|Story Description):\s*(.+?)(?=\n(?:Size|SIZE)|$)', output, re.IGNORECASE | re.DOTALL)
            if not size_match:
                size_match = re.search(r'(?:Size|Story Size):\s*(small|medium|large|epic)', output, re.IGNORECASE)
            
            # Strategy 3: Look for patterns in markdown or other formats
            if not title_match:
                # Try to find title in quotes or after "title"
                title_match = re.search(r'(?:^|\n)\s*(?:title|story)[:\-]?\s*(.+?)(?:\n|$)', output, re.IGNORECASE | re.MULTILINE)
            if not desc_match:
                # Try to find description as a paragraph
                desc_match = re.search(r'(?:description|story)[:\-]?\s*(.+?)(?=\n(?:size|SIZE)|$)', output, re.IGNORECASE | re.DOTALL)
            if not size_match:
                # Look for size anywhere in the text
                size_match = re.search(r'\b(small|medium|large|epic)\b', output, re.IGNORECASE)
            
            # Strategy 4: Extract from structured text (if LLM used markdown or list)
            if not title_match:
                # Try to find first line that looks like a title
                lines = output.split('\n')
                for line in lines[:10]:  # Check first 10 lines
                    line = line.strip()
                    if line and len(line) < 100 and not line.startswith(('TITLE', 'DESCRIPTION', 'SIZE', 'Title', 'Description', 'Size')):
                        # Might be a title - create a simple match-like object
                        class MockMatch:
                            def __init__(self, value):
                                self.value = value
                            def group(self, n=1):
                                return self.value
                        title_match = MockMatch(line)
                        break
            
            # Validate and extract
            title = None
            description = None
            size = None
            
            if title_match:
                title = title_match.group(1).strip() if hasattr(title_match, 'group') else str(title_match).strip()
                # Clean up title (remove quotes, extra whitespace)
                title = re.sub(r'^["\']|["\']$', '', title).strip()
            
            if desc_match:
                description = desc_match.group(1).strip() if hasattr(desc_match, 'group') else str(desc_match).strip()
                # Clean up description
                description = re.sub(r'\n\s*\n', ' ', description)  # Replace multiple newlines with space
                description = ' '.join(description.split())  # Normalize whitespace
            
            if size_match:
                size = size_match.group(1).lower() if hasattr(size_match, 'group') else str(size_match).lower()
            
            # If we have at least title and description, try to infer size if missing
            if title and description and not size:
                # Infer size based on description length and keywords
                desc_lower = description.lower()
                if any(word in desc_lower for word in ['simple', 'basic', 'quick', 'easy']):
                    size = 'small'
                elif any(word in desc_lower for word in ['complex', 'multiple', 'comprehensive', 'extensive']):
                    size = 'large'
                elif any(word in desc_lower for word in ['epic', 'major', 'significant']):
                    size = 'epic'
                else:
                    size = 'medium'  # Default
            
            # Final validation
            if not title:
                logger.warning("Could not extract title from agent output")
                # Try to use first meaningful line as title
                lines = [l.strip() for l in output.split('\n') if l.strip() and len(l.strip()) < 150]
                if lines:
                    title = lines[0]
                    # Remove common prefixes
                    title = re.sub(r'^(title|story|user story)[:\-]\s*', '', title, flags=re.IGNORECASE).strip()
            
            if not description:
                logger.warning("Could not extract description from agent output")
                # Try to use remaining text as description
                if title:
                    # Remove title from output and use rest as description
                    remaining = output.replace(title, '', 1).strip()
                    # Remove size markers
                    remaining = re.sub(r'(?i)(size|SIZE):\s*(small|medium|large|epic)', '', remaining).strip()
                    if remaining:
                        description = remaining[:500]  # Limit length
            
            if not title or not description:
                logger.error(f"Failed to parse user story. Title: {bool(title)}, Description: {bool(description)}, Size: {size}")
                logger.error(f"Output preview: {output[:1000]}")
                return None
            
            # Ensure size is valid
            if size not in ['small', 'medium', 'large', 'epic']:
                size = 'medium'  # Default
            
            result = {
                'title': title[:200],  # Limit title length
                'description': description[:1000],  # Limit description length
                'size': size
            }
            
            logger.info(f"Successfully parsed user story: {result['title'][:50]}... ({result['size']})")
            return result
            
        except Exception as e:
            logger.error(f"Failed to parse user story: {e}")
            logger.error(f"Output that failed to parse: {output[:500]}")
            return None
    
    def _parse_tasks(self, output: str) -> list:
        """Parse tasks from agent output with multiple format support."""
        tasks = []
        try:
            # Split by TASK markers (more flexible pattern)
            task_blocks = re.split(r'TASK\s+\d+[:]', output, re.IGNORECASE)
            
            # If no TASK markers found, try alternative patterns
            if len(task_blocks) == 1:
                # Try numbered list format
                task_blocks = re.split(r'(?:^|\n)\s*\d+[\.\)]\s*', output, re.MULTILINE)
            
            for block in task_blocks[1:] if len(task_blocks) > 1 else task_blocks:  # Skip first empty block if split worked
                if not block.strip():
                    continue
                    
                task = {}
                
                # Try multiple patterns for each field
                title_match = re.search(r'TITLE:\s*(.+?)(?:\n|DESCRIPTION:|$)', block, re.IGNORECASE | re.DOTALL)
                if not title_match:
                    title_match = re.search(r'(?:^|\n)\s*Title:\s*(.+?)(?:\n|$)', block, re.IGNORECASE | re.MULTILINE)
                
                desc_match = re.search(r'DESCRIPTION:\s*(.+?)(?=ACCEPTANCE_CRITERIA:|ESTIMATED_HOURS:|DEPENDENCIES:|$)', block, re.IGNORECASE | re.DOTALL)
                if not desc_match:
                    desc_match = re.search(r'(?:^|\n)\s*Description:\s*(.+?)(?=\n(?:Acceptance|Estimated|Dependencies)|$)', block, re.IGNORECASE | re.DOTALL | re.MULTILINE)
                
                criteria_match = re.search(r'ACCEPTANCE_CRITERIA:\s*(.+?)(?=ESTIMATED_HOURS:|DEPENDENCIES:|$)', block, re.IGNORECASE | re.DOTALL)
                hours_match = re.search(r'ESTIMATED_HOURS:\s*(\d+(?:\.\d+)?)', block, re.IGNORECASE)
                deps_match = re.search(r'DEPENDENCIES:\s*(.+?)(?:\n|$)', block, re.IGNORECASE)
                
                if title_match:
                    task['title'] = title_match.group(1).strip() if hasattr(title_match, 'group') else str(title_match).strip()
                if desc_match:
                    task['description'] = desc_match.group(1).strip() if hasattr(desc_match, 'group') else str(desc_match).strip()
                if criteria_match:
                    criteria_text = criteria_match.group(1).strip() if hasattr(criteria_match, 'group') else str(criteria_match).strip()
                    task['acceptance_criteria'] = [
                        c.strip().lstrip('-').strip().lstrip('*').strip()
                        for c in criteria_text.split('\n') 
                        if c.strip() and not c.strip().startswith('TASK')
                    ]
                else:
                    task['acceptance_criteria'] = []
                
                if hours_match:
                    task['estimated_hours'] = float(hours_match.group(1))
                else:
                    task['estimated_hours'] = None
                
                if deps_match:
                    deps_text = deps_match.group(1).strip().lower() if hasattr(deps_match, 'group') else str(deps_match).strip().lower()
                    if deps_text == 'none':
                        task['dependencies'] = []
                    else:
                        task['dependencies'] = [d.strip() for d in deps_text.split(',') if d.strip()]
                else:
                    task['dependencies'] = []
                
                if task.get('title'):
                    task['id'] = str(uuid.uuid4())
                    tasks.append(task)
        
        except Exception as e:
            logger.error(f"Failed to parse tasks: {e}")
            import traceback
            logger.error(traceback.format_exc())
        
        return tasks
    
    def _parse_tasks_fallback(self, output: str) -> list:
        """Fallback parser for tasks when main parser fails."""
        tasks = []
        try:
            # Try to extract any task-like structures
            lines = [l.strip() for l in output.split('\n') if l.strip()]
            
            current_task = None
            for line in lines:
                # Look for task indicators
                if re.match(r'^(?:TASK|Task)\s*\d+', line, re.IGNORECASE) or re.match(r'^\d+[\.\)]', line):
                    if current_task and current_task.get('title'):
                        current_task['id'] = str(uuid.uuid4())
                        tasks.append(current_task)
                    current_task = {'title': '', 'description': '', 'acceptance_criteria': [], 'estimated_hours': None, 'dependencies': []}
                
                if current_task:
                    if 'TITLE:' in line.upper() or line.startswith('Title:'):
                        current_task['title'] = line.split(':', 1)[1].strip() if ':' in line else line
                    elif 'DESCRIPTION:' in line.upper() or line.startswith('Description:'):
                        current_task['description'] = line.split(':', 1)[1].strip() if ':' in line else line
                    elif not current_task['title'] and len(line) < 100:
                        current_task['title'] = line
            
            # Add last task
            if current_task and current_task.get('title'):
                current_task['id'] = str(uuid.uuid4())
                tasks.append(current_task)
            
            logger.info(f"Fallback parser extracted {len(tasks)} tasks")
        except Exception as e:
            logger.error(f"Fallback parser failed: {e}")
        
        return tasks
    
    def _parse_validation(self, output: str) -> Dict[str, Any]:
        """Parse validation result from agent output."""
        try:
            status_match = re.search(r'VALIDATION_STATUS:\s*(validated|warnings|error)', output, re.IGNORECASE)
            message_match = re.search(r'VALIDATION_MESSAGE:\s*(.+?)(?=ISSUES:|$)', output, re.IGNORECASE | re.DOTALL)
            issues_match = re.search(r'ISSUES:\s*(.+?)(?:\n|$)', output, re.IGNORECASE | re.DOTALL)
            
            return {
                'status': status_match.group(1).lower() if status_match else 'error',
                'message': message_match.group(1).strip() if message_match else 'Validation completed',
                'issues': issues_match.group(1).strip() if issues_match else 'none'
            }
        except Exception as e:
            logger.error(f"Failed to parse validation: {e}")
            return {
                'status': 'error',
                'message': f'Failed to parse validation: {str(e)}',
                'issues': 'Parsing error'
            }
    
    def generate_user_story(self, session_id: str, user_input: str) -> Optional[UserStory]:
        """Generate user story from user input."""
        try:
            logger.info(f"Generating user story for session: {session_id}")
            
            # Ensure state exists before generating story
            state = state_manager.get_state(session_id)
            if not state:
                logger.warning(f"State not found for session {session_id}, creating it")
                state = state_manager.create_state(session_id, user_input, user_id=None)
            logger.info(f"State exists before story generation: {state is not None}")
            
            # Create and run story generation task
            task = create_story_generation_task(user_input)
            crew = Crew(
                agents=[task.agent],
                tasks=[task],
                process=Process.sequential,
                verbose=True
            )
            
            result = crew.kickoff()
            result_str = str(result)
            logger.info(f"Story generation result length: {len(result_str)} characters")
            logger.debug(f"Story generation result (first 500 chars): {result_str[:500]}")
            
            # Parse the result
            story_data = self._parse_user_story(result_str)
            if not story_data:
                logger.error("Failed to parse user story from agent output")
                logger.error(f"Full agent output: {result_str}")
                # Return a fallback user story if parsing completely fails
                logger.warning("Creating fallback user story from raw output")
                # Try to create a basic story from the output
                lines = [l.strip() for l in result_str.split('\n') if l.strip() and not l.strip().startswith('Agent')]
                if lines:
                    fallback_title = lines[0][:100] if lines else "User Story"
                    fallback_desc = ' '.join(lines[1:3])[:500] if len(lines) > 1 else result_str[:500]
                    story_data = {
                        'title': fallback_title,
                        'description': fallback_desc,
                        'size': 'medium'
                    }
                    logger.info(f"Using fallback story: {story_data['title'][:50]}...")
                else:
                    return None
            
            # Create UserStory object
            story_id = str(uuid.uuid4())
            user_story = UserStory(
                id=story_id,
                title=story_data['title'],
                description=story_data['description'],
                size=story_data['size'],
                created_at=datetime.now()
            )
            
            # Store in ClickHouse
            clickhouse_service.store_user_story(
                session_id=session_id,
                story_id=story_id,
                title=story_data['title'],
                description=story_data['description'],
                size=story_data['size']
            )
            
            # Ensure state exists before updating
            state = state_manager.get_state(session_id)
            if not state:
                logger.warning(f"State not found for session {session_id}, creating it with user story")
                state = state_manager.create_state(session_id, user_input, user_id=None)
            
            # Update state
            updated_state = state_manager.update_state(
                session_id=session_id,
                user_story=user_story,
                current_step="story_generated"
            )
            
            # Verify state was updated
            if updated_state:
                logger.info(f"State updated successfully. Story ID: {updated_state.user_story.id if updated_state.user_story else 'None'}")
                # Double-check it's actually in the dictionary
                verify_state = state_manager.get_state(session_id)
                if verify_state:
                    logger.info(f"State verified in storage. Available sessions: {state_manager.list_sessions()}")
                else:
                    logger.error(f"State not found in storage after update! Session: {session_id}")
            else:
                logger.error(f"Failed to update state for session: {session_id}")
                # Try to create state with user story directly
                logger.warning(f"Attempting to create state directly with user story")
                state = state_manager.create_state(session_id, user_input, user_id=None)
                updated_state = state_manager.update_state(
                    session_id=session_id,
                    user_story=user_story,
                    current_step="story_generated"
                )
                if updated_state:
                    logger.info(f"State created and updated successfully on retry")
                else:
                    logger.error(f"Failed to create/update state even on retry")
            
            logger.info(f"Successfully generated user story: {story_id}")
            return user_story
        
        except Exception as e:
            logger.error(f"Error generating user story: {e}")
            return None
    
    def generate_tasks(self, session_id: str) -> Optional[list]:
        """Generate tasks from approved user story."""
        try:
            state = state_manager.get_state(session_id)
            if not state or not state.user_story:
                logger.error(f"No approved user story found for session: {session_id}")
                return None
            
            user_story = state.user_story
            logger.info(f"Generating tasks for story: {user_story.id}")
            
            # If epic, don't generate tasks
            if user_story.size == "epic":
                logger.info("Story is epic, skipping task generation")
                return []
            
            # Create and run task generation
            task = create_task_generation_task(
                user_story.title,
                user_story.description,
                user_story.size
            )
            crew = Crew(
                agents=[task.agent],
                tasks=[task],
                process=Process.sequential,
                verbose=True
            )
            
            result = crew.kickoff()
            result_str = str(result)
            logger.info(f"Task generation result length: {len(result_str)} characters")
            logger.debug(f"Task generation result (first 500 chars): {result_str[:500]}")
            
            # Check for timeout/limit messages
            if "stopped due to iteration limit" in result_str.lower() or "stopped due to time limit" in result_str.lower():
                logger.warning("Agent hit iteration or time limit. Output may be incomplete.")
                if len(result_str) < 100:
                    logger.error("Output too short, cannot parse tasks")
                    return None
            
            # Parse tasks
            tasks_data = self._parse_tasks(result_str)
            if not tasks_data:
                logger.error("Failed to parse tasks from agent output")
                logger.error(f"Full agent output: {result_str}")
                # Try to create fallback tasks from partial output
                logger.warning("Attempting to create fallback tasks from partial output")
                tasks_data = self._parse_tasks_fallback(result_str)
                if not tasks_data:
                    return None
            
            # Create Task objects
            tasks = []
            for task_data in tasks_data:
                task_obj = Task(
                    id=task_data['id'],
                    title=task_data['title'],
                    description=task_data['description'],
                    acceptance_criteria=task_data.get('acceptance_criteria', []),
                    estimated_hours=task_data.get('estimated_hours'),
                    dependencies=task_data.get('dependencies', []),
                    created_at=datetime.now()
                )
                tasks.append(task_obj)
            
            # Store in ClickHouse
            tasks_dict = [
                {
                    'id': t.id,
                    'title': t.title,
                    'description': t.description,
                    'acceptance_criteria': t.acceptance_criteria
                }
                for t in tasks
            ]
            clickhouse_service.store_tasks(
                session_id=session_id,
                story_id=user_story.id,
                tasks=tasks_dict
            )
            
            # Update state
            state_manager.update_state(
                session_id=session_id,
                tasks=tasks,
                current_step="tasks_generated"
            )
            
            logger.info(f"Successfully generated {len(tasks)} tasks")
            return tasks
        
        except Exception as e:
            logger.error(f"Error generating tasks: {e}")
            return None
    
    def validate_tasks(self, session_id: str) -> Dict[str, Any]:
        """Validate generated tasks using QA agent."""
        try:
            state = state_manager.get_state(session_id)
            if not state or not state.user_story or not state.tasks:
                logger.error(f"No tasks found for validation: {session_id}")
                return {
                    'status': 'error',
                    'message': 'No tasks found for validation',
                    'issues': 'Missing tasks'
                }
            
            user_story = state.user_story
            tasks_text = "\n\n".join([
                f"TASK {i+1}:\nTITLE: {t.title}\nDESCRIPTION: {t.description}\n"
                f"ACCEPTANCE_CRITERIA: {', '.join(t.acceptance_criteria)}"
                for i, t in enumerate(state.tasks)
            ])
            
            logger.info(f"Validating tasks for session: {session_id}")
            
            # Create and run validation task
            task = create_validation_task(
                user_story.title,
                user_story.description,
                tasks_text
            )
            crew = Crew(
                agents=[task.agent],
                tasks=[task],
                process=Process.sequential,
                verbose=True
            )
            
            result = crew.kickoff()
            logger.info(f"Validation result: {result}")
            
            # Parse validation
            validation = self._parse_validation(str(result))
            
            # Update state with validation results
            state_manager.update_state(
                session_id=session_id,
                current_step="validated",
                validation_status=validation.get('status'),
                validation_message=validation.get('message'),
                validation_issues=validation.get('issues')
            )
            
            return validation
        
        except Exception as e:
            logger.error(f"Error validating tasks: {e}")
            return {
                'status': 'error',
                'message': f'Validation error: {str(e)}',
                'issues': 'Validation process failed'
            }


# Global workflow service instance
workflow_service = WorkflowService()

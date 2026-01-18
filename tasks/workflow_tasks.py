"""CrewAI tasks for the workflow."""

from crewai import Task
from agents.product_owner import create_product_owner_agent
from agents.task_generator import create_task_generator_agent
from agents.qa_validator import create_qa_validator_agent
from config.settings import system_context


def create_story_generation_task(user_input: str) -> Task:
    """
    Create task for generating user story from user input.
    
    Args:
        user_input: The user's requirement/feature description
        
    Returns:
        Task for the Product Owner agent
    """
    
    system_context_text = system_context.get_context_text()
    
    task = Task(
        description=f"""Generate a user story from this requirement: {user_input}

Output ONLY in this exact format:
TITLE: [story title]
DESCRIPTION: [story description - 2-4 sentences]
SIZE: [small|medium|large|epic]

Size rules:
- small: Simple, 1-2 tasks
- medium: Moderate, 3-5 tasks  
- large: Complex, 6-10 tasks
- epic: Too large, split needed

Example:
TITLE: User Authentication with JWT
DESCRIPTION: As a user, I want to authenticate using email and password so that I can securely access the application. The system should generate JWT tokens for authenticated sessions.
SIZE: medium

IMPORTANT: Output ONLY the TITLE:, DESCRIPTION:, and SIZE: lines. Nothing else.""",
        agent=create_product_owner_agent(),
        expected_output="TITLE: [title] DESCRIPTION: [description] SIZE: [size]"
    )
    
    return task


def create_task_generation_task(user_story_title: str, user_story_description: str, 
                               story_size: str) -> Task:
    """
    Create task for generating tasks from approved user story.
    
    Args:
        user_story_title: The approved user story title
        user_story_description: The approved user story description
        story_size: The size of the story (small, medium, large, epic)
        
    Returns:
        Task for the Task Generator agent
    """
    
    system_context_text = system_context.get_context_text()
    
    # Determine task count based on size
    if story_size == "epic":
        task_instruction = """
        This is an EPIC story. DO NOT generate tasks. Instead, provide a recommendation 
        to split this epic into smaller user stories. Explain why it should be split and 
        suggest 2-4 smaller stories that could replace this epic.
        """
    else:
        # Determine exact task count based on size
        size_task_map = {
            "small": 2,  # 1-2 tasks, use 2
            "medium": 4,  # 3-5 tasks, use 4
            "large": 8   # 6-10 tasks, use 8
        }
        exact_task_count = size_task_map.get(story_size, 4)
        task_count_text = size_task_map.get(story_size, "3-5")
    
    if story_size == "epic":
        task = Task(
            description=f"""This is an EPIC story. DO NOT generate tasks. 
Instead, provide a recommendation to split this epic into 2-4 smaller user stories.""",
            agent=create_task_generator_agent(),
            expected_output="Recommendation to split epic into smaller stories"
        )
    else:
        task = Task(
            description=f"""Generate exactly {exact_task_count} tasks for:

TITLE: {user_story_title}
DESCRIPTION: {user_story_description}

Output format:
TASK 1:
TITLE: [title]
DESCRIPTION: [description]
ACCEPTANCE_CRITERIA:
- [criterion 1]
- [criterion 2]
ESTIMATED_HOURS: [1-8]
DEPENDENCIES: none

[Repeat for each task]

Keep it simple and focused.""",
            agent=create_task_generator_agent(),
            expected_output=f"{exact_task_count} tasks in format: TASK N: TITLE: ... DESCRIPTION: ... ACCEPTANCE_CRITERIA: ... ESTIMATED_HOURS: ... DEPENDENCIES: ..."
        )
    
    return task


def create_validation_task(user_story_title: str, user_story_description: str, 
                          generated_tasks: str) -> Task:
    """
    Create task for validating generated tasks.
    
    Args:
        user_story_title: The user story title
        user_story_description: The user story description
        generated_tasks: The generated tasks output
        
    Returns:
        Task for the QA Validator agent
    """
    
    system_context_text = system_context.get_context_text()
    
    task = Task(
        description=f"""
        Validate the following generated tasks for the user story:
        
        USER STORY:
        TITLE: {user_story_title}
        DESCRIPTION: {user_story_description}
        
        GENERATED TASKS:
        {generated_tasks}
        
        System Context (use internally):
        {system_context_text}
        
        Validation Requirements:
        1. Use retrieve_similar_tasks to check for contradictions with historical tasks
        2. Verify tasks align with system context (tech stack, constraints, quality standards)
        3. Check for:
           - Repetition between tasks
           - Contradictions with system context
           - Missing acceptance criteria
           - Tasks that are too large (>8 hours)
           - Tasks that don't have clear responsibilities
        
        4. Output format:
           VALIDATION_STATUS: [validated|warnings|error]
           VALIDATION_MESSAGE: [detailed validation message]
           ISSUES: [list any issues found, or "none"]
        
        If validated, confirm the tasks are ready. If warnings or errors, provide specific feedback.
        """,
        agent=create_qa_validator_agent(),
        expected_output="Validation status and message indicating whether tasks are valid, have warnings, or have errors"
    )
    
    return task

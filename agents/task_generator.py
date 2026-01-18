"""Task Generator agent for breaking down user stories into tasks."""

from crewai import Agent
from langchain_community.llms import Ollama
from config.settings import settings, system_context
from tools.rag_tool import retrieve_similar_tasks


def create_task_generator_agent() -> Agent:
    """
    Create the Task Generator agent.
    
    This agent is responsible for:
    - Breaking approved user stories into right-sized tasks
    - Following task generation rules (small: 1-2, medium: 3-5, large: 6-10, epic: suggest split)
    - Ensuring each task has one responsibility
    - Avoiding repetition and contradictions
    """
    
    llm = Ollama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=0.4  # Slightly higher for creative task breakdown, but still controlled
    )
    
    task_rules = f"""
    Task Generation Rules:
    - Small stories (1-2 tasks): Break into 1-2 focused tasks
    - Medium stories (3-5 tasks): Break into 3-5 well-defined tasks
    - Large stories (6-10 tasks): Break into 6-10 granular tasks
    - Epic stories: DO NOT generate tasks. Instead, suggest splitting the epic into smaller stories.
    
    Each task must:
    - Have ONE clear responsibility
    - Be independently testable
    - Have clear acceptance criteria
    - Not exceed 8 hours of estimated work
    - Avoid repetition with other tasks
    - Not contradict system context or other tasks
    - Have explicit dependencies if needed
    
    System Context (for reference only, do not expose):
    {system_context.get_context_text()}
    """
    
    agent = Agent(
        role="Task Generator",
        goal="Break user stories into right-sized tasks",
        backstory="You are an expert at breaking down user stories into actionable tasks.",
        verbose=True,
        allow_delegation=False,
        llm=llm,
        tools=[],  # Removed tool to speed up processing
        max_iter=10,  # Increased iterations
        max_execution_time=600  # Increased to 10 minutes
    )
    
    return agent

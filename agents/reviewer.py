"""Reviewer agent for managing approval workflow."""

from crewai import Agent
from langchain_community.llms import Ollama
from config.settings import settings


def create_reviewer_agent() -> Agent:
    """
    Create the Reviewer agent.
    
    This agent is responsible for:
    - Waiting for user approval
    - Processing approval/rejection feedback
    - Managing the approval workflow state
    """
    
    llm = Ollama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=0.1  # Very low temperature for deterministic approval handling
    )
    
    agent = Agent(
        role="Reviewer",
        goal="Manage the approval workflow and ensure user stories are approved before task generation",
        backstory="""You are a meticulous reviewer who ensures quality gates are properly enforced. 
        You understand that user stories must be approved before proceeding to task breakdown. 
        You handle both approvals and rejections gracefully, providing clear feedback.""",
        verbose=True,
        allow_delegation=False,
        llm=llm,
        max_iter=1,
        max_execution_time=30
    )
    
    return agent

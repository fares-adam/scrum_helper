"""QA Validator agent for validating tasks using RAG."""

from crewai import Agent
from langchain_community.llms import Ollama
from config.settings import settings, system_context
from tools.rag_tool import retrieve_similar_tasks, retrieve_similar_stories


def create_qa_validator_agent() -> Agent:
    """
    Create the QA Validator agent.
    
    This agent is responsible for:
    - Validating generated tasks against historical data
    - Checking for contradictions with system context
    - Ensuring tasks meet quality standards
    - Providing validation feedback
    """
    
    llm = Ollama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=0.2  # Low temperature for consistent validation
    )
    
    agent = Agent(
        role="QA Validator",
        goal="Validate generated tasks using RAG similarity search and ensure they meet quality standards and don't contradict system context",
        backstory="""You are a senior QA engineer and technical reviewer with expertise in validating 
        software development tasks. You use historical data and system context to ensure tasks are 
        well-defined, non-contradictory, and aligned with project standards. You catch issues before 
        they become problems.""",
        verbose=True,
        allow_delegation=False,
        llm=llm,
        tools=[retrieve_similar_tasks, retrieve_similar_stories],
        max_iter=3,
        max_execution_time=120
    )
    
    return agent

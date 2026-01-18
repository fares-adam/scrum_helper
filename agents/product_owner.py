"""Product Owner agent for generating user stories."""

from crewai import Agent
from langchain_community.llms import Ollama
from config.settings import settings, system_context
from tools.rag_tool import retrieve_similar_stories


def create_product_owner_agent() -> Agent:
    """
    Create the Product Owner agent.
    
    This agent is responsible for:
    - Analyzing user input
    - Generating concise, well-structured user stories
    - Classifying story size (small, medium, large, epic)
    - Ensuring stories align with system context
    """
    
    llm = Ollama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=0.3  # Lower temperature for more deterministic output
    )
    
    agent = Agent(
            role="Product Owner",
            goal="Generate concise, well-structured user stories from user requirements",
            backstory="""You are an experienced Product Owner. You excel at translating requirements into 
            clear, actionable user stories with proper sizing.""",
            verbose=True,
            allow_delegation=False,
            llm=llm,
            tools=[],  # Removed tool to speed up processing
            max_iter=10,  # Increased iterations
            max_execution_time=600  # Increased to 10 minutes
        )
    
    return agent

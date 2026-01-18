"""RAG tool for CrewAI agents to retrieve similar stories and tasks."""

from crewai_tools import tool
from services.clickhouse_service import clickhouse_service
from loguru import logger


@tool("Retrieve Similar User Stories")
def retrieve_similar_stories(query: str) -> str:
    """
    Retrieve similar user stories from historical data using RAG.
    
    Args:
        query: The search query to find similar stories
        
    Returns:
        A formatted string with similar stories information
    """
    try:
        similar_stories = clickhouse_service.find_similar_stories(query, limit=5)
        
        if not similar_stories:
            return "No similar stories found in historical data."
        
        result = "Similar historical user stories:\n\n"
        for i, story in enumerate(similar_stories, 1):
            result += f"{i}. {story['title']}\n"
            result += f"   Description: {story['description']}\n"
            result += f"   Size: {story['size']}\n"
            result += f"   Similarity: {story['similarity']:.2%}\n\n"
        
        return result
    except Exception as e:
        logger.error(f"Error in retrieve_similar_stories tool: {e}")
        return f"Error retrieving similar stories: {str(e)}"


@tool("Retrieve Similar Tasks")
def retrieve_similar_tasks(query: str) -> str:
    """
    Retrieve similar tasks from historical data using RAG.
    
    Args:
        query: The search query to find similar tasks
        
    Returns:
        A formatted string with similar tasks information
    """
    try:
        similar_tasks = clickhouse_service.find_similar_tasks(query, limit=10)
        
        if not similar_tasks:
            return "No similar tasks found in historical data."
        
        result = "Similar historical tasks:\n\n"
        for i, task in enumerate(similar_tasks, 1):
            result += f"{i}. {task['title']}\n"
            result += f"   Description: {task['description']}\n"
            if task['acceptance_criteria']:
                result += f"   Acceptance Criteria: {', '.join(task['acceptance_criteria'])}\n"
            result += f"   Similarity: {task['similarity']:.2%}\n\n"
        
        return result
    except Exception as e:
        logger.error(f"Error in retrieve_similar_tasks tool: {e}")
        return f"Error retrieving similar tasks: {str(e)}"

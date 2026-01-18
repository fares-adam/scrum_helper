"""
Example usage of the Scrum Helper API.

This script demonstrates how to use the API programmatically
to generate user stories and tasks from requirements.
"""

import requests
import json
import time
from typing import Optional, Dict, Any


class ScrumHelperClient:
    """Client for interacting with the Scrum Helper API."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        """Initialize the client."""
        self.base_url = base_url
        self.session_id: Optional[str] = None
    
    def generate_story(self, requirement: str) -> Dict[str, Any]:
        """
        Generate a user story from a requirement.
        
        Args:
            requirement: User's requirement/feature description
            
        Returns:
            Dictionary with session_id and user_story
        """
        response = requests.post(
            f"{self.base_url}/chat",
            json={"message": requirement, "session_id": self.session_id}
        )
        response.raise_for_status()
        data = response.json()
        self.session_id = data["session_id"]
        return data
    
    def approve_story(self, approved: bool = True, feedback: Optional[str] = None) -> Dict[str, Any]:
        """
        Approve or reject the generated user story.
        
        Args:
            approved: Whether to approve the story
            feedback: Optional feedback
            
        Returns:
            Approval response
        """
        if not self.session_id:
            raise ValueError("No active session. Generate a story first.")
        
        response = requests.post(
            f"{self.base_url}/approve",
            json={
                "session_id": self.session_id,
                "approved": approved,
                "feedback": feedback
            }
        )
        response.raise_for_status()
        return response.json()
    
    def get_tasks(self) -> Dict[str, Any]:
        """
        Get the final validated tasks.
        
        Returns:
            Dictionary with tasks and validation status
        """
        if not self.session_id:
            raise ValueError("No active session. Generate and approve a story first.")
        
        response = requests.get(f"{self.base_url}/tasks/{self.session_id}")
        response.raise_for_status()
        return response.json()
    
    def full_workflow(self, requirement: str, wait_time: int = 15) -> Dict[str, Any]:
        """
        Execute the full workflow: generate story, approve, and get tasks.
        
        Args:
            requirement: User's requirement/feature description
            wait_time: Seconds to wait between steps
            
        Returns:
            Complete workflow result
        """
        print(f"📝 Generating user story from: {requirement}")
        story_result = self.generate_story(requirement)
        
        if not story_result.get("user_story"):
            return {"error": "Failed to generate user story", **story_result}
        
        user_story = story_result["user_story"]
        print(f"\n✅ User Story Generated:")
        print(f"   Title: {user_story['title']}")
        print(f"   Size: {user_story['size']}")
        print(f"   Description: {user_story['description']}")
        
        print(f"\n⏳ Waiting {wait_time} seconds for processing...")
        time.sleep(wait_time)
        
        print(f"\n👍 Approving user story...")
        approval_result = self.approve_story(approved=True)
        print(f"   Status: {approval_result['status']}")
        print(f"   Message: {approval_result['message']}")
        
        if approval_result['status'] != 'approved':
            return {"error": "Story not approved", **approval_result}
        
        print(f"\n⏳ Waiting {wait_time} seconds for task generation...")
        time.sleep(wait_time)
        
        print(f"\n📋 Retrieving tasks...")
        tasks_result = self.get_tasks()
        
        tasks = tasks_result.get("tasks", [])
        print(f"\n✅ Generated {len(tasks)} tasks:")
        for i, task in enumerate(tasks, 1):
            print(f"\n   Task {i}: {task['title']}")
            print(f"   Description: {task['description']}")
            if task.get('estimated_hours'):
                print(f"   Estimated: {task['estimated_hours']} hours")
            if task.get('acceptance_criteria'):
                print(f"   Acceptance Criteria:")
                for criteria in task['acceptance_criteria']:
                    print(f"     - {criteria}")
        
        return tasks_result


def example_1_simple_usage():
    """Example 1: Simple usage."""
    print("=" * 60)
    print("Example 1: Simple Usage")
    print("=" * 60)
    
    client = ScrumHelperClient()
    
    try:
        result = client.full_workflow(
            "Add user authentication with email and password",
            wait_time=10
        )
        print("\n✅ Workflow completed successfully!")
    except Exception as e:
        print(f"\n❌ Error: {e}")


def example_2_step_by_step():
    """Example 2: Step-by-step control."""
    print("\n" + "=" * 60)
    print("Example 2: Step-by-Step Control")
    print("=" * 60)
    
    client = ScrumHelperClient()
    
    try:
        # Step 1: Generate story
        print("Step 1: Generating user story...")
        story_result = client.generate_story(
            "Implement a REST API for managing products"
        )
        print(f"Session ID: {story_result['session_id']}")
        print(f"Story: {story_result['user_story']['title']}")
        
        # Step 2: Review and decide
        print("\nStep 2: Reviewing story...")
        # In a real application, you would show this to the user
        # and wait for their input
        
        # Step 3: Approve
        print("\nStep 3: Approving...")
        approval = client.approve_story(approved=True)
        print(f"Approval status: {approval['status']}")
        
        # Step 4: Wait and get tasks
        print("\nStep 4: Waiting for task generation...")
        time.sleep(15)
        
        tasks = client.get_tasks()
        print(f"\nRetrieved {len(tasks.get('tasks', []))} tasks")
        
    except Exception as e:
        print(f"Error: {e}")


def example_3_batch_processing():
    """Example 3: Process multiple requirements."""
    print("\n" + "=" * 60)
    print("Example 3: Batch Processing")
    print("=" * 60)
    
    requirements = [
        "Add user profile management",
        "Implement file upload functionality",
        "Create admin dashboard"
    ]
    
    results = []
    
    for req in requirements:
        print(f"\n📦 Processing: {req}")
        client = ScrumHelperClient()
        
        try:
            story = client.generate_story(req)
            if story.get("user_story"):
                print(f"   ✅ Story: {story['user_story']['title']}")
                results.append({
                    "requirement": req,
                    "story": story['user_story'],
                    "session_id": story['session_id']
                })
            time.sleep(5)  # Rate limiting
        except Exception as e:
            print(f"   ❌ Error: {e}")
    
    print(f"\n✅ Processed {len(results)} requirements")
    return results


if __name__ == "__main__":
    # Check if API is running
    try:
        response = requests.get("http://localhost:8000/health")
        if response.status_code != 200:
            print("❌ API is not healthy. Make sure it's running.")
            exit(1)
    except Exception as e:
        print("❌ Cannot connect to API. Make sure it's running on http://localhost:8000")
        print("   Start it with: python main.py")
        exit(1)
    
    # Run examples
    print("\n🚀 Starting Scrum Helper Examples\n")
    
    # Uncomment the example you want to run:
    example_1_simple_usage()
    # example_2_step_by_step()
    # example_3_batch_processing()
    
    print("\n" + "=" * 60)
    print("Examples completed!")
    print("=" * 60)

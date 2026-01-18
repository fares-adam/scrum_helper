"""Simple test script for the API endpoints."""

import requests
import json
import time

BASE_URL = "http://localhost:8000"


def test_health():
    """Test health endpoint."""
    print("Testing /health endpoint...")
    response = requests.get(f"{BASE_URL}/health")
    print(f"Status: {response.status_code}")
    print(f"Response: {response.json()}")
    print()


def test_chat():
    """Test chat endpoint."""
    print("Testing /chat endpoint...")
    payload = {
        "message": "I need a user authentication system with JWT tokens and refresh token support"
    }
    response = requests.post(f"{BASE_URL}/chat", json=payload)
    print(f"Status: {response.status_code}")
    data = response.json()
    print(f"Response: {json.dumps(data, indent=2)}")
    
    if response.status_code == 200 and data.get("user_story"):
        return data["session_id"], data["user_story"]
    return None, None


def test_approve(session_id):
    """Test approve endpoint."""
    print(f"\nTesting /approve endpoint for session: {session_id}...")
    payload = {
        "session_id": session_id,
        "approved": True,
        "feedback": "Looks good, proceed with task generation"
    }
    response = requests.post(f"{BASE_URL}/approve", json=payload)
    print(f"Status: {response.status_code}")
    data = response.json()
    print(f"Response: {json.dumps(data, indent=2)}")
    return response.status_code == 200


def test_tasks(session_id):
    """Test tasks endpoint."""
    print(f"\nTesting /tasks/{session_id} endpoint...")
    response = requests.get(f"{BASE_URL}/tasks/{session_id}")
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Response: {json.dumps(data, indent=2)}")
        return True
    else:
        print(f"Error: {response.text}")
        return False


def main():
    """Run all tests."""
    print("=" * 60)
    print("Scrum Helper API Test Suite")
    print("=" * 60)
    print()
    
    # Test health
    try:
        test_health()
    except Exception as e:
        print(f"Health check failed: {e}")
        print("Make sure the API is running: python main.py")
        return
    
    # Test chat
    try:
        session_id, user_story = test_chat()
        if not session_id:
            print("Chat test failed")
            return
        
        # Wait a bit for processing
        print("\nWaiting 5 seconds for processing...")
        time.sleep(5)
        
        # Test approve
        if test_approve(session_id):
            # Wait a bit for task generation
            print("\nWaiting 10 seconds for task generation...")
            time.sleep(10)
            
            # Test tasks
            test_tasks(session_id)
        
    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

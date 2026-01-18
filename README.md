# Scrum Helper - AI-Powered User Story and Task Generation System

A production-ready Python application that uses AI agents (CrewAI) and local LLMs (Ollama) to generate user stories from requirements and break them down into actionable tasks. The system includes RAG capabilities using ClickHouse for vector similarity search to ensure consistency and avoid duplication.

## 🏗️ Architecture

The system consists of:

1. **FastAPI Backend**: REST API for user interactions
2. **CrewAI Multi-Agent Workflow**: Four specialized agents working together
3. **ClickHouse Database**: Vector storage and RAG retrieval
4. **Ollama Integration**: Local LLM for all AI operations
5. **System Context**: Hidden configuration for consistent generation

## 🤖 Agents

### 1. Product Owner Agent
- **Role**: Generate concise user stories from user input
- **Responsibilities**:
  - Analyze user requirements
  - Generate well-structured user stories
  - Classify story size (small, medium, large, epic)
  - Ensure alignment with system context

### 2. Reviewer Agent
- **Role**: Manage approval workflow
- **Responsibilities**:
  - Handle user approval/rejection
  - Manage workflow state transitions
  - Process feedback

### 3. Task Generator Agent
- **Role**: Break approved stories into tasks
- **Responsibilities**:
  - Generate right-sized tasks based on story size:
    - Small: 1-2 tasks
    - Medium: 3-5 tasks
    - Large: 6-10 tasks
    - Epic: Suggest splitting (no tasks)
  - Ensure each task has one responsibility
  - Avoid repetition and contradictions

### 4. QA Validator Agent
- **Role**: Validate tasks using RAG
- **Responsibilities**:
  - Check tasks against historical data
  - Validate against system context
  - Ensure quality standards
  - Detect contradictions

## 📋 Workflow

```
User Input → Product Owner → User Story → [User Approval] → Task Generator → QA Validator → Final Tasks
```

1. User sends input via `/chat` endpoint
2. Product Owner generates user story
3. Story is returned for user approval
4. User approves via `/approve` endpoint
5. Task Generator creates tasks
6. QA Validator validates tasks using RAG
7. Final tasks available via `/tasks` endpoint

## 🚀 Setup and Installation

### Prerequisites

- Python 3.11+
- Docker (for ClickHouse)
- Ollama installed and running

### 1. Install Ollama

```bash
# Install Ollama (Linux)
curl -fsSL https://ollama.com/install.sh | sh

# Pull a model (e.g., llama2)
ollama pull llama2
```

### 2. Setup ClickHouse

```bash
# Using Docker
docker run -d \
  --name clickhouse \
  -p 8123:8123 \
  -p 9000:9000 \
  clickhouse/clickhouse-server
```

Or use ClickHouse Cloud for production.

### 3. Install Python Dependencies

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
# Copy example env file
cp .env.example .env

# Edit .env with your settings
# Update OLLAMA_MODEL if using a different model
# Update ClickHouse credentials if needed
```

### 5. Configure System Context

Edit `config/system_context.yaml` to match your project:
- Industry and domain
- Tech stack
- Architecture patterns
- Constraints and quality standards

**Important**: This context is used internally by agents and never exposed to users.

### 6. Create Logs Directory

```bash
mkdir -p logs
```

## 🏃 Running the Application

### Start Ollama (if not running)

```bash
ollama serve
```

### Start the API

```bash
# Using uvicorn directly
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# Or using Python
python main.py
```

The API will be available at `http://localhost:8000`

## 📡 API Endpoints

### 1. POST `/chat`

Send user input to generate a user story.

**Request:**
```json
{
  "message": "I need a user authentication system with JWT tokens",
  "session_id": "optional-session-id"
}
```

**Response:**
```json
{
  "session_id": "uuid",
  "user_story": {
    "id": "uuid",
    "title": "User Authentication with JWT",
    "description": "As a user, I want to authenticate...",
    "size": "medium",
    "created_at": "2024-01-01T00:00:00"
  },
  "message": "User story generated. Please review and approve...",
  "status": "pending_approval"
}
```

### 2. POST `/approve`

Approve or reject a user story.

**Request:**
```json
{
  "session_id": "uuid-from-chat",
  "approved": true,
  "feedback": "Optional feedback"
}
```

**Response:**
```json
{
  "session_id": "uuid",
  "status": "approved",
  "message": "User story approved. 4 tasks generated..."
}
```

### 3. GET `/tasks/{session_id}`

Retrieve final validated tasks.

**Response:**
```json
{
  "session_id": "uuid",
  "user_story": {...},
  "tasks": [
    {
      "id": "uuid",
      "title": "Implement JWT token generation",
      "description": "Create service for generating JWT tokens...",
      "acceptance_criteria": [
        "Tokens expire after 24 hours",
        "Tokens include user ID and roles"
      ],
      "estimated_hours": 4.0,
      "dependencies": [],
      "created_at": "2024-01-01T00:00:00"
    }
  ],
  "validation_status": "validated",
  "validation_message": "Tasks have been validated..."
}
```

## 🧪 Testing

### Using curl

```bash
# 1. Generate user story
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Add user profile management"}'

# 2. Approve (use session_id from step 1)
curl -X POST http://localhost:8000/approve \
  -H "Content-Type: application/json" \
  -d '{"session_id": "YOUR_SESSION_ID", "approved": true}'

# 3. Get tasks
curl http://localhost:8000/tasks/YOUR_SESSION_ID
```

### Using Python

```python
import requests

BASE_URL = "http://localhost:8000"

# Generate story
response = requests.post(f"{BASE_URL}/chat", json={
    "message": "Add user profile management"
})
data = response.json()
session_id = data["session_id"]

# Approve
requests.post(f"{BASE_URL}/approve", json={
    "session_id": session_id,
    "approved": True
})

# Get tasks
tasks = requests.get(f"{BASE_URL}/tasks/{session_id}")
print(tasks.json())
```

## 🔧 Configuration

### System Context

Edit `config/system_context.yaml` to customize:
- Industry and domain
- Technology stack
- Architecture patterns
- Development constraints
- Quality standards

This context guides all AI agents but is never exposed to end users.

### Environment Variables

Key variables in `.env`:
- `OLLAMA_BASE_URL`: Ollama server URL
- `OLLAMA_MODEL`: Model name (e.g., llama2, mistral)
- `CLICKHOUSE_HOST`: ClickHouse host
- `CLICKHOUSE_PORT`: ClickHouse port
- `CLICKHOUSE_DATABASE`: Database name

## 📁 Project Structure

```
scrum_helper/
├── agents/              # CrewAI agent definitions
│   ├── product_owner.py
│   ├── reviewer.py
│   ├── task_generator.py
│   └── qa_validator.py
├── tasks/               # CrewAI task definitions
│   └── workflow_tasks.py
├── tools/               # CrewAI tools
│   └── rag_tool.py
├── services/            # Business logic
│   ├── state_manager.py
│   ├── workflow_service.py
│   └── clickhouse_service.py
├── models/              # Data models
│   └── schemas.py
├── config/             # Configuration
│   ├── settings.py
│   └── system_context.yaml
├── logs/                # Log files
├── main.py              # FastAPI application
├── requirements.txt
├── .env.example
└── README.md
```

## 🔍 Key Features

1. **Local LLM**: All AI operations use Ollama (no external API calls)
2. **RAG Validation**: Tasks validated against historical data
3. **State Management**: Server-side conversation state
4. **Modular Design**: Easy to extend and customize
5. **Production Ready**: Error handling, logging, validation
6. **Hidden Context**: System context never exposed to users

## 🚧 Future Enhancements

- Fine-tuning support for domain-specific models
- WebSocket support for real-time updates
- User authentication and multi-tenancy
- Task dependency visualization
- Export to Jira, Trello, etc.
- Custom agent configurations per project

## 🐛 Troubleshooting

### Ollama Connection Issues

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Restart Ollama
ollama serve
```

### ClickHouse Connection Issues

```bash
# Check ClickHouse
docker ps | grep clickhouse

# Test connection
clickhouse-client --host localhost --port 9000
```

### Model Not Found

```bash
# List available models
ollama list

# Pull required model
ollama pull llama2
```

## 📝 License

This project is provided as-is for production use.

## 🤝 Contributing

This is a production system. Follow these guidelines:
1. Maintain code quality and error handling
2. Add tests for new features
3. Update documentation
4. Follow existing code structure

## 📞 Support

For issues or questions:
1. Check logs in `logs/app.log`
2. Verify Ollama and ClickHouse are running
3. Review configuration files
4. Check API endpoint responses

---

**Built with**: FastAPI, CrewAI, Ollama, ClickHouse, Python 3.11+

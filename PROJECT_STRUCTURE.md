# Project Structure

This document provides an overview of the Scrum Helper project structure and how components interact.

## Directory Structure

```
scrum_helper/
├── agents/                    # CrewAI agent definitions
│   ├── __init__.py
│   ├── product_owner.py      # Agent 1: Generates user stories
│   ├── reviewer.py            # Agent 2: Manages approval workflow
│   ├── task_generator.py      # Agent 3: Breaks stories into tasks
│   └── qa_validator.py        # Agent 4: Validates tasks using RAG
│
├── tasks/                     # CrewAI task definitions
│   ├── __init__.py
│   └── workflow_tasks.py      # Task definitions for each workflow step
│
├── tools/                     # CrewAI tools
│   ├── __init__.py
│   └── rag_tool.py           # RAG tools for similarity search
│
├── services/                  # Business logic and services
│   ├── __init__.py
│   ├── state_manager.py       # Manages workflow state per session
│   ├── workflow_service.py    # Orchestrates CrewAI workflow
│   └── clickhouse_service.py  # ClickHouse integration for RAG
│
├── models/                    # Data models (Pydantic schemas)
│   ├── __init__.py
│   └── schemas.py            # API request/response models
│
├── config/                   # Configuration
│   ├── __init__.py
│   ├── settings.py           # Environment-based settings
│   └── system_context.yaml   # Hidden system context for AI
│
├── logs/                     # Application logs (created at runtime)
│
├── main.py                   # FastAPI application entry point
├── requirements.txt          # Python dependencies
├── docker-compose.yml        # ClickHouse Docker setup
├── setup.sh                  # Setup script
├── run.sh                    # Run script
├── test_api.py              # API test script
├── example_usage.py         # Usage examples
├── README.md                # Main documentation
├── QUICKSTART.md            # Quick start guide
└── PROJECT_STRUCTURE.md     # This file
```

## Component Interactions

### Request Flow

```
User Request
    ↓
FastAPI Endpoint (main.py)
    ↓
State Manager (services/state_manager.py)
    ↓
Workflow Service (services/workflow_service.py)
    ↓
CrewAI Tasks (tasks/workflow_tasks.py)
    ↓
CrewAI Agents (agents/*.py)
    ↓
LLM (Ollama via langchain_community)
    ↓
RAG Tools (tools/rag_tool.py)
    ↓
ClickHouse Service (services/clickhouse_service.py)
    ↓
Response to User
```

### Agent Workflow

1. **Product Owner Agent** (`agents/product_owner.py`)
   - Input: User requirement
   - Output: User story (title, description, size)
   - Tools: `retrieve_similar_stories` (RAG)

2. **Reviewer Agent** (`agents/reviewer.py`)
   - Input: User story + approval decision
   - Output: Approval status
   - Purpose: Workflow gatekeeper

3. **Task Generator Agent** (`agents/task_generator.py`)
   - Input: Approved user story
   - Output: List of tasks
   - Tools: `retrieve_similar_tasks` (RAG)
   - Rules: Size-based task count (small: 1-2, medium: 3-5, large: 6-10, epic: suggest split)

4. **QA Validator Agent** (`agents/qa_validator.py`)
   - Input: Generated tasks
   - Output: Validation status and feedback
   - Tools: `retrieve_similar_tasks`, `retrieve_similar_stories` (RAG)

### Data Flow

1. **User Input** → Stored in `StateManager` (in-memory)
2. **User Story** → Stored in `StateManager` + `ClickHouse` (with embeddings)
3. **Tasks** → Stored in `StateManager` + `ClickHouse` (with embeddings)
4. **RAG Queries** → `ClickHouse` vector similarity search

### State Management

- **StateManager**: In-memory storage per session
  - Session ID → WorkflowState
  - Tracks: user_input, user_story, approval, tasks, current_step

- **ClickHouse**: Persistent storage with vector embeddings
  - Tables: `user_stories`, `tasks`
  - Used for: RAG similarity search, historical data

## Key Design Decisions

### 1. Local LLM Only
- Uses Ollama (no external API calls)
- Configurable model via `.env`
- Temperature control for deterministic output

### 2. Hidden System Context
- Stored in `config/system_context.yaml`
- Never exposed to users
- Guides all AI agents internally
- Editable configuration file

### 3. Modular Agent Design
- Each agent has clear role, goal, backstory
- Agents use tools for RAG retrieval
- Sequential workflow with approval gate

### 4. Graceful Degradation
- ClickHouse optional (works without it)
- Embedding model fallback
- Error handling at every level

### 5. Production Ready
- Comprehensive error handling
- Logging with Loguru
- Input validation with Pydantic
- API documentation (Swagger/ReDoc)

## Extension Points

### Adding New Agents
1. Create agent file in `agents/`
2. Define agent with `create_*_agent()` function
3. Add task in `tasks/workflow_tasks.py`
4. Integrate in `services/workflow_service.py`

### Adding New Tools
1. Create tool in `tools/` using `@tool` decorator
2. Add tool to relevant agents
3. Tool can access services (ClickHouse, etc.)

### Customizing System Context
1. Edit `config/system_context.yaml`
2. Add/remove fields as needed
3. Context automatically loaded and used by agents

### Adding New Endpoints
1. Add endpoint in `main.py`
2. Use existing services (StateManager, WorkflowService)
3. Follow existing request/response patterns

## Testing

- **Unit Tests**: Test individual components
- **Integration Tests**: Test API endpoints (`test_api.py`)
- **Example Usage**: See `example_usage.py` for programmatic usage

## Deployment Considerations

1. **State Management**: Currently in-memory. For production, consider Redis or database
2. **ClickHouse**: Use managed service (ClickHouse Cloud) for production
3. **Ollama**: Ensure model is loaded and accessible
4. **Logging**: Configure log rotation and monitoring
5. **CORS**: Update allowed origins in `main.py`
6. **Authentication**: Add auth middleware for production

## Performance Considerations

- **Embedding Model**: Loaded once at startup (SentenceTransformer)
- **ClickHouse**: Connection pooling handled by client
- **Ollama**: Model stays in memory between requests
- **State**: In-memory (fast but not persistent)

## Security Considerations

- System context never exposed to users
- Input validation on all endpoints
- Error messages don't leak internal details
- CORS configured (update for production)
- No authentication (add for production)

# Quick Start Guide

## Prerequisites Check

Before starting, ensure you have:

1. **Python 3.11+** installed
2. **Ollama** installed and a model pulled
3. **Docker** (optional, for ClickHouse)

## 5-Minute Setup

### Step 1: Install Ollama

```bash
# Linux/Mac
curl -fsSL https://ollama.com/install.sh | sh

# Pull a model
ollama pull llama2
# or
ollama pull mistral
```

### Step 2: Start Ollama

```bash
ollama serve
```

Keep this terminal open. In a new terminal, verify it's working:

```bash
curl http://localhost:11434/api/tags
```

### Step 3: Setup ClickHouse (Optional but Recommended)

```bash
# Using Docker Compose
docker-compose up -d

# Verify it's running
curl http://localhost:8123/ping
```

### Step 4: Setup Python Environment

```bash
# Run setup script
./setup.sh

# Or manually:
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Step 5: Configure

```bash
# Copy and edit environment file
cp .env.example .env
# Edit .env with your Ollama model name

# Edit system context (important!)
nano config/system_context.yaml
# Update with your project's tech stack, constraints, etc.
```

### Step 6: Run the Application

```bash
# Activate virtual environment
source venv/bin/activate

# Run the API
python main.py

# Or use the run script
./run.sh
```

The API will be available at `http://localhost:8000`

## Quick Test

### Using curl

```bash
# 1. Generate a user story
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Add user profile management with avatar upload"}'

# Save the session_id from the response

# 2. Approve the story (replace SESSION_ID)
curl -X POST http://localhost:8000/approve \
  -H "Content-Type: application/json" \
  -d '{"session_id": "SESSION_ID", "approved": true}'

# 3. Get tasks (replace SESSION_ID)
curl http://localhost:8000/tasks/SESSION_ID
```

### Using Python

```bash
# Run the test script
python test_api.py
```

## API Documentation

Once the server is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Common Issues

### Ollama Connection Error

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# If not, start it
ollama serve
```

### Model Not Found

```bash
# List available models
ollama list

# Pull the model specified in .env
ollama pull llama2  # or your model name
```

### ClickHouse Connection Error

The system will work without ClickHouse, but RAG features will be limited. To fix:

```bash
# Start ClickHouse
docker-compose up -d

# Check connection
curl http://localhost:8123/ping
```

### Port Already in Use

```bash
# Change port in .env
API_PORT=8001

# Or kill the process using port 8000
lsof -ti:8000 | xargs kill
```

## Next Steps

1. **Customize System Context**: Edit `config/system_context.yaml` with your project details
2. **Fine-tune Prompts**: Adjust agent prompts in `agents/` directory
3. **Add More Tools**: Extend RAG tools in `tools/` directory
4. **Monitor Logs**: Check `logs/app.log` for detailed logs

## Production Deployment

For production:

1. Use a process manager (systemd, supervisor, etc.)
2. Set up proper logging and monitoring
3. Use ClickHouse Cloud or managed ClickHouse
4. Configure proper CORS origins
5. Add authentication/authorization
6. Use environment-specific configurations
7. Set up health checks and alerts

## Support

- Check logs: `tail -f logs/app.log`
- Review API docs: http://localhost:8000/docs
- Check system status: http://localhost:8000/health

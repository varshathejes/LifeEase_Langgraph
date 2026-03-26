# Getting Started with Async Orchestrator

## 🚀 Quick Start (5 minutes)

### 1. Start the Flask App

```bash
cd langgraph_version
python app_async_orchestrator.py
```

You should see:
```
* Running on http://127.0.0.1:5000
* Running on http://10.160.21.132:5000
```

### 2. Test the API

**Root Endpoint (Welcome):**
```bash
curl http://127.0.0.1:5000/
```

Response:
```json
{
  "message": "Welcome to Async Orchestrator API",
  "status": "running",
  "orchestrator_enabled": true,
  "endpoints": {
    "health": "/health",
    "process_text": "/process_text (POST)",
    "process_audio": "/process_audio (POST)",
    "session_info": "/session_info (GET)",
    "clear_session": "/clear_session (POST)"
  }
}
```

**Health Check:**
```bash
curl http://127.0.0.1:5000/health
```

Response:
```json
{
  "status": "ok",
  "orchestrator_enabled": true
}
```

### 3. Process Text

**Send a query:**
```bash
curl -X POST http://127.0.0.1:5000/process_text \
  -H "Content-Type: application/json" \
  -d '{"text": "What is the weather?"}'
```

Response:
```json
{
  "response": "Current weather in Chennai: 32°C, sunny...",
  "processing_info": {
    "agents_used": ["weather"],
    "execution_type": "parallel",
    "dependency_type": "independent",
    "aggregation_strategy": "join"
  }
}
```

## 📊 Available Endpoints

### GET `/`
Welcome page with API information

**Response:**
```json
{
  "message": "Welcome to Async Orchestrator API",
  "status": "running",
  "orchestrator_enabled": true,
  "endpoints": {...}
}
```

### GET `/health`
Health check endpoint

**Response:**
```json
{
  "status": "ok",
  "orchestrator_enabled": true
}
```

### POST `/process_text`
Process text input through the orchestrator

**Request:**
```json
{
  "text": "What's the weather and play music?"
}
```

**Response:**
```json
{
  "response": "Final response text...",
  "processing_info": {
    "agents_used": ["weather", "general"],
    "execution_type": "parallel",
    "dependency_type": "independent",
    "aggregation_strategy": "join"
  }
}
```

### GET `/session_info`
Get current session information

**Response:**
```json
{
  "session_id": "abc123...",
  "message_count": 5,
  "messages": [...]
}
```

### POST `/clear_session`
Clear current session's conversation history

**Response:**
```json
{
  "status": "success",
  "message": "Session cleared"
}
```

## 🧪 Test Examples

### Example 1: Parallel Execution
```bash
curl -X POST http://127.0.0.1:5000/process_text \
  -H "Content-Type: application/json" \
  -d '{"text": "What is the weather and play some music?"}'
```

Expected: Both weather and general agents run in parallel

### Example 2: Sequential Execution
```bash
curl -X POST http://127.0.0.1:5000/process_text \
  -H "Content-Type: application/json" \
  -d '{"text": "I have chest pain, book me a cab to hospital"}'
```

Expected: Medical agent runs first, then transport agent

### Example 3: Context Awareness
```bash
# First query
curl -X POST http://127.0.0.1:5000/process_text \
  -H "Content-Type: application/json" \
  -d '{"text": "I have fever"}'

# Follow-up query (same session)
curl -X POST http://127.0.0.1:5000/process_text \
  -H "Content-Type: application/json" \
  -d '{"text": "Should I take medicine?"}'
```

Expected: Follow-up query maintains medical context

## 🔧 Configuration

### Environment Variables

Create `.env` file:
```bash
# Required
DEEPINFRA_API_KEY=your_deepinfra_api_key

# Optional
SARVAM_API_KEY=your_sarvam_key
MAPBOX_API_KEY=your_mapbox_key
OPENAI_API_KEY=your_openai_key
SECRET_KEY=your_secret_key
```

### Get DeepInfra API Key

1. Visit https://deepinfra.com/
2. Sign up / Log in
3. Go to API Keys section
4. Create new API key
5. Copy and paste into `.env`

## 🐛 Troubleshooting

### Issue: "Not Found" error on root endpoint

**Solution:** The Flask app needs to be restarted after code changes.

```bash
# Stop the app (Ctrl+C)
# Then restart:
python app_async_orchestrator.py
```

### Issue: "DEEPINFRA_API_KEY not found"

**Solution:** Set the environment variable

```bash
# Windows PowerShell
$env:DEEPINFRA_API_KEY = "your_key_here"

# Windows CMD
set DEEPINFRA_API_KEY=your_key_here

# Linux/Mac
export DEEPINFRA_API_KEY=your_key_here
```

### Issue: Slow response times

**Solution:** Check if parallel execution is being used

```bash
# Check processing_info in response
# Should show "execution_type": "parallel" for independent queries
```

## 📚 Next Steps

1. ✅ Start the Flask app
2. ✅ Test the endpoints
3. ✅ Review the documentation
4. ✅ Integrate with your frontend
5. ✅ Deploy to production

## 📖 Documentation

- **README_ASYNC_ORCHESTRATOR.md** - Main documentation
- **ASYNC_ORCHESTRATOR_GUIDE.md** - Implementation guide
- **DEPLOYMENT_GUIDE.md** - Production deployment
- **async_orchestrator/README.md** - System architecture
- **async_orchestrator/QUICK_REFERENCE.md** - Quick reference

## 🎯 Key Features

✅ **Parallel Execution** - 2-3x faster for independent queries  
✅ **Intelligent Routing** - Gemma 3 4B powered intent classification  
✅ **Context Awareness** - Conversation history support  
✅ **Multiple Agents** - Medical, Weather, Transport, General  
✅ **Error Handling** - Graceful degradation  
✅ **Production Ready** - Logging, monitoring, testing  

## 💡 Tips

- Use `/health` endpoint for monitoring
- Check `/session_info` to see conversation history
- Use `/clear_session` to reset conversation
- Monitor logs for debugging
- Test with different query types

## 🚀 Production Deployment

For production deployment, see `DEPLOYMENT_GUIDE.md`

```bash
# Production with Gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app_async_orchestrator:app
```

---

**Status:** ✅ Ready to Use  
**Version:** 1.0.0  
**Last Updated:** 2026-03-02

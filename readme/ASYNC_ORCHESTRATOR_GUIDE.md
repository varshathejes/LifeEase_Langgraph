# Async Orchestrator Implementation Guide

Complete guide for implementing and deploying the production-grade async multi-agent orchestration system.

## 📋 Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Installation](#installation)
4. [Quick Start](#quick-start)
5. [Integration with Flask](#integration-with-flask)
6. [Configuration](#configuration)
7. [Testing](#testing)
8. [Production Deployment](#production-deployment)
9. [Performance Tuning](#performance-tuning)
10. [Troubleshooting](#troubleshooting)

## Overview

The async orchestrator is a production-grade system that:
- ✅ Executes agents in parallel or sequential mode
- ✅ Uses Gemma 3 4B for intelligent routing and aggregation
- ✅ Handles conversation context for follow-up queries
- ✅ Provides graceful error handling and fallbacks
- ✅ Integrates seamlessly with existing LangGraph agents

## Architecture

### System Flow

```
1. Intent Classification (Gemma 3 4B)
   ↓
2. Agent Execution (Parallel/Sequential)
   ↓
3. Aggregation Strategy Decision (Gemma 3 4B)
   ↓
4. Final Response Generation
```

### Key Components

- **IntentClassifier**: Routes queries to appropriate agents
- **AgentExecutor**: Runs agents concurrently or sequentially
- **AggregationStrategyDecider**: Determines how to combine outputs
- **ResponseGenerator**: Creates final elderly-friendly response
- **AsyncOrchestrator**: Master coordinator

## Installation

### 1. Install Dependencies

```bash
cd langgraph_version
pip install -r requirements.txt
```

### 2. Set Environment Variables

Create or update `.env` file:

```bash
# Required for async orchestrator
DEEPINFRA_API_KEY=your_deepinfra_api_key_here

# Existing keys
SARVAM_API_KEY=your_sarvam_key
MAPBOX_API_KEY=your_mapbox_key
OPENAI_API_KEY=your_openai_key
SECRET_KEY=your_secret_key
```

### 3. Verify Installation

```bash
python -c "from async_orchestrator import AsyncOrchestrator; print('✅ Installation successful')"
```

## Quick Start

### Basic Usage

```python
import asyncio
from async_orchestrator.orchestrator import AsyncOrchestrator
from async_orchestrator.agent_adapters import create_adapted_agents
from agents.medical_triage_agent import MedicalTriageAgent
from agents.weather_agent import WeatherAgent
from agents.transport_agent import TransportAgent
from agents.general_agent import GeneralAgent

# Create agent instances
medical_agent = MedicalTriageAgent()
weather_agent = WeatherAgent()
transport_agent = TransportAgent()
general_agent = GeneralAgent()

# Create mock emergency handler
class EmergencyHandler:
    def __init__(self):
        self.name = "emergency_handler"
    def process(self, state):
        return state

emergency_handler = EmergencyHandler()

# Create adapted agents
adapted_agents = create_adapted_agents(
    medical_agent=medical_agent,
    weather_agent=weather_agent,
    transport_agent=transport_agent,
    general_agent=general_agent,
    emergency_handler=emergency_handler
)

# Initialize orchestrator
orchestrator = AsyncOrchestrator(**adapted_agents)

# Run pipeline
async def main():
    result = await orchestrator.run_pipeline(
        user_input="What's the weather and play some music",
        conversation_history=[],
        profile_data={
            "name": "Ramesh",
            "age": 75,
            "address_area": "Chennai"
        }
    )
    
    print(f"Response: {result['final_response']}")
    print(f"Agents used: {result['metadata']['agents_used']}")
    print(f"Execution type: {result['metadata']['execution_type']}")

asyncio.run(main())
```

## Integration with Flask

### Option 1: Replace Existing Workflow

Update `app_langgraph.py`:

```python
from async_orchestrator.orchestrator import AsyncOrchestrator, run_orchestrator_sync
from async_orchestrator.agent_adapters import create_adapted_agents
from agents.medical_triage_agent import MedicalTriageAgent
from agents.weather_agent import WeatherAgent
from agents.transport_agent import TransportAgent
from agents.general_agent import GeneralAgent

# Initialize agents
medical_agent = MedicalTriageAgent()
weather_agent = WeatherAgent()
transport_agent = TransportAgent()
general_agent = GeneralAgent()

# Create emergency handler
class EmergencyHandler:
    def __init__(self):
        self.name = "emergency_handler"
    def process(self, state):
        return state

emergency_handler = EmergencyHandler()

# Create adapted agents
adapted_agents = create_adapted_agents(
    medical_agent=medical_agent,
    weather_agent=weather_agent,
    transport_agent=transport_agent,
    general_agent=general_agent,
    emergency_handler=emergency_handler
)

# Initialize orchestrator (global)
orchestrator = AsyncOrchestrator(**adapted_agents)

@app.route("/process_text", methods=["POST"])
def process_text():
    data = request.get_json()
    user_text = data.get("text", "").strip()
    
    if not user_text:
        return jsonify({"error": "No text provided"}), 400
    
    # Get conversation history
    history = get_conversation_history()
    sid = get_session_id()
    
    # Get elder profile (if available)
    elder_profile = {}  # Load from your profile system
    
    # Run orchestrator
    result = run_orchestrator_sync(
        orchestrator=orchestrator,
        user_input=user_text,
        conversation_history=history,
        profile_data=elder_profile
    )
    
    if not result["success"]:
        return jsonify({"error": "Processing failed"}), 500
    
    # Update conversation history
    history.append({"role": "user", "content": user_text})
    history.append({
        "role": "assistant",
        "content": result["final_response"],
        "agent": ",".join(result["metadata"]["agents_used"])
    })
    update_conversation_history(history)
    
    return jsonify({
        "response": result["final_response"],
        "processing_info": result["metadata"]
    })
```

### Option 2: Parallel Deployment

Keep existing workflow and add new endpoint:

```python
@app.route("/process_text_async", methods=["POST"])
def process_text_async():
    """New endpoint using async orchestrator"""
    data = request.get_json()
    user_text = data.get("text", "").strip()
    
    if not user_text:
        return jsonify({"error": "No text provided"}), 400
    
    history = get_conversation_history()
    elder_profile = {}  # Load from your system
    
    result = run_orchestrator_sync(
        orchestrator=orchestrator,
        user_input=user_text,
        conversation_history=history,
        profile_data=elder_profile
    )
    
    if not result["success"]:
        return jsonify({"error": "Processing failed"}), 500
    
    # Update history
    history.append({"role": "user", "content": user_text})
    history.append({
        "role": "assistant",
        "content": result["final_response"],
        "agent": ",".join(result["metadata"]["agents_used"])
    })
    update_conversation_history(history)
    
    return jsonify({
        "response": result["final_response"],
        "processing_info": result["metadata"]
    })
```

## Configuration

### Gemma 3 4B Settings

In `intent_classifier.py` and `aggregation_strategy.py`:

```python
# Model configuration
self.model = "google/gemma-3-4b-it"
self.api_url = "https://api.deepinfra.com/v1/openai/chat/completions"

# Temperature settings
temperature = 0.0  # For classification (deterministic)
temperature = 0.3  # For response generation (slightly creative)
```

### Timeout Settings

In `agent_executor.py`:

```python
# Agent execution timeout
AGENT_TIMEOUT = 30  # seconds

# Add timeout to agent execution
result = await asyncio.wait_for(
    self._execute_single_agent(agent_name, state),
    timeout=AGENT_TIMEOUT
)
```

### Logging Configuration

```python
import logging

# Set log level
logging.basicConfig(
    level=logging.INFO,  # Use DEBUG for detailed logs
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# Configure specific loggers
logging.getLogger("async_orchestrator").setLevel(logging.INFO)
logging.getLogger("agents").setLevel(logging.WARNING)
```

## Testing

### Run Test Suite

```bash
cd langgraph_version
python test_async_orchestrator.py
```

### Manual Testing

```python
import asyncio
from async_orchestrator.orchestrator import AsyncOrchestrator

async def test():
    orchestrator = AsyncOrchestrator(...)
    
    # Test parallel execution
    result = await orchestrator.run_pipeline(
        user_input="What's the weather and play music",
        conversation_history=[],
        profile_data={"address_area": "Chennai"}
    )
    
    assert result["success"]
    assert result["metadata"]["execution_type"] == "parallel"
    print("✅ Parallel test passed")
    
    # Test sequential execution
    result = await orchestrator.run_pipeline(
        user_input="I have chest pain, book cab",
        conversation_history=[],
        profile_data={"address_area": "Mumbai"}
    )
    
    assert result["success"]
    assert "medical" in result["metadata"]["agents_used"]
    print("✅ Sequential test passed")

asyncio.run(test())
```

## Production Deployment

### 1. Environment Setup

```bash
# Production .env
DEEPINFRA_API_KEY=prod_key_here
SARVAM_API_KEY=prod_key_here
MAPBOX_API_KEY=prod_key_here

# Logging
LOG_LEVEL=INFO
LOG_FILE=/var/log/orchestrator.log
```

### 2. Gunicorn Configuration

```python
# gunicorn.conf.py
workers = 4
worker_class = "sync"  # Use sync workers with async orchestrator
timeout = 60
keepalive = 5
```

### 3. Error Monitoring

```python
import sentry_sdk

sentry_sdk.init(
    dsn="your_sentry_dsn",
    traces_sample_rate=0.1
)

# In orchestrator
try:
    result = await orchestrator.run_pipeline(...)
except Exception as e:
    sentry_sdk.capture_exception(e)
    raise
```

### 4. Performance Monitoring

```python
import time

@app.route("/process_text", methods=["POST"])
def process_text():
    start_time = time.time()
    
    result = run_orchestrator_sync(...)
    
    duration = time.time() - start_time
    logger.info(f"Request processed in {duration:.2f}s")
    
    return jsonify({
        "response": result["final_response"],
        "processing_time": duration
    })
```

## Performance Tuning

### 1. Parallel Execution Optimization

```python
# In agent_executor.py
# Increase concurrency limit
MAX_CONCURRENT_AGENTS = 5

# Use semaphore for rate limiting
semaphore = asyncio.Semaphore(MAX_CONCURRENT_AGENTS)

async def _execute_single_agent(self, agent_name, state):
    async with semaphore:
        return await self._run_agent(agent_name, state)
```

### 2. Caching

```python
from functools import lru_cache

@lru_cache(maxsize=100)
def get_cached_classification(query_hash):
    """Cache intent classifications"""
    pass
```

### 3. Connection Pooling

```python
import aiohttp

# Use session for HTTP requests
session = aiohttp.ClientSession()

async def _call_llm(self, prompt):
    async with session.post(self.api_url, ...) as response:
        return await response.json()
```

## Troubleshooting

### Issue: "DEEPINFRA_API_KEY not found"

**Solution:**
```bash
# Check .env file
cat .env | grep DEEPINFRA

# Set manually
export DEEPINFRA_API_KEY=your_key_here
```

### Issue: Agents not executing in parallel

**Solution:**
```python
# Check execution_type in result
print(result["metadata"]["execution_type"])

# Should be "parallel" for independent agents
# If "sequential", check intent classification prompt
```

### Issue: Slow response times

**Solution:**
```python
# Enable timing logs
import time

start = time.time()
result = await orchestrator.run_pipeline(...)
print(f"Total time: {time.time() - start:.2f}s")

# Check individual agent times
for agent, data in result["metadata"]["agent_results"].items():
    print(f"{agent}: {data.get('execution_time', 'N/A')}s")
```

### Issue: JSON parse errors from LLM

**Solution:**
```python
# In intent_classifier.py, add retry logic
max_retries = 3
for attempt in range(max_retries):
    try:
        response = await self._call_llm(prompt)
        return self._parse_classification(response)
    except json.JSONDecodeError:
        if attempt == max_retries - 1:
            raise
        continue
```

## Best Practices

1. **Always provide elder profile**: Enables personalized responses
2. **Include conversation history**: Improves context awareness
3. **Monitor execution types**: Ensure parallel execution when possible
4. **Log all errors**: Use structured logging for debugging
5. **Test with real queries**: Validate routing decisions
6. **Set appropriate timeouts**: Prevent hanging requests
7. **Use connection pooling**: Improve HTTP performance
8. **Cache when possible**: Reduce redundant LLM calls

## Next Steps

1. ✅ Complete installation and testing
2. ✅ Integrate with Flask application
3. ✅ Deploy to staging environment
4. ✅ Monitor performance metrics
5. ✅ Optimize based on real usage
6. ✅ Roll out to production

## Support

For issues or questions:
- Check logs: `tail -f /var/log/orchestrator.log`
- Review test results: `python test_async_orchestrator.py`
- Enable debug logging: `LOG_LEVEL=DEBUG`

---

**Version:** 1.0.0  
**Last Updated:** 2026-03-02  
**Status:** Production Ready ✅

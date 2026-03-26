# Async Orchestrator - Quick Reference

## 🚀 Quick Start

```python
from async_orchestrator.orchestrator import AsyncOrchestrator, run_orchestrator_sync
from async_orchestrator.agent_adapters import create_adapted_agents

# Initialize
orchestrator = AsyncOrchestrator(
    medical_agent=medical_agent,
    weather_agent=weather_agent,
    transport_agent=transport_agent,
    general_agent=general_agent,
    emergency_handler=emergency_handler
)

# Run (async)
result = await orchestrator.run_pipeline(
    user_input="query",
    conversation_history=[],
    profile_data={}
)

# Run (sync)
result = run_orchestrator_sync(orchestrator, "query", [], {})
```

## 📊 State Structure

```python
AgentState = {
    "input": str,
    "conversation_history": List[Dict],
    "profile_data": Dict,
    "agents": List[str],
    "execution_type": "parallel" | "sequential",
    "dependency_type": "independent" | "conditional" | "reasoning_required",
    "agent_results": Dict,
    "final_response": str,
    "aggregation_strategy": "join" | "synthesize" | "prioritized_synthesis"
}
```

## 🎯 Execution Types

| Type | When | Example |
|------|------|---------|
| **Parallel** | Independent agents | "Weather + Music" |
| **Sequential** | Dependent agents | "Medical → Transport" |

## 🔄 Aggregation Strategies

| Strategy | When | Output |
|----------|------|--------|
| **join** | Independent outputs | Concatenated |
| **synthesize** | Related outputs | LLM combined |
| **prioritized_synthesis** | Medical involved | Medical first |

## 🧪 Testing

```bash
# Run tests
python test_async_orchestrator.py

# Quick test
python -c "from async_orchestrator import AsyncOrchestrator; print('OK')"
```

## 🔧 Configuration

```bash
# Required
DEEPINFRA_API_KEY=your_key

# Optional
MAPBOX_API_KEY=your_key
SARVAM_API_KEY=your_key
```

## 📈 Performance

```python
# Parallel speedup
2 agents: ~2x faster
3 agents: ~3x faster
4 agents: ~4x faster
```

## 🐛 Debugging

```python
# Enable debug logs
import logging
logging.getLogger("async_orchestrator").setLevel(logging.DEBUG)

# Check result
print(result["metadata"]["agents_used"])
print(result["metadata"]["execution_type"])
print(result["metadata"]["aggregation_strategy"])
```

## ⚠️ Common Issues

| Issue | Solution |
|-------|----------|
| API key error | Set `DEEPINFRA_API_KEY` in `.env` |
| Not parallel | Check intent classification |
| Slow response | Enable parallel execution |
| JSON error | Check LLM response format |

## 📚 Key Files

```
async_orchestrator/
├── state.py                    # State structure
├── intent_classifier.py        # Intent classification
├── agent_executor.py           # Agent execution
├── aggregation_strategy.py     # Strategy decision
├── response_generator.py       # Response generation
├── orchestrator.py             # Master orchestrator
├── agent_adapters.py           # Agent adapters
└── README.md                   # Full documentation
```

## 🎓 Best Practices

1. ✅ Always provide `profile_data`
2. ✅ Include `conversation_history` for context
3. ✅ Check `result["success"]` before using
4. ✅ Log execution metadata
5. ✅ Use parallel when possible
6. ✅ Handle errors gracefully

## 📞 Example Queries

```python
# Parallel (independent)
"What's the weather and play music"
→ agents: ["weather", "general"]
→ execution: "parallel"

# Sequential (conditional)
"I have chest pain, book cab"
→ agents: ["medical", "transport"]
→ execution: "sequential"

# Reasoning required
"I have diabetes, what to eat?"
→ agents: ["medical"]
→ aggregation: "synthesize"
```

## 🔗 Integration

```python
# Flask integration
@app.route("/process", methods=["POST"])
def process():
    result = run_orchestrator_sync(
        orchestrator,
        request.json["text"],
        get_history(),
        get_profile()
    )
    return jsonify(result)
```

## 📊 Result Format

```python
{
    "success": True,
    "final_response": "...",
    "metadata": {
        "agents_used": ["medical", "transport"],
        "execution_type": "sequential",
        "dependency_type": "conditional",
        "aggregation_strategy": "prioritized_synthesis",
        "agent_results": {...}
    }
}
```

## ⚡ Performance Tips

1. Use parallel execution when possible
2. Cache intent classifications
3. Set appropriate timeouts
4. Use connection pooling
5. Monitor execution times

## 🎯 Production Checklist

- [ ] Set `DEEPINFRA_API_KEY`
- [ ] Configure logging
- [ ] Set up error monitoring
- [ ] Test all execution modes
- [ ] Monitor performance
- [ ] Set up alerts

---

**Quick Help:** `python test_async_orchestrator.py`

# Manager Agent - Quick Reference Card

## Routing Priority (Top to Bottom)

```
1. Emergency Bypass (medical triage already handled)
2. Strong Keywords (weather, transport, media)
3. Context Follow-up (semantic + indicators)
4. LLM Classification (OpenAI GPT-3.5)
5. Fallback Keywords (medical detection)
```

## Strong Keywords

| Category | Keywords | Route To |
|----------|----------|----------|
| **Weather** | weather, temperature, rain, forecast, mausam | weather_agent |
| **Transport** | cab, taxi, uber, ola, book, ride, pickup | transport_agent |
| **Media** | song, music, movie, video, play, youtube | general_agent |
| **Medical** | diabetes, fever, pain, medicine, doctor | medical_agent |

## Follow-up Indicators

| Type | Examples |
|------|----------|
| **Pronouns** | this, that, it, these, those |
| **References** | what about, how about, tell me more |
| **Continuity** | also, and, additionally, moreover |
| **Temporal** | earlier, before, previously, last time |
| **Possessive** | my, mine, i mentioned, you said |

## Configuration

```python
# With OpenAI (recommended)
manager = ManagerAgent(openai_api_key="your_key")

# Without OpenAI (still works)
manager = ManagerAgent()
```

## Environment Variables

```bash
# Optional - enables LLM classification
OPENAI_API_KEY=your_openai_api_key_here
```

## Usage Example

```python
from graph.state import ConversationState
from agents.manager_agent import ManagerAgent

# Initialize
manager = ManagerAgent(openai_api_key="your_key")

# Create state with conversation history
state = ConversationState(
    user_input="What food should I eat?",
    english_text="What food should I eat?",
    conversation_history=[
        {"role": "user", "content": "I have diabetes"},
        {"role": "assistant", "content": "Managing diabetes..."}
    ]
)

# Route query
result = manager.process(state)

# Get routing decision
route = result.agent_outputs["manager_agent"]["route_decision"]
method = result.agent_outputs["manager_agent"]["routing_method"]
```

## Routing Methods

| Method | Description | Speed |
|--------|-------------|-------|
| `strong_keyword` | Keyword match | ~1ms |
| `context_follow_up` | Semantic analysis | ~5-10ms |
| `llm_classification` | OpenAI API call | ~500-1000ms |
| `keyword_detection` | Fallback keywords | ~1ms |
| `emergency_bypass` | Triage handled | instant |

## Testing

```bash
# Run comprehensive tests
cd langgraph_version
python test_context_routing.py
```

## Monitoring

Check routing method distribution in logs:

```
[manager_agent] ✅ STRONG KEYWORD MATCH: Weather
[manager_agent] ✅ CONTEXT FOLLOW-UP DETECTED: Routing to medical
[manager_agent] ✅ LLM CLASSIFICATION: general_agent
[manager_agent] ✅ KEYWORD DETECTION: medical
```

## Key Thresholds

| Parameter | Value | Purpose |
|-----------|-------|---------|
| STM size | 3 turns | Context window |
| Similarity threshold | 0.3 | Follow-up detection |
| LLM temperature | 0 | Deterministic routing |
| LLM max tokens | 20 | Just agent name |

## Common Patterns

### Pattern 1: Medical Follow-up
```
User: "I have diabetes"
→ medical_agent

User: "What should I eat?"
→ medical_agent (follow-up)
```

### Pattern 2: Topic Switch
```
User: "I have a fever"
→ medical_agent

User: "Play some music"
→ general_agent (strong keyword)
```

### Pattern 3: Ambiguous Query
```
User: "Tell me about it"
→ Checks STM for context
→ Routes to same agent as previous turn
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Follow-ups not detected | Check conversation history is passed |
| Wrong routing | Add specific keywords |
| LLM not working | Verify OPENAI_API_KEY |
| Slow routing | Check if LLM is being overused |

## Performance Tips

1. **Use strong keywords** for 60-70% instant routing
2. **Pass conversation history** for context awareness
3. **Configure OpenAI** for better ambiguous query handling
4. **Monitor routing methods** to optimize keyword lists
5. **Keep STM small** (3 turns) for performance

## Adding New Keywords

```python
# In manager_agent.py __init__

# Add to existing set
self.medical_keywords.add('new_medical_term')

# Or create new category
self.custom_keywords = {
    'keyword1', 'keyword2', 'keyword3'
}
```

## Debugging

Enable detailed logging:

```python
import logging
logging.basicConfig(level=logging.INFO)
```

Check routing decision:

```python
manager_output = state.agent_outputs.get("manager_agent", {})
print(f"Route: {manager_output['route_decision']}")
print(f"Method: {manager_output['routing_method']}")
print(f"Context used: {manager_output['context_used']}")
print(f"LLM used: {manager_output['llm_used']}")
```

## Best Practices

✅ Always pass conversation history
✅ Use strong keywords for common queries
✅ Configure OpenAI for production
✅ Monitor routing method distribution
✅ Test with real user queries
✅ Update keywords based on usage patterns
✅ Keep STM size reasonable (3 turns)
✅ Log routing decisions for analysis

## Documentation

- **Full Guide**: `MANAGER_AGENT_GUIDE.md`
- **Implementation Summary**: `IMPLEMENTATION_SUMMARY.md`
- **Test Suite**: `test_context_routing.py`
- **Code**: `agents/manager_agent.py`

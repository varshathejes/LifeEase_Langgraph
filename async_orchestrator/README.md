# Async Multi-Agent Orchestration System

Production-grade async architecture for parallel and sequential agent execution with intelligent routing and aggregation.

## 🏗️ Architecture Overview

```
User Input
    ↓
┌─────────────────────────────────────────────────────────────┐
│  1️⃣ INTENT CLASSIFICATION (Gemma 3 4B)                      │
│     - Analyze query + conversation context                   │
│     - Determine required agents                              │
│     - Decide execution type (parallel/sequential)            │
│     - Identify dependencies                                  │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│  2️⃣ AGENT EXECUTION ENGINE                                  │
│                                                              │
│  PARALLEL MODE:                                              │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐                  │
│  │ Weather  │  │ General  │  │ Medical  │                  │
│  │  Agent   │  │  Agent   │  │  Agent   │                  │
│  └──────────┘  └──────────┘  └──────────┘                  │
│       ↓              ↓              ↓                        │
│       └──────────────┴──────────────┘                       │
│                                                              │
│  SEQUENTIAL MODE:                                            │
│  ┌──────────┐ → ┌──────────┐ → ┌──────────┐               │
│  │ Medical  │   │ Transport│   │ Weather  │               │
│  │  Agent   │   │  Agent   │   │  Agent   │               │
│  └──────────┘   └──────────┘   └──────────┘               │
│                                                              │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│  3️⃣ AGGREGATION STRATEGY DECISION (Gemma 3 4B)             │
│     - Analyze agent outputs                                  │
│     - Decide: join | synthesize | prioritized_synthesis     │
└─────────────────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────────────────┐
│  4️⃣ FINAL RESPONSE GENERATION                               │
│     - Join: Simple concatenation                             │
│     - Synthesize: LLM reasoning to combine                   │
│     - Prioritized: Medical advice first                      │
└─────────────────────────────────────────────────────────────┘
    ↓
Final Response
```

## 📦 Components

### 1. State Management (`state.py`)
```python
class AgentState(TypedDict):
    input: str
    conversation_history: List[Dict[str, str]]
    profile_data: Dict[str, Any]
    agents: List[str]
    execution_type: str  # "parallel" | "sequential"
    dependency_type: str  # "independent" | "conditional" | "reasoning_required"
    agent_results: Dict[str, Dict[str, Any]]
    final_response: str
    aggregation_strategy: str
```

### 2. Intent Classifier (`intent_classifier.py`)
- Uses Gemma 3 4B via DeepInfra
- Analyzes query with conversation context
- Returns: agents list, execution_type, dependency_type

**Example Classification:**
```json
{
  "agents": ["weather", "transport"],
  "execution_type": "parallel",
  "dependency_type": "independent"
}
```

### 3. Agent Executor (`agent_executor.py`)
- Parallel execution: `asyncio.gather()` for concurrent agent runs
- Sequential execution: Ordered execution with conditional logic
- Error handling: Graceful degradation per agent

**Parallel Example:**
```python
# Weather + Music query → Both agents run simultaneously
tasks = [weather_agent.execute(), general_agent.execute()]
results = await asyncio.gather(*tasks)
```

**Sequential Example:**
```python
# Medical → Transport (conditional)
medical_result = await medical_agent.execute()
if medical_result["severity"] == "emergency":
    transport_result = await transport_agent.execute()
```

### 4. Aggregation Strategy Decider (`aggregation_strategy.py`)
- Uses Gemma 3 4B to decide aggregation approach
- Strategies:
  - **join**: Independent outputs → concatenate
  - **synthesize**: Related outputs → LLM reasoning
  - **prioritized_synthesis**: Medical priority → safety first

### 5. Response Generator (`response_generator.py`)
- Implements all three aggregation strategies
- Elderly-friendly language
- Proper formatting and tone

### 6. Master Orchestrator (`orchestrator.py`)
- Coordinates entire pipeline
- Async/sync compatibility
- Comprehensive error handling

## 🚀 Usage

### Basic Usage

```python
from async_orchestrator import AsyncOrchestrator
from agents.medical_triage_agent import MedicalTriageAgent
from agents.weather_agent import WeatherAgent
from agents.transport_agent import TransportAgent
from agents.general_agent import GeneralAgent

# Initialize orchestrator
orchestrator = AsyncOrchestrator(
    medical_agent=MedicalTriageAgent(),
    weather_agent=WeatherAgent(),
    transport_agent=TransportAgent(),
    general_agent=GeneralAgent(),
    emergency_handler=EmergencyHandler()
)

# Run async pipeline
result = await orchestrator.run_pipeline(
    user_input="What's the weather and play some music",
    conversation_history=[],
    profile_data={"name": "Ramesh", "address_area": "Chennai"}
)

print(result["final_response"])
```

### Synchronous Usage

```python
from async_orchestrator import run_orchestrator_sync

# Use from sync code (Flask, etc.)
result = run_orchestrator_sync(
    orchestrator=orchestrator,
    user_input="I have chest pain",
    conversation_history=[],
    profile_data={"name": "Lakshmi", "age": 68}
)
```

### Integration with Existing Agents

```python
from async_orchestrator.agent_adapters import create_adapted_agents

# Wrap existing agents
adapted_agents = create_adapted_agents(
    medical_agent=your_medical_agent,
    weather_agent=your_weather_agent,
    transport_agent=your_transport_agent,
    general_agent=your_general_agent,
    emergency_handler=your_emergency_handler
)

# Use adapted agents in orchestrator
orchestrator = AsyncOrchestrator(**adapted_agents)
```

## 📊 Execution Modes

### Parallel Execution
**When:** Agents are independent
**Example:** "What's the weather and play some music"

```python
# Both agents run simultaneously
agents: ["weather", "general"]
execution_type: "parallel"
dependency_type: "independent"
```

### Sequential Execution
**When:** One agent depends on another
**Example:** "I have fever, should I go to hospital?"

```python
# Medical first, then transport if needed
agents: ["medical", "transport"]
execution_type: "sequential"
dependency_type: "conditional"
```

### Reasoning Required
**When:** Outputs need synthesis
**Example:** "I have diabetes, what should I eat and what's the weather?"

```python
agents: ["medical", "weather"]
execution_type: "sequential"
dependency_type: "reasoning_required"
aggregation_strategy: "synthesize"
```

## 🎯 Aggregation Strategies

### 1. Join (Simple Concatenation)
```
Weather: 28°C, sunny
Music: Playing "Raga Bhairavi"
```

### 2. Synthesize (LLM Reasoning)
```
It's a pleasant 28°C and sunny today - perfect weather for a walk! 
I've also started playing some calming classical music for you.
```

### 3. Prioritized Synthesis (Medical First)
```
⚠️ IMPORTANT: Your chest pain requires immediate medical attention. 
Please call emergency services or have someone take you to the hospital.

I've also prepared cab booking options for you:
- Uber: [link]
- Ola: [link]
```

## 🔧 Configuration

### Environment Variables
```bash
# Required
DEEPINFRA_API_KEY=your_deepinfra_api_key

# Optional (for specific agents)
MAPBOX_API_KEY=your_mapbox_key
SARVAM_API_KEY=your_sarvam_key
```

### Logging
```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
```

## 📈 Performance

### Parallel Execution Benefits
- **2 agents**: ~50% faster than sequential
- **3 agents**: ~66% faster than sequential
- **4 agents**: ~75% faster than sequential

### Example Timings
```
Sequential (3 agents): 4.5s
Parallel (3 agents):   1.8s
Speedup:              2.5x
```

## 🧪 Testing

```bash
# Run example usage
cd langgraph_version/async_orchestrator
python example_usage.py

# Run with your agents
python -c "
from orchestrator import AsyncOrchestrator
import asyncio

async def test():
    orchestrator = AsyncOrchestrator(...)
    result = await orchestrator.run_pipeline('test query')
    print(result)

asyncio.run(test())
"
```

## 🔍 Debugging

Enable detailed logging:
```python
import logging
logging.getLogger("async_orchestrator").setLevel(logging.DEBUG)
```

Check pipeline steps:
```python
result = await orchestrator.run_pipeline(...)
print(result["metadata"]["agents_used"])
print(result["metadata"]["execution_type"])
print(result["metadata"]["aggregation_strategy"])
```

## 🚨 Error Handling

The orchestrator handles errors gracefully:
- Agent failures don't crash the pipeline
- Fallback responses for each stage
- Detailed error metadata in results

```python
result = await orchestrator.run_pipeline(...)
if not result["success"]:
    print(f"Error: {result['error']}")
    print(f"Failed at: {result['metadata']['error_step']}")
```

## 🎓 Best Practices

1. **Use Parallel When Possible**: Independent agents benefit from concurrency
2. **Profile Data**: Always provide elder profile for personalized responses
3. **Conversation History**: Include recent context for better routing
4. **Error Handling**: Check `result["success"]` before using response
5. **Logging**: Enable INFO level for production monitoring

## 📚 API Reference

### AsyncOrchestrator

#### `__init__(medical_agent, weather_agent, transport_agent, general_agent, emergency_handler)`
Initialize orchestrator with agent instances.

#### `async run_pipeline(user_input, conversation_history, profile_data) -> Dict`
Run complete orchestration pipeline.

**Returns:**
```python
{
    "success": bool,
    "final_response": str,
    "metadata": {
        "agents_used": List[str],
        "execution_type": str,
        "dependency_type": str,
        "aggregation_strategy": str,
        "agent_results": Dict
    }
}
```

### Helper Functions

#### `run_orchestrator_sync(orchestrator, user_input, conversation_history, profile_data) -> Dict`
Synchronous wrapper for async pipeline.

## 🤝 Contributing

To add a new agent:

1. Create agent class with `process()` method
2. Create adapter in `agent_adapters.py`
3. Add to orchestrator initialization
4. Update intent classifier prompt with new agent

## 📄 License

Part of the Health Companion LangGraph project.

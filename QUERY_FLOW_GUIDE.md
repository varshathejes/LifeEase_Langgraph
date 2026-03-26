# Query Flow Guide - Complete Journey from Input to Response

This document explains how a user query flows through the entire system, from the moment it arrives until the final response is generated.

---

## 📋 Table of Contents
1. [Overview](#overview)
2. [File Structure](#file-structure)
3. [Complete Flow Diagram](#complete-flow-diagram)
4. [Detailed Step-by-Step Flow](#detailed-step-by-step-flow)
5. [Scenario Examples](#scenario-examples)

---

## Overview

The overall flow of the system consists of the following key steps:

### Step 1: User Input Processing
The system receives the user's text input and gathers relevant conversation history. This sets up the necessary context for the entire processing pipeline.

### Step 2: Intent Classification
An AI classifier analyzes the user's request to identify their needs. It selects the appropriate specialized agents and determines if they should run simultaneously or in sequence.

### Step 3: Agent Execution
The selected agents (e.g., Medical, Transport, Weather) independently perform their specific tasks. They execute their logic and generate individual responses based on the query.

### Step 4: Output Aggregation
The system collects the results from all the active agents. It intelligently decides how to combine these different pieces of information into a unified format.

### Step 5: Final Response Delivery
A finalized, cohesive response is generated and delivered to the user. If required, this text is also converted into an audio format for voice playback.

---

## File Structure

```
langgraph_version/
├── app_async_orchestrator.py          # Flask API entry point
├── async_orchestrator/
│   ├── orchestrator.py                # Master orchestrator (coordinates everything)
│   ├── intent_classifier.py           # Gemma 3 4B - decides agents & execution type
│   ├── agent_executor.py              # Runs agents in parallel or sequential
│   ├── aggregation_strategy.py        # Decides how to combine results
│   ├── response_generator.py          # Generates final response
│   ├── agent_adapters.py              # Wraps agents in standard interface
│   └── state.py                       # State structure definition
└── graph/
    └── agents/                        # Individual agent implementations
        ├── medical_agent.py
        ├── weather_agent.py
        ├── transport_agent.py
        └── general_agent.py
```

---

## Complete Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         USER QUERY                               │
│                    "I have fever and need a cab"                 │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  1. FLASK APP (app_async_orchestrator.py)                       │
│     - Receives POST request at /process_text                     │
│     - Extracts user input and conversation history               │
│     - Calls orchestrator.run_pipeline()                          │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  2. ORCHESTRATOR (orchestrator.py)                              │
│     - Initializes AgentState with user input                     │
│     - Coordinates the 4-step pipeline                            │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  STEP 1: INTENT CLASSIFICATION (intent_classifier.py)           │
│     - Calls Gemma 3 4B via DeepInfra API                        │
│     - Analyzes query + conversation history                      │
│     - Returns JSON:                                              │
│       {                                                          │
│         "agents": ["medical", "transport"],                      │
│         "execution_type": "sequential"                           │
│       }                                                          │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  STEP 2: AGENT EXECUTION (agent_executor.py)                    │
│                                                                  │
│  IF execution_type == "parallel":                               │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  - Uses asyncio.gather()                                  │  │
│  │  - All agents run simultaneously                          │  │
│  │  - Results collected when all complete                    │  │
│  │                                                            │  │
│  │  Example:                                                  │  │
│  │  ┌─────────────┐    ┌─────────────┐                      │  │
│  │  │   Weather   │    │  Transport  │  (run at same time)  │  │
│  │  │    Agent    │    │    Agent    │                      │  │
│  │  └─────────────┘    └─────────────┘                      │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                  │
│  IF execution_type == "sequential":                             │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  - Agents run one after another                           │  │
│  │  - Each agent can use previous results                    │  │
│  │                                                            │  │
│  │  Example:                                                  │  │
│  │  ┌─────────────┐         ┌─────────────┐                 │  │
│  │  │   Medical   │  ────>  │  Transport  │                 │  │
│  │  │    Agent    │         │    Agent    │                 │  │
│  │  └─────────────┘         └─────────────┘                 │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                  │
│  Each agent:                                                     │
│  1. Receives query + profile + history + previous results       │
│  2. Processes through agent_adapters.py wrapper                 │
│  3. Calls actual agent (medical_agent.py, etc.)                 │
│  4. Returns standardized result:                                │
│     {                                                            │
│       "agent_name": "medical",                                   │
│       "response": "You have fever symptoms...",                  │
│       "structured_data": {...},                                  │
│       "success": true                                            │
│     }                                                            │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  STEP 3: AGGREGATION STRATEGY (aggregation_strategy.py)        │
│     - Analyzes all agent results                                 │
│     - Decides combination strategy:                              │
│       • "join" - Simple concatenation                            │
│       • "synthesize" - AI combines with reasoning                │
│       • "prioritized_synthesis" - Prioritize important agents    │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  STEP 4: RESPONSE GENERATION (response_generator.py)            │
│     - Takes all agent results + aggregation strategy             │
│     - Generates coherent final response                          │
│     - Returns to orchestrator                                    │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  ORCHESTRATOR (orchestrator.py)                                 │
│     - Receives final response                                    │
│     - Packages result with metadata                              │
│     - Returns to Flask app                                       │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  FLASK APP (app_async_orchestrator.py)                          │
│     - Receives orchestrator result                               │
│     - Generates audio if needed (TTS)                            │
│     - Returns JSON response to user                              │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      FINAL RESPONSE                              │
│  {                                                               │
│    "response": "You have fever symptoms. I've booked a cab...",  │
│    "audio": "data:audio/wav;base64,...",                         │
│    "language": "en-IN",                                          │
│    "processing_info": {                                          │
│      "agents_used": ["medical", "transport"],                    │
│      "execution_type": "sequential"                              │
│    }                                                             │
│  }                                                               │
└─────────────────────────────────────────────────────────────────┘
```

---

## Detailed Step-by-Step Flow

### Step 1: User Input → Flask App
**File:** `app_async_orchestrator.py`

```python
@app.route("/process_text", methods=["POST"])
def process_text():
    user_text = request.json.get("text")
    conversation_history = get_conversation_history()
    
    # Call orchestrator
    result = run_orchestrator_sync(
        orchestrator,
        user_input=user_text,
        conversation_history=conversation_history
    )
```

**What happens:**
- Flask receives HTTP POST request
- Extracts user text and conversation history from session
- Calls the orchestrator's main pipeline

---

### Step 2: Orchestrator Initialization
**File:** `orchestrator.py`

```python
async def run_pipeline(self, user_input, conversation_history, profile_data):
    # Initialize state
    state = {
        "input": user_input,
        "conversation_history": conversation_history,
        "profile_data": profile_data,
        "agents": [],
        "execution_type": "sequential",
        "agent_results": {},
        "final_response": "",
        "aggregation_strategy": ""
    }
```

**What happens:**
- Creates AgentState dictionary with all necessary data
- This state is passed through all pipeline steps

---

### Step 3: Intent Classification
**File:** `intent_classifier.py`

```python
async def classify_intent(self, state):
    # Build prompt with conversation context
    prompt = self._create_classification_prompt(
        user_input=state["input"],
        context=conversation_history
    )
    
    # Call Gemma 3 4B via DeepInfra
    response = await self._call_llm(prompt)
    
    # Parse JSON response
    classification = {
        "agents": ["medical", "transport"],
        "execution_type": "sequential"
    }
    
    # Update state
    state["agents"] = classification["agents"]
    state["execution_type"] = classification["execution_type"]
```

**What happens:**
- Analyzes user query using Gemma 3 4B LLM
- Determines which agents are needed
- Decides if agents should run in parallel or sequential
- Updates state with routing decisions

**Example Classifications:**
- "I have chest pain" → `["medical"]`, `sequential`
- "Weather and book cab" → `["weather", "transport"]`, `parallel`
- "Fever, need hospital?" → `["medical", "transport"]`, `sequential`

---

### Step 4: Agent Execution
**File:** `agent_executor.py`

#### Parallel Execution:
```python
async def _execute_parallel(self, state, agents):
    # Create tasks for all agents
    tasks = [
        self._execute_single_agent("weather", state),
        self._execute_single_agent("transport", state)
    ]
    
    # Run all simultaneously
    results = await asyncio.gather(*tasks)
    
    return {
        "weather": results[0],
        "transport": results[1]
    }
```

#### Sequential Execution:
```python
async def _execute_sequential(self, state, agents):
    results = {}
    
    # Run agents one by one
    for agent_name in agents:
        result = await self._execute_single_agent(
            agent_name, 
            state, 
            previous_results=results  # Can use previous outputs
        )
        results[agent_name] = result
    
    return results
```

**What happens:**
- Routes to parallel or sequential execution based on state
- Each agent receives: query, profile, history, previous results
- Agents are wrapped by `agent_adapters.py` for standardization
- Returns dictionary of all agent results

---

### Step 5: Single Agent Execution
**File:** `agent_executor.py` → `agent_adapters.py` → `agents/*.py`

```python
async def _execute_single_agent(self, agent_name, state, previous_results):
    agent = self.agents[agent_name]  # Get agent instance
    
    agent_input = {
        "query": state["input"],
        "profile": state["profile_data"],
        "conversation_history": state["conversation_history"],
        "previous_results": previous_results
    }
    
    # Run agent (wrapped in async)
    result = await asyncio.to_thread(agent.execute, agent_input)
    
    return result
```

**Agent Adapter Flow:**
```python
# agent_adapters.py
class MedicalAgentAdapter:
    def execute(self, input_data):
        # Call actual agent
        response = self.agent.process(
            query=input_data["query"],
            profile=input_data["profile"]
        )
        
        # Standardize output
        return {
            "agent_name": "medical",
            "response": response["text"],
            "structured_data": response["data"],
            "success": True
        }
```

**What happens:**
- Agent adapter wraps the actual agent implementation
- Converts input to agent-specific format
- Calls the real agent (medical_agent.py, weather_agent.py, etc.)
- Standardizes output format for consistency

---

### Step 6: Aggregation Strategy Decision
**File:** `aggregation_strategy.py`

```python
async def decide_aggregation_strategy(self, state):
    agents = state["agents"]
    results = state["agent_results"]
    
    # Analyze results
    if len(agents) == 1:
        return "direct"
    elif all_independent(results):
        return "join"
    else:
        return "synthesize"
```

**Strategies:**
- **direct**: Single agent, use response as-is
- **join**: Multiple independent results, concatenate
- **synthesize**: Complex results, use AI to combine intelligently

---

### Step 7: Final Response Generation
**File:** `response_generator.py`

```python
async def generate_final_response(self, state, strategy):
    agent_results = state["agent_results"]
    
    if strategy == "direct":
        # Single agent
        final_response = agent_results[agents[0]]["response"]
    
    elif strategy == "join":
        # Simple concatenation
        responses = [r["response"] for r in agent_results.values()]
        final_response = "\n\n".join(responses)
    
    elif strategy == "synthesize":
        # AI synthesis
        final_response = await self._synthesize_with_llm(agent_results)
    
    state["final_response"] = final_response
    return state
```

**What happens:**
- Takes all agent results
- Applies aggregation strategy
- Generates coherent final response
- Updates state with final response

---

### Step 8: Return to Flask App
**File:** `orchestrator.py` → `app_async_orchestrator.py`

```python
# orchestrator.py returns:
return {
    "success": True,
    "final_response": state["final_response"],
    "metadata": {
        "agents_used": state["agents"],
        "execution_type": state["execution_type"],
        "aggregation_strategy": state["aggregation_strategy"]
    }
}

# Flask app processes:
result = orchestrator.run_pipeline(...)

# Generate audio if needed
audio_url = generate_audio(result["final_response"])

# Return to user
return jsonify({
    "response": result["final_response"],
    "audio": audio_url,
    "processing_info": result["metadata"]
})
```

---

## Scenario Examples

### Scenario 1: Single Agent Query
**Query:** "I have chest pain"

```
Flow:
1. Flask receives query
2. Orchestrator initializes state
3. Intent Classifier → agents: ["medical"], execution: "sequential"
4. Agent Executor → runs medical agent only
5. Medical agent processes query
6. Aggregation → strategy: "direct" (single agent)
7. Response Generator → uses medical response as-is
8. Flask returns response with audio

Files touched:
app_async_orchestrator.py
→ orchestrator.py
  → intent_classifier.py (Gemma 3 4B API call)
  → agent_executor.py
    → agent_adapters.py
      → medical_agent.py
  → aggregation_strategy.py
  → response_generator.py
→ app_async_orchestrator.py (TTS generation)
```

---

### Scenario 2: Parallel Multi-Agent Query
**Query:** "What's the weather and book me a cab"

```
Flow:
1. Flask receives query
2. Orchestrator initializes state
3. Intent Classifier → agents: ["weather", "transport"], execution: "parallel"
4. Agent Executor → runs BOTH agents simultaneously using asyncio.gather()
   ├─ Weather agent (runs in parallel)
   └─ Transport agent (runs in parallel)
5. Both agents complete, results collected
6. Aggregation → strategy: "join" (independent results)
7. Response Generator → concatenates both responses
8. Flask returns combined response

Files touched:
app_async_orchestrator.py
→ orchestrator.py
  → intent_classifier.py (Gemma 3 4B API call)
  → agent_executor.py (parallel execution)
    ├─ agent_adapters.py → weather_agent.py
    └─ agent_adapters.py → transport_agent.py
  → aggregation_strategy.py
  → response_generator.py
→ app_async_orchestrator.py (TTS generation)

Time saved: ~50% faster than sequential!
```

---

### Scenario 3: Sequential Multi-Agent Query
**Query:** "I have fever, should I go to hospital?"

```
Flow:
1. Flask receives query
2. Orchestrator initializes state
3. Intent Classifier → agents: ["medical", "transport"], execution: "sequential"
4. Agent Executor → runs agents one by one
   Step 1: Medical agent analyzes fever
   Step 2: Transport agent uses medical result to suggest hospital transport
5. Aggregation → strategy: "synthesize" (dependent results)
6. Response Generator → AI combines both responses intelligently
7. Flask returns synthesized response

Files touched:
app_async_orchestrator.py
→ orchestrator.py
  → intent_classifier.py (Gemma 3 4B API call)
  → agent_executor.py (sequential execution)
    → agent_adapters.py → medical_agent.py (first)
    → agent_adapters.py → transport_agent.py (second, uses medical result)
  → aggregation_strategy.py
  → response_generator.py (LLM synthesis)
→ app_async_orchestrator.py (TTS generation)
```

---

### Scenario 4: Complex Multi-Agent Query
**Query:** "Play relaxing music, tell me the weather, and book a cab to the park"

```
Flow:
1. Flask receives query
2. Orchestrator initializes state
3. Intent Classifier → agents: ["general", "weather", "transport"], execution: "parallel"
4. Agent Executor → runs ALL THREE agents simultaneously
   ├─ General agent (music)
   ├─ Weather agent
   └─ Transport agent (cab booking)
5. All three complete, results collected
6. Aggregation → strategy: "synthesize" (multiple independent results)
7. Response Generator → AI creates coherent response combining all three
8. Flask returns synthesized response

Files touched:
app_async_orchestrator.py
→ orchestrator.py
  → intent_classifier.py (Gemma 3 4B API call)
  → agent_executor.py (parallel execution)
    ├─ agent_adapters.py → general_agent.py
    ├─ agent_adapters.py → weather_agent.py
    └─ agent_adapters.py → transport_agent.py
  → aggregation_strategy.py
  → response_generator.py (LLM synthesis)
→ app_async_orchestrator.py (TTS generation)

Time saved: ~66% faster than sequential!
```

---

## Key Takeaways

1. **Every query goes through the same 4-step pipeline:**
   - Intent Classification
   - Agent Execution
   - Aggregation Strategy
   - Response Generation

2. **Parallel execution is automatic:**
   - Gemma 3 4B decides if agents can run in parallel
   - No manual configuration needed

3. **State flows through all components:**
   - AgentState dictionary carries all data
   - Each step updates and passes it forward

4. **Agents are standardized:**
   - Agent adapters ensure consistent interface
   - Easy to add new agents

5. **Response quality is maintained:**
   - Aggregation strategy ensures coherent output
   - AI synthesis for complex multi-agent results

---

## Performance Benefits

| Scenario | Sequential Time | Parallel Time | Improvement |
|----------|----------------|---------------|-------------|
| Single agent | 2s | 2s | 0% |
| 2 agents (independent) | 4s | 2s | 50% |
| 3 agents (independent) | 6s | 2s | 66% |
| 2 agents (dependent) | 4s | 4s | 0% (must be sequential) |

---

**Last Updated:** March 2026

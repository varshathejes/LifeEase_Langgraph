# Async Orchestrator - Architecture Diagrams

## System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         USER INPUT                                   │
│                    "What's the weather and                           │
│                     play some music"                                 │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                  ASYNC ORCHESTRATOR PIPELINE                         │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────┐   │
│  │  STEP 1: INTENT CLASSIFICATION (Gemma 3 4B)                │   │
│  │  ─────────────────────────────────────────────────────────  │   │
│  │  Input: Query + Conversation History                        │   │
│  │  Output: {                                                  │   │
│  │    "agents": ["weather", "general"],                        │   │
│  │    "execution_type": "parallel",                            │   │
│  │    "dependency_type": "independent"                         │   │
│  │  }                                                          │   │
│  └────────────────────────────────────────────────────────────┘   │
│                             │                                        │
│                             ▼                                        │
│  ┌────────────────────────────────────────────────────────────┐   │
│  │  STEP 2: AGENT EXECUTION                                    │   │
│  │  ─────────────────────────────────────────────────────────  │   │
│  │                                                             │   │
│  │  PARALLEL MODE (asyncio.gather):                           │   │
│  │  ┌──────────────┐        ┌──────────────┐                 │   │
│  │  │   Weather    │        │   General    │                 │   │
│  │  │    Agent     │        │    Agent     │                 │   │
│  │  │              │        │              │                 │   │
│  │  │  28°C sunny  │        │ Playing music│                 │   │
│  │  └──────────────┘        └──────────────┘                 │   │
│  │         │                        │                         │   │
│  │         └────────────┬───────────┘                         │   │
│  │                      ▼                                     │   │
│  │              agent_results = {                             │   │
│  │                "weather": {...},                           │   │
│  │                "general": {...}                            │   │
│  │              }                                             │   │
│  └────────────────────────────────────────────────────────────┘   │
│                             │                                        │
│                             ▼                                        │
│  ┌────────────────────────────────────────────────────────────┐   │
│  │  STEP 3: AGGREGATION STRATEGY DECISION (Gemma 3 4B)        │   │
│  │  ─────────────────────────────────────────────────────────  │   │
│  │  Analyzes agent outputs and decides:                       │   │
│  │  → "join" (independent outputs)                            │   │
│  │  → "synthesize" (related outputs)                          │   │
│  │  → "prioritized_synthesis" (medical priority)              │   │
│  │                                                             │   │
│  │  Decision: "join"                                          │   │
│  └────────────────────────────────────────────────────────────┘   │
│                             │                                        │
│                             ▼                                        │
│  ┌────────────────────────────────────────────────────────────┐   │
│  │  STEP 4: FINAL RESPONSE GENERATION                          │   │
│  │  ─────────────────────────────────────────────────────────  │   │
│  │  Strategy: join                                             │   │
│  │  Output: "It's 28°C and sunny today. I've started          │   │
│  │           playing some music for you."                      │   │
│  └────────────────────────────────────────────────────────────┘   │
│                                                                      │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      FINAL RESPONSE                                  │
│  "It's 28°C and sunny today. I've started playing some music."      │
└─────────────────────────────────────────────────────────────────────┘
```

## Parallel vs Sequential Execution

### Parallel Execution (Independent Agents)

```
Query: "What's the weather and play music"

┌─────────────────────────────────────────────────────────┐
│  Intent Classification                                   │
│  ─────────────────────────────────────────────────────  │
│  agents: ["weather", "general"]                         │
│  execution_type: "parallel"                             │
│  dependency_type: "independent"                         │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
        ┌────────────────┴────────────────┐
        │                                  │
        ▼                                  ▼
┌──────────────┐                  ┌──────────────┐
│   Weather    │                  │   General    │
│    Agent     │                  │    Agent     │
│              │                  │              │
│  Executes    │                  │  Executes    │
│  in parallel │                  │  in parallel │
│              │                  │              │
│  Time: 1.5s  │                  │  Time: 1.5s  │
└──────────────┘                  └──────────────┘
        │                                  │
        └────────────────┬─────────────────┘
                         │
                         ▼
                Total Time: 1.5s
              (vs 3.0s sequential)
```

### Sequential Execution (Dependent Agents)

```
Query: "I have chest pain, book me a cab"

┌─────────────────────────────────────────────────────────┐
│  Intent Classification                                   │
│  ─────────────────────────────────────────────────────  │
│  agents: ["medical", "transport"]                       │
│  execution_type: "sequential"                           │
│  dependency_type: "conditional"                         │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
                 ┌──────────────┐
                 │   Medical    │
                 │    Agent     │
                 │              │
                 │  Assesses    │
                 │  severity    │
                 │              │
                 │  Result:     │
                 │  "emergency" │
                 └──────┬───────┘
                        │
                        ▼
              ┌─────────────────┐
              │ Conditional      │
              │ Logic:           │
              │ If emergency →   │
              │ run transport    │
              └────────┬─────────┘
                       │
                       ▼
                ┌──────────────┐
                │  Transport   │
                │    Agent     │
                │              │
                │  Books cab   │
                │  to hospital │
                └──────────────┘
```

## Aggregation Strategies

### Strategy 1: Join (Simple Concatenation)

```
Agent Outputs:
┌──────────────────────────────────────┐
│ Weather: "28°C, sunny"               │
│ General: "Playing classical music"   │
└──────────────────────────────────────┘
                │
                ▼
        ┌───────────────┐
        │  JOIN         │
        │  Strategy     │
        └───────┬───────┘
                │
                ▼
┌──────────────────────────────────────┐
│ Final Response:                      │
│ "28°C, sunny.                        │
│  Playing classical music."           │
└──────────────────────────────────────┘
```

### Strategy 2: Synthesize (LLM Reasoning)

```
Agent Outputs:
┌──────────────────────────────────────┐
│ Weather: "28°C, sunny"               │
│ General: "Playing classical music"   │
└──────────────────────────────────────┘
                │
                ▼
        ┌───────────────┐
        │  SYNTHESIZE   │
        │  (Gemma 3 4B) │
        └───────┬───────┘
                │
                ▼
┌──────────────────────────────────────┐
│ Final Response:                      │
│ "It's a beautiful sunny day at 28°C!│
│  Perfect weather to enjoy some       │
│  classical music. I've started       │
│  playing for you."                   │
└──────────────────────────────────────┘
```

### Strategy 3: Prioritized Synthesis (Medical First)

```
Agent Outputs:
┌──────────────────────────────────────┐
│ Medical: "Chest pain - emergency!"   │
│ Transport: "Cab booking links"       │
└──────────────────────────────────────┘
                │
                ▼
        ┌───────────────┐
        │  PRIORITIZED  │
        │  SYNTHESIS    │
        │  (Medical 1st)│
        └───────┬───────┘
                │
                ▼
┌──────────────────────────────────────┐
│ Final Response:                      │
│ "⚠️ IMPORTANT: Your chest pain       │
│  requires immediate medical          │
│  attention. Please call emergency    │
│  services.                           │
│                                      │
│  I've also prepared cab options:    │
│  - Uber: [link]                     │
│  - Ola: [link]"                     │
└──────────────────────────────────────┘
```

## State Flow Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    INITIAL STATE                             │
│  {                                                           │
│    input: "query",                                           │
│    conversation_history: [],                                 │
│    profile_data: {},                                         │
│    agents: [],                    ← Empty                    │
│    execution_type: "",            ← Empty                    │
│    dependency_type: "",           ← Empty                    │
│    agent_results: {},             ← Empty                    │
│    final_response: "",            ← Empty                    │
│    aggregation_strategy: ""       ← Empty                    │
│  }                                                           │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│              AFTER INTENT CLASSIFICATION                     │
│  {                                                           │
│    input: "query",                                           │
│    conversation_history: [],                                 │
│    profile_data: {},                                         │
│    agents: ["weather", "general"], ← Populated               │
│    execution_type: "parallel",     ← Populated               │
│    dependency_type: "independent", ← Populated               │
│    agent_results: {},                                        │
│    final_response: "",                                       │
│    aggregation_strategy: ""                                  │
│  }                                                           │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                AFTER AGENT EXECUTION                         │
│  {                                                           │
│    input: "query",                                           │
│    conversation_history: [],                                 │
│    profile_data: {},                                         │
│    agents: ["weather", "general"],                           │
│    execution_type: "parallel",                               │
│    dependency_type: "independent",                           │
│    agent_results: {                ← Populated               │
│      "weather": {...},                                       │
│      "general": {...}                                        │
│    },                                                        │
│    final_response: "",                                       │
│    aggregation_strategy: ""                                  │
│  }                                                           │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│          AFTER AGGREGATION DECISION                          │
│  {                                                           │
│    input: "query",                                           │
│    conversation_history: [],                                 │
│    profile_data: {},                                         │
│    agents: ["weather", "general"],                           │
│    execution_type: "parallel",                               │
│    dependency_type: "independent",                           │
│    agent_results: {                                          │
│      "weather": {...},                                       │
│      "general": {...}                                        │
│    },                                                        │
│    final_response: "",                                       │
│    aggregation_strategy: "join"    ← Populated               │
│  }                                                           │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│              AFTER RESPONSE GENERATION                       │
│  {                                                           │
│    input: "query",                                           │
│    conversation_history: [],                                 │
│    profile_data: {},                                         │
│    agents: ["weather", "general"],                           │
│    execution_type: "parallel",                               │
│    dependency_type: "independent",                           │
│    agent_results: {                                          │
│      "weather": {...},                                       │
│      "general": {...}                                        │
│    },                                                        │
│    final_response: "It's 28°C..." ← Populated                │
│    aggregation_strategy: "join"                              │
│  }                                                           │
└─────────────────────────────────────────────────────────────┘
```

## Component Interaction

```
┌──────────────────────────────────────────────────────────────┐
│                    AsyncOrchestrator                          │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  run_pipeline(input, history, profile)                 │ │
│  └────────────────────────────────────────────────────────┘ │
│                           │                                   │
│                           ▼                                   │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  IntentClassifier                                       │ │
│  │  ─────────────────────────────────────────────────────  │ │
│  │  classify_intent() → agents, execution_type            │ │
│  │  Uses: Gemma 3 4B via DeepInfra                        │ │
│  └────────────────────────────────────────────────────────┘ │
│                           │                                   │
│                           ▼                                   │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  AgentExecutor                                          │ │
│  │  ─────────────────────────────────────────────────────  │ │
│  │  execute_agents() → agent_results                      │ │
│  │  ├─ _execute_parallel() (asyncio.gather)              │ │
│  │  └─ _execute_sequential() (ordered)                   │ │
│  └────────────────────────────────────────────────────────┘ │
│                           │                                   │
│                           ▼                                   │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  AggregationStrategyDecider                             │ │
│  │  ─────────────────────────────────────────────────────  │ │
│  │  decide_aggregation_strategy() → strategy              │ │
│  │  Uses: Gemma 3 4B via DeepInfra                        │ │
│  └────────────────────────────────────────────────────────┘ │
│                           │                                   │
│                           ▼                                   │
│  ┌────────────────────────────────────────────────────────┐ │
│  │  ResponseGenerator                                      │ │
│  │  ─────────────────────────────────────────────────────  │ │
│  │  generate_final_response() → final_response            │ │
│  │  ├─ _join_responses()                                  │ │
│  │  ├─ _synthesize_responses() (Gemma 3 4B)              │ │
│  │  └─ _prioritized_synthesis() (Gemma 3 4B)             │ │
│  └────────────────────────────────────────────────────────┘ │
│                                                               │
└──────────────────────────────────────────────────────────────┘
```

## Performance Comparison

```
SEQUENTIAL EXECUTION
────────────────────────────────────────────────────────
Agent 1: ████████████████ (1.5s)
Agent 2:                 ████████████████ (1.5s)
Agent 3:                                 ████████████████ (1.5s)
────────────────────────────────────────────────────────
Total:   ████████████████████████████████████████████████ (4.5s)


PARALLEL EXECUTION
────────────────────────────────────────────────────────
Agent 1: ████████████████ (1.5s)
Agent 2: ████████████████ (1.5s)
Agent 3: ████████████████ (1.5s)
────────────────────────────────────────────────────────
Total:   ████████████████ (1.5s)

SPEEDUP: 3.0x faster! 🚀
```

---

**Note:** These diagrams illustrate the async orchestrator architecture and execution flow. The actual implementation uses Python's asyncio for concurrent execution and Gemma 3 4B for intelligent decision-making.

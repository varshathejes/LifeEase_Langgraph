# LifeEase — Codebase Documentation

## Overview

LifeEase is a personal health assistant for elderly and middle-aged users (30–70+).
It handles voice and text input, routes queries to specialized agents, and responds
with both text and audio (TTS).

**Single entry point:** `app_async_orchestrator.py`  
**Run:** `python app_async_orchestrator.py`

---

## Project Structure

```
LifeEase_Langgraph/
├── app_async_orchestrator.py   # Flask app — the only entry point
├── requirements.txt
│
├── agents/                     # All domain agents
│   ├── state.py                # ConversationState — shared data model
│   ├── base_agent.py           # BaseAgent — skeleton every agent inherits
│   ├── medical_triage_agent.py # Detects symptoms, assigns severity
│   ├── weather_agent.py        # Fetches weather via Open-Meteo
│   ├── transport_agent.py      # Generates Uber/Ola/Rapido deep links
│   ├── general_agent.py        # OpenAI chat + YouTube search
│   ├── location_agent.py       # Finds nearby places via maps APIs
│   └── medtrans_agent.py       # Multi-turn medical+transport loop
│
├── async_orchestrator/         # Routing and response pipeline
│   ├── state.py                # AgentState — orchestrator data model
│   ├── orchestrator.py         # AsyncOrchestrator — 4-step pipeline
│   ├── intent_classifier.py    # Gemma 3 4B — decides which agents to run
│   ├── agent_executor.py       # Runs agents in parallel or sequential
│   ├── aggregation_strategy.py # Gemma 3 4B — decides how to combine results
│   ├── response_generator.py   # Produces final response from agent outputs
│   ├── agent_adapters.py       # Bridges ConversationState ↔ AgentState
│   └── __init__.py
│
├── db/
│   ├── profile.py              # Postgres CRUD — profiles + conversation history
│   └── __init__.py
│
└── templates/
    └── index.html              # Frontend UI
```

---

## Environment Variables

Add these to a `.env` file in the project root:

| Variable | Required | Purpose |
|---|---|---|
| `DEEPINFRA_API_KEY` | ✅ | Intent classification, medical triage, MedTrans LLM |
| `SARVAM_API_KEY` | ✅ | Speech-to-Text (STT) and Text-to-Speech (TTS) |
| `OPENAI_API_KEY` | ✅ | GeneralAgent chat + LocationAgent intent extraction |
| `DATABASE_URL` | ✅ | Postgres connection string for profiles + history |
| `MAPBOX_API_KEY` | ✅ | Geocoding for weather and transport agents |
| `SECRET_KEY` | ✅ | Flask session signing key |
| `YOUTUBE_API_KEY` | optional | YouTube search (falls back to `youtube-search` library) |
| `FOURSQUARE_API_KEY` | optional | Location search provider |
| `MAPMYINDIA_API_KEY` | optional | Location search provider |
| `SERPAPI_KEY` | optional | Google Maps scraping for location search |

---

## Request Flow

```
User (text or audio)
        │
        ▼
app_async_orchestrator.py
  ├── STT (Sarvam) if audio
  ├── Load profile from Postgres (db/profile.py)
  ├── Load conversation history from Postgres
  │
  ├── [MedTrans loop active?] ──► MedTransAgent directly
  │
  └── AsyncOrchestrator.run_pipeline()
        │
        ├── 1. IntentClassifier (Gemma 3 4B)
        │      → agents: ["medical", "weather", ...]
        │      → execution_type: "parallel" | "sequential"
        │
        ├── 2. AgentExecutor
        │      parallel  → asyncio.gather(all agents)
        │      sequential → run in order
        │      special   → medical+transport → MedTransAgent (Turn 1)
        │
        ├── 3. AggregationStrategyDecider (Gemma 3 4B)
        │      → "join" | "synthesize" | "prioritized_synthesis"
        │
        └── 4. ResponseGenerator
               → final_response (HTML for display)
               → tts_response (clean text for audio)
        │
        ▼
  TTS (Sarvam bulbul:v3)
  Save messages to Postgres
  Return JSON { response, audio, processing_info }
```

---

## Agents

### `agents/state.py` — ConversationState

The single Pydantic model passed through every agent's `process()` method.

Key fields:

| Field | Type | Purpose |
|---|---|---|
| `user_input` | str | Raw user text |
| `english_text` | str | Translated/normalized text for LLM processing |
| `elder_profile` | dict | Loaded from Postgres — name, age, address, conditions, etc. |
| `conversation_history` | list | Last N messages from Postgres |
| `medical_severity` | str | `none` / `low` / `medium` / `high` / `emergency` |
| `medical_triage_response` | str | LLM-generated triage response |
| `gemma_response` | str | HTML response for display |
| `tts_response` | str | Clean plain-text for TTS |
| `agent_outputs` | dict | Per-agent structured data keyed by agent name |

---

### `agents/base_agent.py` — BaseAgent

Minimal abstract base. Every agent inherits this.

```python
class MyAgent(BaseAgent):
    def __init__(self):
        super().__init__("my_agent")

    def process(self, state: ConversationState) -> ConversationState:
        # do work
        return self.update_state(state, {"gemma_response": "Hello"})
```

Methods:
- `process(state)` — **must implement**
- `update_state(state, updates_dict)` — applies field updates and sets `processing_step`
- `log_info(msg)` / `log_error(msg, error)` — structured logging via Python `logging`

---

### `agents/medical_triage_agent.py` — MedicalTriageAgent

Calls Gemma 3 4B via DeepInfra to classify symptom severity.

**Severity levels:** `NONE` → `LOW` → `MEDIUM` → `HIGH` → `EMERGENCY`

- On `EMERGENCY`: sets `processing_step = "emergency_triage"`, response tells user to stay put
- On `NONE`: returns empty triage, other agents handle the query
- Fallback: if LLM unavailable, returns `severity = "none"` safely

**Model:** `google/gemma-3-4b-it` via DeepInfra

---

### `agents/weather_agent.py` — WeatherAgent

1. Reads `elder_profile.address_area`
2. Geocodes via Mapbox → lat/lon
3. Fetches from Open-Meteo (current or forecast)
4. Detects "tomorrow" / "day after tomorrow" from query text

Returns both `gemma_response` (HTML) and `tts_response` (plain text).

---

### `agents/transport_agent.py` — TransportAgent

1. Extracts destination from query text
2. Geocodes pickup (from profile) and destination via Mapbox
3. Generates deep links for Uber, Ola, Rapido, Namma Yatri
4. Returns HTML with clickable links + clean TTS text

---

### `agents/general_agent.py` — GeneralAgent

Two modes:

**YouTube search** (triggered by entertainment keywords like "play", "song", "music"):
- Generic request + profile has `music_preferences` → uses preferences as query
- Tries YouTube Data API v3 first, falls back to `youtube-search` library
- Returns HTML links for display, short TTS string ("Here are some videos...")

**OpenAI chat** (everything else):
- Uses `gpt-3.5-turbo` with conversation history + elder profile context
- Handles follow-up questions, general knowledge, daily tasks

---

### `agents/location_agent.py` — LocationAgent

1. Reads GPS coordinates from `elder_profile.user_lat` / `user_lng`
2. Extracts place type from query via OpenAI
3. Queries MapMyIndia → Foursquare → Mapbox → Google (SerpAPI) → Nominatim in cascade
4. Returns top 5 nearest results sorted by Haversine distance
5. Handles "where am I?" via reverse geocoding (Nominatim)
6. Supports follow-up questions ("what time does the first one open?")

---

### `agents/medtrans_agent.py` — MedTransAgent

Handles the case where a user has a medical symptom AND wants to book transport.

**Loop lifecycle:**
```
Turn 0 (followup_count=0):
  → Emergency pre-check via MedicalTriageAgent
  → If EMERGENCY: block transport, close loop
  → Else: LLM asks 2-3 symptom-specific follow-up questions

Turn 1-2 (followup_count=1,2):
  → LLM decides: ALLOW_TRANSPORT | BLOCK_TRANSPORT | NEED_FOLLOWUP
  → At followup_count >= 2: forced final decision (no more questions)

ALLOW_TRANSPORT → calls TransportAgent internally, returns ride links
BLOCK_TRANSPORT → warm message, informs caregiver
```

Loop state is stored in Flask session (`medtrans_active`, `medtrans_followup_count`).

**Model:** `google/gemma-3-12b-it` via DeepInfra

---

## Async Orchestrator

### `async_orchestrator/orchestrator.py` — AsyncOrchestrator

4-step async pipeline:

```
run_pipeline(user_input, history, profile)
  → IntentClassifier.classify_intent()
  → AgentExecutor.execute_agents()
  → AggregationStrategyDecider.decide_aggregation_strategy()
  → ResponseGenerator.generate_final_response()
```

`run_orchestrator_sync()` wraps this for Flask's synchronous request handlers using `asyncio.run()`.

---

### `async_orchestrator/intent_classifier.py` — IntentClassifier

Calls Gemma 3 4B to decide:
- Which agents to invoke: `["medical"]`, `["weather", "location"]`, etc.
- Execution type: `"parallel"` (independent) or `"sequential"` (dependent)

Fallback on LLM failure: routes to `["medical"]` sequential (safest default).

**Available agents:** `medical`, `weather`, `transport`, `general`, `location`

---

### `async_orchestrator/agent_executor.py` — AgentExecutor

- **Parallel:** `asyncio.gather()` — all agents run simultaneously
- **Sequential:** agents run in order, each can see previous results
- **Special case:** `medical + transport` → intercepts and routes to `MedTransAgent` (Turn 1)

Sync agents are wrapped with `asyncio.to_thread()` to avoid blocking the event loop.

---

### `async_orchestrator/aggregation_strategy.py` — AggregationStrategyDecider

Calls Gemma 3 4B to pick a strategy:

| Strategy | When | How |
|---|---|---|
| `join` | Single agent, or independent outputs | Simple concatenation |
| `synthesize` | Multiple agents need integration | LLM combines into one response |
| `prioritized_synthesis` | Medical agent involved | Medical advice first, rest secondary |

Short-circuits (skips LLM) for: single agent, medtrans-only, transport-only.

---

### `async_orchestrator/agent_adapters.py` — Adapters

Bridges the two state models:

```
AgentExecutor calls adapter.execute(agent_input: dict)
  → adapter creates ConversationState
  → calls agent.process(state)
  → extracts result back to dict
```

Each agent has a dedicated adapter: `MedicalAgentAdapter`, `WeatherAgentAdapter`,
`TransportAgentAdapter`, `GeneralAgentAdapter`, `LocationAgentAdapter`.

---

## Database (`db/profile.py`)

### Tables

**`user_profiles`** — one row per session

| Column | Type | Notes |
|---|---|---|
| `session_id` | TEXT UNIQUE | Flask session ID |
| `name` | TEXT | |
| `age` | INT | |
| `address` | TEXT | Full address |
| `address_area` | TEXT | City/area for weather geocoding |
| `conditions` | TEXT[] | e.g. `['diabetes', 'hypertension']` |
| `allergies` | TEXT[] | |
| `medications` | JSONB | `[{"name": "Metformin", "dose": "500mg"}]` |
| `baseline_bp` | TEXT | e.g. `"120/80"` |
| `baseline_hr` | INT | |
| `music_prefs` | TEXT | Used by GeneralAgent for YouTube search |

**`conversations`** — append-only message log

| Column | Type | Notes |
|---|---|---|
| `session_id` | TEXT | |
| `role` | TEXT | `"user"` or `"assistant"` |
| `content` | TEXT | Message text |
| `agent` | TEXT | Which agent produced the response |
| `created_at` | TIMESTAMPTZ | |

### Functions

| Function | Purpose |
|---|---|
| `init_db()` | Creates both tables on startup |
| `get_profile(session_id)` | Load profile dict |
| `upsert_profile(session_id, data)` | Create or update profile |
| `get_history(session_id, limit=40)` | Load last N messages (oldest-first) |
| `append_messages(session_id, messages)` | Append new messages |
| `clear_history(session_id)` | Delete all messages for session |

---

## API Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Serve frontend UI |
| GET | `/health` | Health check |
| POST | `/process_text` | Process text input |
| POST | `/process_audio` | Process audio input (multipart) |
| POST | `/new_session` | Start fresh session |
| POST | `/clear_session` | Clear conversation history |
| GET | `/session_info` | Get session ID + message count |
| GET | `/profile` | Get current session's profile |
| POST | `/profile` | Create or update profile |

### `/process_text` request body
```json
{
  "text": "I have a headache",
  "device_location": { "lat": 13.08, "lng": 80.27 }
}
```

### `/process_text` response
```json
{
  "response": "<b>Headache advice...</b>",
  "audio": "data:audio/wav;base64,...",
  "language": "en-IN",
  "processing_info": {
    "agents_used": ["medical"],
    "execution_type": "sequential",
    "aggregation_strategy": "join"
  }
}
```

### `/profile` POST body
```json
{
  "name": "Rajan",
  "age": 68,
  "address": "Anna Nagar, Chennai",
  "address_area": "Chennai",
  "conditions": ["diabetes", "hypertension"],
  "allergies": ["penicillin"],
  "medications": [{"name": "Metformin", "dose": "500mg"}],
  "baseline_bp": "130/85",
  "baseline_hr": 72,
  "music_preferences": "Ilayaraja Tamil songs"
}
```

---

## TTS Rules

The system maintains two response strings:

- `gemma_response` / `final_response` — HTML with links, bold text, line breaks (for display)
- `tts_response` — plain text only, no HTML, no URLs (for Sarvam TTS)

Priority for TTS audio:
1. Use `tts_response` from agent if set (transport links, YouTube results)
2. Fall back to `clean_for_tts(final_response)` which strips HTML/URLs

---

## MedTrans Loop — Detailed Flow

```
User: "I have stomach pain and need a cab"
  → IntentClassifier: agents=["medical","transport"], type="sequential"
  → AgentExecutor: intercepts → MedTransAgent.process(followup_count=0)
    → MedicalTriageAgent pre-check: severity="medium" (not emergency)
    → LLM: NEED_FOLLOWUP → "Where is the pain? Is it sharp or dull?"
  → Flask: session["medtrans_active"]=True, followup_count=1
  → Response sent to user

User: "It's in my lower stomach, dull ache since morning"
  → Flask detects medtrans_active=True
  → MedTransAgent.process(followup_count=1)
    → LLM: ALLOW_TRANSPORT → TransportAgent called internally
  → session["medtrans_active"]=False
  → Response: reassurance + Uber/Ola/Rapido links
```

---

## Adding a New Agent

1. Create `agents/my_agent.py` inheriting `BaseAgent`
2. Implement `process(state: ConversationState) -> ConversationState`
3. Add an adapter in `async_orchestrator/agent_adapters.py`
4. Register in `create_adapted_agents()` in `agent_adapters.py`
5. Pass to `AsyncOrchestrator` and `AgentExecutor` in `app_async_orchestrator.py`
6. Add the agent name + description to `IntentClassifier._create_classification_prompt()`

```python
# agents/my_agent.py
from agents.base_agent import BaseAgent
from agents.state import ConversationState

class MyAgent(BaseAgent):
    def __init__(self):
        super().__init__("my_agent")

    def process(self, state: ConversationState) -> ConversationState:
        response = "My agent response"
        return self.update_state(state, {
            "gemma_response": response,
            "tts_response": response,
            "agent_outputs": {**state.agent_outputs, "my_agent": {"done": True}}
        })
```

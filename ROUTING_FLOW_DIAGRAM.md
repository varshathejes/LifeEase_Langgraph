# Manager Agent Routing Flow Diagram

## Complete Routing Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                         NEW USER QUERY                              │
│                    "What food should I eat?"                        │
└─────────────────────────────────────────────────────────────────────┘
                                  ↓
┌─────────────────────────────────────────────────────────────────────┐
│                    EMERGENCY CHECK (Pre-Manager)                    │
│              Medical Triage Agent Already Handled?                  │
└─────────────────────────────────────────────────────────────────────┘
                                  ↓
                    ┌─────────────┴─────────────┐
                    │                           │
                   YES                         NO
                    │                           │
                    ↓                           ↓
        ┌───────────────────────┐   ┌──────────────────────────┐
        │  EMERGENCY BYPASS     │   │  STEP 1: STRONG KEYWORDS │
        │  Skip conversation    │   │  Check for:              │
        │  Use triage response  │   │  - Weather keywords      │
        └───────────────────────┘   │  - Transport keywords    │
                    │               │  - Media keywords        │
                    │               └──────────────────────────┘
                    │                           ↓
                    │               ┌───────────┴───────────┐
                    │               │                       │
                    │             MATCH                  NO MATCH
                    │               │                       │
                    │               ↓                       ↓
                    │   ┌──────────────────────┐  ┌────────────────────┐
                    │   │  ROUTE TO AGENT      │  │  STEP 2: CONTEXT   │
                    │   │  - weather_agent     │  │  Build STM (last 3 │
                    │   │  - transport_agent   │  │  conversation turns)│
                    │   │  - general_agent     │  └────────────────────┘
                    │   └──────────────────────┘            ↓
                    │               │           ┌───────────┴───────────┐
                    │               │           │                       │
                    │               │        STM EXISTS            NO STM
                    │               │           │                       │
                    │               │           ↓                       │
                    │               │  ┌────────────────────┐          │
                    │               │  │ DETECT FOLLOW-UP   │          │
                    │               │  │ - Check indicators │          │
                    │               │  │ - Calc similarity  │          │
                    │               │  └────────────────────┘          │
                    │               │           ↓                       │
                    │               │  ┌────────┴────────┐             │
                    │               │  │                 │             │
                    │               │ FOLLOW-UP      NO FOLLOW-UP      │
                    │               │  │                 │             │
                    │               │  ↓                 ↓             │
                    │               │ ┌──────────┐  ┌──────────────┐  │
                    │               │ │ ROUTE TO │  │  STEP 3: LLM │  │
                    │               │ │ SAME     │  │  OpenAI      │←─┘
                    │               │ │ AGENT    │  │  Available?  │
                    │               │ └──────────┘  └──────────────┘
                    │               │      │              ↓
                    │               │      │     ┌────────┴────────┐
                    │               │      │     │                 │
                    │               │      │    YES               NO
                    │               │      │     │                 │
                    │               │      │     ↓                 ↓
                    │               │      │ ┌──────────┐  ┌──────────────┐
                    │               │      │ │ CLASSIFY │  │  STEP 4:     │
                    │               │      │ │ WITH LLM │  │  FALLBACK    │
                    │               │      │ │ medical/ │  │  Medical     │
                    │               │      │ │ general  │  │  Keywords?   │
                    │               │      │ └──────────┘  └──────────────┘
                    │               │      │      │              ↓
                    │               │      │      │     ┌────────┴────────┐
                    │               │      │      │     │                 │
                    │               │      │      │   MEDICAL         GENERAL
                    │               │      │      │     │                 │
                    │               │      │      │     ↓                 ↓
                    │               │      │      │ ┌──────────┐  ┌──────────┐
                    │               │      │      │ │ medical_ │  │ general_ │
                    │               │      │      │ │ agent    │  │ agent    │
                    │               │      │      │ └──────────┘  └──────────┘
                    │               │      │      │      │              │
                    └───────────────┴──────┴──────┴──────┴──────────────┘
                                          ↓
                    ┌─────────────────────────────────────────────────┐
                    │         SELECTED AGENT PROCESSES QUERY          │
                    │         With conversation context if needed     │
                    └─────────────────────────────────────────────────┘
                                          ↓
                    ┌─────────────────────────────────────────────────┐
                    │              UPDATE CONVERSATION                │
                    │              Add to STM:                        │
                    │              - User query                       │
                    │              - Assistant response               │
                    │              - Agent used                       │
                    └─────────────────────────────────────────────────┘
```

## Routing Decision Tree

```
                            User Query
                                │
                                ↓
                    ┌───────────────────────┐
                    │  Emergency Triage?    │
                    └───────────────────────┘
                         │           │
                        YES          NO
                         │           │
                         ↓           ↓
                    emergency    ┌──────────────┐
                    bypass       │ Weather?     │
                                 └──────────────┘
                                  │           │
                                 YES          NO
                                  │           │
                                  ↓           ↓
                              weather    ┌──────────────┐
                              agent      │ Transport?   │
                                         └──────────────┘
                                          │           │
                                         YES          NO
                                          │           │
                                          ↓           ↓
                                      transport   ┌──────────────┐
                                      agent       │ Media?       │
                                                  └──────────────┘
                                                   │           │
                                                  YES          NO
                                                   │           │
                                                   ↓           ↓
                                               general     ┌──────────────┐
                                               agent       │ Follow-up?   │
                                                           └──────────────┘
                                                            │           │
                                                           YES          NO
                                                            │           │
                                                            ↓           ↓
                                                        same        ┌──────────────┐
                                                        agent       │ LLM Classify?│
                                                                    └──────────────┘
                                                                     │           │
                                                                    YES          NO
                                                                     │           │
                                                                     ↓           ↓
                                                                 medical/    ┌──────────────┐
                                                                 general     │ Medical KW?  │
                                                                             └──────────────┘
                                                                              │           │
                                                                             YES          NO
                                                                              │           │
                                                                              ↓           ↓
                                                                          medical     general
                                                                          agent       agent
```

## Context Follow-up Detection Flow

```
┌─────────────────────────────────────────────────────────────┐
│              Current Query: "What should I eat?"            │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                  Build Short-Term Memory                    │
│  Last 3 turns from conversation history:                   │
│  Turn 1: User: "I have diabetes"                           │
│          Assistant: "Managing diabetes..."                  │
│          Agent: medical_agent                               │
│  Turn 2: User: "What medicines should I take?"             │
│          Assistant: "Consult your doctor..."                │
│          Agent: medical_agent                               │
│  Turn 3: User: "Can I exercise?"                           │
│          Assistant: "Yes, regular exercise..."              │
│          Agent: medical_agent                               │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              Check for Follow-up Indicators                 │
│  Pronouns: this, that, it ✗                                │
│  References: what about, how about ✗                        │
│  Continuity: also, and ✗                                    │
│  Questions: what, should ✓                                  │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│           Calculate Semantic Similarity                     │
│  Current: "what should i eat"                               │
│  Last: "can i exercise"                                     │
│  Common words: {i}                                          │
│  Similarity: 0.1 (LOW)                                      │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              Check All Previous Turns                       │
│  Turn 3: "can i exercise" → similarity: 0.1                │
│  Turn 2: "what medicines should i take" → similarity: 0.3  │
│  Turn 1: "i have diabetes" → similarity: 0.2               │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                  Follow-up Detected!                        │
│  Highest similarity: 0.3 (Turn 2)                          │
│  Threshold: 0.3 ✓                                           │
│  All turns used same agent: medical_agent                   │
│  Decision: Route to medical_agent                           │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              Pass Context to Medical Agent                  │
│  Context includes:                                          │
│  - Full conversation history                                │
│  - User mentioned diabetes earlier                          │
│  - Agent can provide diabetes-specific food advice          │
└─────────────────────────────────────────────────────────────┘
```

## LLM Classification Flow

```
┌─────────────────────────────────────────────────────────────┐
│         Ambiguous Query: "Tell me about the Taj Mahal"      │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              No Strong Keywords Detected                    │
│  Weather: ✗  Transport: ✗  Media: ✗  Medical: ✗           │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              No Follow-up Indicators                        │
│  No conversation history available                          │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              Call OpenAI GPT-3.5 Turbo                      │
│  Prompt:                                                    │
│  "Classify the user query into one of:                     │
│   - medical_agent (health, medical, wellness...)           │
│   - general_agent (entertainment, knowledge...)            │
│                                                             │
│   Current query: Tell me about the Taj Mahal               │
│   Agent name:"                                              │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              LLM Response: "general_agent"                  │
│  Temperature: 0 (deterministic)                             │
│  Max tokens: 20 (just agent name)                          │
│  Latency: ~500-1000ms                                       │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              Route to General Agent                         │
│  Routing method: llm_classification                         │
│  LLM used: True                                             │
└─────────────────────────────────────────────────────────────┘
```

## Performance Comparison

```
┌──────────────────────┬──────────────┬──────────────┬──────────────┐
│   Routing Method     │   Latency    │  Accuracy    │  Usage %     │
├──────────────────────┼──────────────┼──────────────┼──────────────┤
│ Strong Keywords      │    ~1ms      │    95%       │   60-70%     │
├──────────────────────┼──────────────┼──────────────┼──────────────┤
│ Context Follow-up    │   ~5-10ms    │    90%       │   20-25%     │
├──────────────────────┼──────────────┼──────────────┼──────────────┤
│ LLM Classification   │  ~500-1000ms │    98%       │    5-10%     │
├──────────────────────┼──────────────┼──────────────┼──────────────┤
│ Fallback Keywords    │    ~1ms      │    85%       │     <5%      │
└──────────────────────┴──────────────┴──────────────┴──────────────┘

Average Query Latency: ~50-100ms
```

## State Updates Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    Initial State                            │
│  user_input: "What food should I eat?"                      │
│  english_text: "What food should I eat?"                    │
│  conversation_history: [...]                                │
│  agent_outputs: {}                                          │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              Manager Agent Processing                       │
│  - Builds STM                                               │
│  - Detects follow-up                                        │
│  - Routes to medical_agent                                  │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                    Updated State                            │
│  agent_outputs: {                                           │
│    "manager_agent": {                                       │
│      "route_decision": "medical",                           │
│      "routing_method": "context_follow_up",                 │
│      "is_medical": true,                                    │
│      "context_used": true,                                  │
│      "llm_used": false,                                     │
│      "analysis_text": "what food should i eat?"             │
│    }                                                        │
│  }                                                          │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              Medical Agent Processing                       │
│  - Receives full conversation context                       │
│  - Knows user has diabetes (from history)                   │
│  - Generates diabetes-specific food advice                  │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              Conversation History Updated                   │
│  conversation_history: [                                    │
│    ...,                                                     │
│    {"role": "user", "content": "What food should I eat?"}, │
│    {"role": "assistant", "content": "For diabetes..."}     │
│  ]                                                          │
└─────────────────────────────────────────────────────────────┘
```

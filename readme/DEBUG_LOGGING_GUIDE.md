# Debug Logging Guide - Conversation Context Tracking

## What Was Added

I've added comprehensive debug logging throughout the conversation flow to show exactly what's happening with conversation history and context usage.

## Debug Output Locations

### 1. Flask App (`app_langgraph.py`)

**Before Processing:**
```
================================================================================
🔍 DEBUG: FLASK APP - BEFORE PROCESSING
================================================================================
📝 User Input: 'can i apply oil'
📚 Conversation History Length: 2 messages
📚 Conversation History Content:
   [0] user: I have knee pain... (agent: N/A)
   [1] assistant: Given your diabetes and hypertension... (agent: medical_agent)
================================================================================
```

**After Processing:**
```
================================================================================
🔍 DEBUG: FLASK APP - AFTER PROCESSING
================================================================================
✅ Response Generated: Applying oil might provide some temporary relief...
📚 Updated Conversation History Length: 4 messages
📚 Updated Conversation History Content:
   [0] user: I have knee pain... (agent: N/A)
   [1] assistant: Given your diabetes... (agent: medical_agent)
   [2] user: can i apply oil... (agent: N/A)
   [3] assistant: Applying oil might... (agent: medical_agent)
================================================================================
```

### 2. Manager Agent (`manager_agent.py`)

**LLM Classification:**
```
================================================================================
🔍 DEBUG: MANAGER AGENT - LLM CLASSIFICATION
================================================================================
📚 Conversation Context Available: 1 turns
📚 Context Being Sent to LLM:
   Turn 1:
     User: I have knee pain...
     Assistant: Given your diabetes and hypertension...
     Agent: medical_agent
📝 Current Query: 'can i apply oil'
🤖 Calling OpenAI GPT-3.5 for classification...
✅ LLM Raw Response: 'medical_agent'
✅ LLM DECISION: medical_agent
   ✅ LLM USED CONTEXT: Analyzed 1 previous turns
   ✅ Routing to medical_agent based on conversation history
================================================================================
```

### 3. Conversation Agent (`conversation_agent.py`)

**Before LLM Call:**
```
================================================================================
🔍 DEBUG: CONVERSATION AGENT - PROCESSING
================================================================================
📚 Conversation History Being Passed to LLM:
   Total messages in history: 2
   Using last 2 messages:
   [0] user: I have knee pain... (agent: N/A)
   [1] assistant: Given your diabetes... (agent: medical_agent)
📝 Current Query Being Sent to LLM: 'can i apply oil'
🤖 Calling DeepInfra API with 4 messages...
================================================================================
```

**After LLM Response:**
```
================================================================================
🔍 DEBUG: CONVERSATION AGENT - RESPONSE GENERATED
================================================================================
✅ LLM Response: Applying oil might provide some temporary relief...
✅ CONTEXT USED: Response appears to reference conversation history
================================================================================
```

## Complete Flow Example

### Scenario: "I have knee pain" → "Can I apply oil?"

#### Turn 1: "I have knee pain"

```
================================================================================
🔍 DEBUG: FLASK APP - BEFORE PROCESSING
================================================================================
📝 User Input: 'I have knee pain'
📚 Conversation History Length: 0 messages
📚 No conversation history (first query)
================================================================================

[Manager Agent routes to medical_agent via LLM]

================================================================================
🔍 DEBUG: CONVERSATION AGENT - PROCESSING
================================================================================
📚 Conversation History Being Passed to LLM:
   Total messages in history: 0
   ⚠️ No conversation history available (first query)
📝 Current Query Being Sent to LLM: 'I have knee pain'
🤖 Calling DeepInfra API with 2 messages...
================================================================================

================================================================================
🔍 DEBUG: CONVERSATION AGENT - RESPONSE GENERATED
================================================================================
✅ LLM Response: Given your diabetes and hypertension, it's important...
⚠️ CONTEXT NOT USED: Response may not reference conversation history
================================================================================

================================================================================
🔍 DEBUG: FLASK APP - AFTER PROCESSING
================================================================================
✅ Response Generated: Given your diabetes and hypertension...
📚 Updated Conversation History Length: 2 messages
📚 Updated Conversation History Content:
   [0] user: I have knee pain... (agent: N/A)
   [1] assistant: Given your diabetes... (agent: medical_agent)
================================================================================
```

#### Turn 2: "Can I apply oil?"

```
================================================================================
🔍 DEBUG: FLASK APP - BEFORE PROCESSING
================================================================================
📝 User Input: 'can i apply oil'
📚 Conversation History Length: 2 messages
📚 Conversation History Content:
   [0] user: I have knee pain... (agent: N/A)
   [1] assistant: Given your diabetes... (agent: medical_agent)
================================================================================

================================================================================
🔍 DEBUG: MANAGER AGENT - LLM CLASSIFICATION
================================================================================
📚 Conversation Context Available: 1 turns
📚 Context Being Sent to LLM:
   Turn 1:
     User: I have knee pain
     Assistant: Given your diabetes and hypertension, it's important...
     Agent: medical_agent
📝 Current Query: 'can i apply oil'
🤖 Calling OpenAI GPT-3.5 for classification...
✅ LLM Raw Response: 'medical_agent'
✅ LLM DECISION: medical_agent
   ✅ LLM USED CONTEXT: Analyzed 1 previous turns
   ✅ Routing to medical_agent based on conversation history
================================================================================

================================================================================
🔍 DEBUG: CONVERSATION AGENT - PROCESSING
================================================================================
📚 Conversation History Being Passed to LLM:
   Total messages in history: 2
   Using last 2 messages:
   [0] user: I have knee pain... (agent: N/A)
   [1] assistant: Given your diabetes... (agent: medical_agent)
📝 Current Query Being Sent to LLM: 'can i apply oil'
🤖 Calling DeepInfra API with 4 messages...
================================================================================

================================================================================
🔍 DEBUG: CONVERSATION AGENT - RESPONSE GENERATED
================================================================================
✅ LLM Response: Applying oil might provide some temporary relief for your knee pain...
✅ CONTEXT USED: Response appears to reference conversation history
================================================================================

================================================================================
🔍 DEBUG: FLASK APP - AFTER PROCESSING
================================================================================
✅ Response Generated: Applying oil might provide some temporary relief...
📚 Updated Conversation History Length: 4 messages
📚 Updated Conversation History Content:
   [0] user: I have knee pain... (agent: N/A)
   [1] assistant: Given your diabetes... (agent: medical_agent)
   [2] user: can i apply oil... (agent: N/A)
   [3] assistant: Applying oil might... (agent: medical_agent)
================================================================================
```

## What to Look For

### ✅ Good Signs

1. **Manager Agent:**
   - "✅ LLM USED CONTEXT: Analyzed X previous turns"
   - "✅ Routing to medical_agent based on conversation history"

2. **Conversation Agent:**
   - "Using last X messages" shows history is being passed
   - "✅ CONTEXT USED: Response appears to reference conversation history"

3. **Flask App:**
   - Conversation history length increases after each turn
   - Agent field is populated in history

### ❌ Warning Signs

1. **Manager Agent:**
   - "📚 No Conversation Context (First Query)" on follow-up questions
   - "⚠️ UNEXPECTED LLM RESPONSE"

2. **Conversation Agent:**
   - "⚠️ No conversation history available" on follow-up questions
   - "⚠️ CONTEXT NOT USED" on follow-up questions

3. **Flask App:**
   - Conversation history length stays at 0
   - Agent field is missing (N/A) in assistant messages

## Debugging Steps

### If Context Is Not Being Used:

1. **Check Flask App Logs:**
   - Is conversation history being captured?
   - Is it being passed to workflow?
   - Is it being updated after processing?

2. **Check Manager Agent Logs:**
   - Is STM being built correctly?
   - Is context being sent to LLM?
   - Is LLM making correct routing decision?

3. **Check Conversation Agent Logs:**
   - Is history being passed to the agent?
   - Is history being sent to DeepInfra?
   - Is response using context?

### If Routing Is Wrong:

1. **Check Manager Agent LLM Classification:**
   - What context was sent to LLM?
   - What was LLM's raw response?
   - Did LLM analyze the context correctly?

2. **Check Conversation History Format:**
   - Are agent fields populated?
   - Is content being stored correctly?
   - Are messages in correct order?

## Running the App with Debug Logs

```bash
cd langgraph_version
python app_langgraph.py
```

All debug logs will appear in the terminal with clear section markers:
- 🔍 DEBUG sections show detailed information
- ✅ Success indicators show what's working
- ⚠️ Warning indicators show potential issues
- ❌ Error indicators show failures

## Summary

The debug logging now shows:

1. **Conversation history** at every step
2. **Context being sent to LLMs** (both Manager and Conversation agents)
3. **LLM decisions** and whether they used context
4. **Response generation** and whether it references history
5. **History updates** after each turn

This makes it easy to trace exactly what's happening and identify where context might be getting lost!

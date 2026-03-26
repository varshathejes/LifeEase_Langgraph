# Follow-up Detection Fix

## Problem Identified

The follow-up detection was not working because:

1. **Agent information was not being stored** in conversation history
2. **STM was defaulting all agents to "medical_agent"** instead of tracking actual agents
3. **Similarity threshold was too high** (0.3) for detecting follow-ups
4. **"is it" pattern was missing** from follow-up indicators

## Example of the Issue

```
User: "I have chest pain"
→ Routes to medical_agent
→ Conversation history: {"role": "assistant", "content": "..."}  ❌ No agent info!

User: "Is it serious?"
→ STM shows: agent = "medical_agent" (default, not actual)
→ Follow-up detection fails
→ Routes to LLM instead of medical_agent
```

## Fixes Applied

### 1. Store Agent Information in Conversation History ✅

**conversation_agent.py:**
```python
# Before
updated_history.append({"role": "assistant", "content": assistant_response})

# After
updated_history.append({"role": "assistant", "content": assistant_response, "agent": "medical_agent"})
```

**general_agent.py:**
```python
# Before
updated_history.append({"role": "assistant", "content": assistant_response})

# After
updated_history.append({"role": "assistant", "content": assistant_response, "agent": "general_agent"})
```

### 2. Use Actual Agent from History in STM ✅

**manager_agent.py:**
```python
# Before
agent_used = "medical_agent"  # Default assumption

# After
agent_used = assistant_msg.get("agent", "medical_agent")  # Get from history
```

### 3. Lower Similarity Threshold ✅

```python
# Before
if similarity_score > 0.3 or self._is_clear_follow_up(...):

# After
if similarity_score > 0.2 or self._is_clear_follow_up(...):
```

**Reason**: 0.3 was too strict. Many follow-ups have low word overlap but clear intent.

### 4. Add "is it/is this" Pattern ✅

```python
# Added to follow-up indicators
r'\b(is it|is this)\b'

# Added to clear follow-up detection
if re.match(r'\b(is it|is this)\b', current_query.lower()):
    return True
```

**Reason**: Questions like "Is it serious?" are clear follow-ups.

### 5. Enhanced Logging ✅

Added detailed logging to help debug:
```python
self.log_info(f"  ✅ Follow-up indicators detected in query: '{current_query}'")
self.log_info(f"  Last turn agent: {last_agent}")
self.log_info(f"  Last user query: {last_user_query[:80]}...")
self.log_info(f"  Similarity with last query: {similarity_score:.2f}")
self.log_info(f"  ✅ Follow-up confirmed (similarity: {similarity_score:.2f}) → routing to {last_agent}")
```

## How It Works Now

### Example 1: Medical Follow-up

```
Turn 1:
User: "I have chest pain"
→ Routes to medical_agent
→ History: {"role": "assistant", "content": "...", "agent": "medical_agent"} ✅

Turn 2:
User: "Is it serious?"
→ STM: agent = "medical_agent" (from history) ✅
→ Detects "is it" pattern ✅
→ Clear follow-up detected ✅
→ Routes to medical_agent ✅
```

### Example 2: General Follow-up

```
Turn 1:
User: "Play some music"
→ Routes to general_agent
→ History: {"role": "assistant", "content": "...", "agent": "general_agent"} ✅

Turn 2:
User: "Play more like that"
→ STM: agent = "general_agent" (from history) ✅
→ Detects "that" pronoun ✅
→ Follow-up detected ✅
→ Routes to general_agent ✅
```

## Testing

### Test Case 1: "Is it serious?"

```python
state = ConversationState(
    user_input="Is it serious?",
    english_text="Is it serious?",
    conversation_history=[
        {"role": "user", "content": "I have chest pain"},
        {"role": "assistant", "content": "Chest pain can be serious...", "agent": "medical_agent"}
    ]
)

result = manager.process(state)
# Expected: context_follow_up → medical_agent ✅
```

### Test Case 2: Short pronoun query

```python
state = ConversationState(
    user_input="Is this normal?",
    english_text="Is this normal?",
    conversation_history=[
        {"role": "user", "content": "I have diabetes"},
        {"role": "assistant", "content": "Managing diabetes...", "agent": "medical_agent"}
    ]
)

result = manager.process(state)
# Expected: context_follow_up → medical_agent ✅
```

## Key Improvements

| Aspect | Before | After |
|--------|--------|-------|
| **Agent Tracking** | Not stored | Stored in history ✅ |
| **STM Accuracy** | Default to medical | Uses actual agent ✅ |
| **Similarity Threshold** | 0.3 (too high) | 0.2 (better) ✅ |
| **"is it" Detection** | Missing | Added ✅ |
| **Logging** | Basic | Detailed ✅ |

## Expected Behavior

### Queries That Should Be Detected as Follow-ups:

1. ✅ "Is it serious?" (after medical query)
2. ✅ "Is this normal?" (after medical query)
3. ✅ "What should I do?" (after any query)
4. ✅ "Can I have sweets?" (after diabetes mention)
5. ✅ "Play more like that" (after music query)
6. ✅ "Tell me more" (after any query)

### Queries That Should NOT Be Follow-ups:

1. ❌ "What's the weather?" (new topic)
2. ❌ "Play some music" (new topic)
3. ❌ "Book a cab" (new topic)
4. ❌ "Tell me about diabetes" (new topic, even if medical)

## Monitoring

Check logs for follow-up detection:

```
[manager_agent] 🔍 STEP 2: Context-Aware Follow-up Detection
[manager_agent] 📚 Short-term memory: 1 turns available
[manager_agent]   Turn 1:
[manager_agent]     User: I have chest pain...
[manager_agent]     Assistant: Chest pain can be serious...
[manager_agent]     Agent: medical_agent
[manager_agent]   ✅ Follow-up indicators detected in query: 'is it serious?'
[manager_agent]   Last turn agent: medical_agent
[manager_agent]   Last user query: i have chest pain...
[manager_agent]   Similarity with last query: 0.15
[manager_agent]   Clear follow-up: 'is it/is this' question
[manager_agent]   ✅ Follow-up confirmed (similarity: 0.15) → routing to medical_agent
[manager_agent] ✅ CONTEXT FOLLOW-UP DETECTED: Routing to medical
```

## Summary

The follow-up detection now works correctly by:
1. **Storing agent information** in conversation history
2. **Using actual agent** from history in STM
3. **Lowering similarity threshold** to 0.2
4. **Adding "is it/is this" pattern** detection
5. **Enhanced logging** for debugging

Your example "I have chest pain" → "Is it serious?" should now correctly detect as a follow-up and route to medical_agent! 🎉

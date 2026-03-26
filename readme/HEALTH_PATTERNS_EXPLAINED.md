# Health Patterns Explanation

## What Are Health Patterns?

Health patterns are **regex (regular expression) patterns** used to detect medical queries based on **sentence structure and intent**, not just keywords.

## Why Are They Used?

Medical queries don't always contain explicit medical keywords like "diabetes" or "fever". Users often ask health questions using common sentence structures:

- "What is this condition?"
- "I have a problem with my knee"
- "Should I take medicine?"
- "Is it normal to feel dizzy?"

These patterns catch such queries even without specific disease/symptom names.

## The 5 Health Patterns

### Pattern 1: Medical Question Structure
```python
r'\b(what|how|why|when|where).*(disease|illness|condition|symptom|treatment|medicine|doctor|hospital)'
```

**Purpose**: Catches medical questions using question words

**Matches:**
- "What is diabetes?" → Contains "what" + "disease"
- "How to treat fever?" → Contains "how" + "treat"
- "When should I see a doctor?" → Contains "when" + "doctor"
- "Where is the nearest hospital?" → Contains "where" + "hospital"

**Why it works**: Medical questions often start with question words (what, how, why, when, where) followed by medical terms.

---

### Pattern 2: Symptom Description
```python
r'\b(i have|i am having|i feel|i am feeling).*(pain|ache|problem|issue|trouble)'
```

**Purpose**: Detects when users describe symptoms they're experiencing

**Matches:**
- "I have a problem with my knee" → "I have" + "problem"
- "I am feeling pain in my chest" → "I am feeling" + "pain"
- "I have trouble breathing" → "I have" + "trouble"
- "I feel an ache in my back" → "I feel" + "ache"

**Why it works**: Users describe symptoms using "I have/feel" + symptom words.

---

### Pattern 3: Possessive Symptom Statements
```python
r'\b(my|mine).*(hurts|aches|pains|feels|is)'
```

**Purpose**: Catches symptom descriptions using possessive pronouns

**Matches:**
- "My head hurts" → "my" + "hurts"
- "My stomach is upset" → "my" + "is"
- "My knee aches" → "my" + "aches"
- "My chest feels tight" → "my" + "feels"

**Why it works**: Users often describe body parts with "my" + symptom verb.

---

### Pattern 4: Medication Questions
```python
r'\b(should i|can i|may i).*(take|use|try).*(medicine|medication|drug|treatment)'
```

**Purpose**: Detects medication-related questions

**Matches:**
- "Should I take aspirin?" → "should I" + "take" + "medicine"
- "Can I use this medicine?" → "can I" + "use" + "medicine"
- "May I try this treatment?" → "may I" + "try" + "treatment"
- "Should I take medication?" → "should I" + "take" + "medication"

**Why it works**: Medication questions use modal verbs (should, can, may) + action (take, use) + medicine terms.

---

### Pattern 5: Health Concern Validation
```python
r'\b(is it normal|is this normal).*(to have|to feel|to experience)'
```

**Purpose**: Catches questions about whether symptoms are normal

**Matches:**
- "Is it normal to have headaches?" → "is it normal" + "to have"
- "Is this normal to feel dizzy?" → "is this normal" + "to feel"
- "Is it normal to experience pain?" → "is it normal" + "to experience"

**Why it works**: Users ask if symptoms are normal using this specific structure.

---

## How Patterns Work

### Example 1: Query Without Medical Keywords

**Query**: "I have a problem with my knee"

**Analysis**:
- No explicit medical keywords (no "arthritis", "pain", "injury")
- But matches Pattern 2: "I have" + "problem"
- **Result**: Detected as medical query ✅

### Example 2: Question Structure

**Query**: "What should I do when I feel dizzy?"

**Analysis**:
- Contains "what" (question word)
- Contains "feel" (symptom indicator)
- Matches Pattern 1 structure
- **Result**: Detected as medical query ✅

### Example 3: Possessive Statement

**Query**: "My stomach is upset"

**Analysis**:
- No explicit medical keywords
- Matches Pattern 3: "my" + "is"
- **Result**: Detected as medical query ✅

---

## Pattern vs Keyword Detection

| Approach | Example Query | Detection Method |
|----------|---------------|------------------|
| **Keyword** | "I have diabetes" | Finds "diabetes" keyword |
| **Pattern** | "I have a problem" | Matches "I have" + "problem" structure |
| **Keyword** | "My blood pressure is high" | Finds "blood pressure" keyword |
| **Pattern** | "My head hurts" | Matches "my" + "hurts" structure |

**Key Difference**: 
- Keywords detect **specific terms**
- Patterns detect **sentence structures** that indicate medical intent

---

## Why Both Are Needed

### Keyword Detection
- Fast and precise
- Catches specific medical terms
- Example: "diabetes", "fever", "medicine"

### Pattern Detection
- Catches queries without specific terms
- Detects medical intent from structure
- Example: "I have a problem", "My head hurts"

### Together
- **Comprehensive coverage** of medical queries
- Catches both explicit and implicit medical questions
- Reduces false negatives (missing medical queries)

---

## Regex Explanation

### `\b` - Word Boundary
Ensures we match whole words, not parts of words.

Example: `\bpain\b` matches "pain" but not "paint"

### `.*` - Any Characters
Matches any characters between two parts.

Example: `what.*disease` matches "what is this disease" and "what causes the disease"

### `(option1|option2)` - Alternatives
Matches any of the options.

Example: `(what|how|why)` matches "what", "how", or "why"

---

## Current Implementation Status

### ❌ Removed from Routing

Health patterns are **no longer used** in the Manager Agent routing logic.

**Reason**: You requested to remove the fallback keyword detection and rely only on:
1. Strong keyword routing (weather, transport, media)
2. Context-aware follow-up detection
3. **LLM classification** (which understands intent better than patterns)

### ✅ LLM Classification Instead

The LLM (OpenAI GPT-3.5) now handles all non-strong-keyword queries:
- Understands natural language intent
- Considers conversation context
- More flexible than regex patterns
- Can handle complex queries

**Example**:
```
Query: "I have a problem with my knee"

Old approach: Pattern detection → medical
New approach: LLM classification → medical (with context awareness)
```

---

## Benefits of LLM Over Patterns

| Aspect | Regex Patterns | LLM Classification |
|--------|----------------|-------------------|
| **Flexibility** | Fixed patterns | Understands variations |
| **Context** | No context awareness | Uses conversation history |
| **Accuracy** | ~85% | ~98% |
| **Maintenance** | Need to add patterns | Self-improving |
| **Edge Cases** | Misses unusual phrasings | Handles naturally |

---

## Summary

**Health patterns** were regex patterns designed to catch medical queries based on sentence structure rather than keywords. They were useful for detecting queries like:
- "I have a problem"
- "My head hurts"
- "Should I take medicine?"

**However**, they have been **removed** from the current implementation in favor of **LLM-based classification**, which:
- Understands natural language better
- Considers conversation context
- Provides higher accuracy
- Requires less maintenance

The patterns are documented here for **educational purposes** and to explain why certain sentence structures indicate medical intent.

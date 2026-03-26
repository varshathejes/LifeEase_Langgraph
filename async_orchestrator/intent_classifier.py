"""
Intent  Classification Layer using Gemma 3 4B
"""
"""
Intent Classifier Module (Gemma 3 4B)
-------------------------------------
What it is:
This component is the brain's "receptionist." It reads the user's input
and decides *which* specialized agents (Weather, Location, Medical, etc.) 
need to be called to handle the request.

It also determines the "Execution Type":
- PARALLEL: If the user asks "What's the weather and find a hospital"
- SEQUENTIAL: If agents depend on each other (e.g. diagnosing a symptom before booking a cab)
"""
import os
import json
import logging
import requests
from typing import Dict, Any, List
from .state import AgentState


logger = logging.getLogger(__name__)


class IntentClassifier:
    """Classifies user intent and determines execution strategy"""
    
    def __init__(self):
        self.deepinfra_api_key = os.getenv("DEEPINFRA_API_KEY")
        if not self.deepinfra_api_key:
            raise ValueError("DEEPINFRA_API_KEY not found in environment")
        
        self.api_url = "https://api.deepinfra.com/v1/openai/chat/completions"
        self.model = "google/gemma-3-4b-it"
        self.headers = {
            "Authorization": f"Bearer {self.deepinfra_api_key}",
            "Content-Type": "application/json"
        }
    
    async def classify_intent(self, state: AgentState) -> Dict[str, Any]:
        """
        Classify user intent and determine execution strategy
        
        Returns:
            Updated state dict with agents, execution_type, and dependency_type
        """
        logger.info("=" * 80)
        logger.info("INTENT CLASSIFICATION - Gemma 3 4B")
        logger.info("=" * 80)
        
        user_input = state["input"]
        conversation_history = state.get("conversation_history", [])
        
        # Build context from conversation history
        context = self._build_context(conversation_history)
        
        # Create classification prompt
        prompt = self._create_classification_prompt(user_input, context)
        
        try:
            # Call Gemma 3 4B via DeepInfra
            response = await self._call_llm(prompt)
            
            # Parse JSON response
            classification = self._parse_classification(response)
            
            logger.info(f"✅ Classification Result:")
            logger.info(f"   Agents: {classification['agents']}")
            logger.info(f"   Execution: {classification['execution_type']}")
            
            # Update state
            return {
                **state,
                "agents": classification["agents"],
                "execution_type": classification["execution_type"]
            }
            
        except Exception as e:
            logger.error(f"Intent classification failed: {e}")
            # Fallback to medical agent for safety
            return {
                **state,
                "agents": ["medical"],
                "execution_type": "sequential"
            }
    
    def _build_context(self, history: List[Dict[str, str]]) -> str:
        """Build conversation context from history"""
        if not history:
            return "No previous conversation."
        
        # Get last 3 turns
        recent = history[-6:]
        context_lines = []
        
        for i in range(0, len(recent), 2):
            if i + 1 < len(recent):
                user_msg = recent[i].get("content", "")
                assistant_msg = recent[i + 1].get("content", "")
                context_lines.append(f"User: {user_msg}")
                context_lines.append(f"Assistant: {assistant_msg}")
        
        return "\n".join(context_lines)
    
    def _create_classification_prompt(self, user_input: str, context: str) -> str:
        """Create structured prompt for intent classification"""
        return f"""You are an intent classification controller for an elderly assistant platform.

Available agents:
- medical: Health, medical, wellness, symptoms, medications, conditions, diseases, treatments
- weather: Weather, temperature, rain, forecasts, climate
- transport: Booking cabs, taxis, autos, rides, traveling, uber, ola
- general: Entertainment, music, movies, songs, YouTube, artists, general knowledge, technology, jokes, news
- location: Finding nearby places (hospitals, restaurants, temples, hotels, gyms, pharmacies, ATMs, shops, etc.), current location, navigate, directions, where am I, find places near me, lost, where am i staying

Conversation Context (for reference only — do NOT let past topics override the current query):
{context}

Current Query: "{user_input}"

Analyze ONLY the current query and return ONLY a valid JSON object with this exact structure:
{{
  "agents": ["agent_name"],
  "execution_type": "parallel or sequential"
}}

CRITICAL ROUTING RULES:
1. Classify based ONLY on the CURRENT query — not on previous conversation topics.
2. If the current query contains NO medical keywords and NO transport keywords, do NOT route to medical or transport.
3. Music, songs, artists, play — these are ALWAYS "general", never medical or transport.
4. The conversation context is provided so you understand follow-up questions ONLY (e.g. "what about tomorrow?" after a weather question).
5. If query needs ONE agent → single agent in list.
6. If query needs MULTIPLE agents → list all required agents.
7. If agents can run independently → execution_type: "parallel".
8. If one agent depends on another's output → execution_type: "sequential".

Examples:
- "I have chest pain" → {{"agents": ["medical"], "execution_type": "sequential"}}
- "What's the weather and book me a cab" → {{"agents": ["weather", "transport"], "execution_type": "parallel"}}
- "I have fever, should I go to hospital?" → {{"agents": ["medical", "transport"], "execution_type": "sequential"}}
- "Play some music" → {{"agents": ["general"], "execution_type": "sequential"}}
- "Play some Ilayaraja songs" → {{"agents": ["general"], "execution_type": "sequential"}}
- "Tell me a joke" → {{"agents": ["general"], "execution_type": "sequential"}}
- "What is the news today" → {{"agents": ["general"], "execution_type": "sequential"}}
- "Play some music and tell me the weather" → {{"agents": ["general", "weather"], "execution_type": "parallel"}}
- "Find a hospital near me" → {{"agents": ["location"], "execution_type": "sequential"}}
- "Where am I?" → {{"agents": ["location"], "execution_type": "sequential"}}
- "Nearest pharmacy" → {{"agents": ["location"], "execution_type": "sequential"}}
- "I don't know where I am staying" → {{"agents": ["location"], "execution_type": "sequential"}}
- "Weather and find a restaurant nearby" → {{"agents": ["weather", "location"], "execution_type": "parallel"}}

Return ONLY the JSON object, no other text."""
    
    async def _call_llm(self, prompt: str) -> str:
        """Call Gemma 3 4B via DeepInfra API"""
        messages = [
            {
                "role": "system",
                "content": "You are a query classifier. Return only valid JSON."
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.0,
            "max_tokens": 150
        }
        
        # Use synchronous requests (async wrapper)
        response = requests.post(
            self.api_url,
            headers=self.headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code != 200:
            raise Exception(f"API error: {response.text}")
        
        return response.json()["choices"][0]["message"]["content"].strip()
    
    def _parse_classification(self, response: str) -> Dict[str, Any]:
        """Parse and validate classification response"""
        try:
            # Extract JSON from response
            response = response.strip()
            
            # Handle markdown code blocks
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                response = response.split("```")[1].split("```")[0].strip()
            
            # Parse JSON
            classification = json.loads(response)
            
            # Validate structure
            required_keys = ["agents", "execution_type"]
            for key in required_keys:
                if key not in classification:
                    raise ValueError(f"Missing required key: {key}")
            
            # Validate agents list
            if not isinstance(classification["agents"], list) or not classification["agents"]:
                raise ValueError("agents must be a non-empty list")
            
            # Validate execution_type
            if classification["execution_type"] not in ["parallel", "sequential"]:
                classification["execution_type"] = "sequential"
            
            return classification
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {e}")
            logger.error(f"Response was: {response}")
            raise ValueError(f"Invalid JSON response: {response}")
        except Exception as e:
            logger.error(f"Classification parse error: {e}")
            raise

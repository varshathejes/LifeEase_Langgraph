import re
import os
import requests
from typing import List, Set, Dict, Optional
from agents.base_agent import BaseAgent
from graph.state import ConversationState


class ManagerAgent(BaseAgent):
    """Agent responsible for routing queries to appropriate specialized agents with context awareness"""
    
    def __init__(self, openai_api_key: str = None):
        super().__init__("manager_agent")
        
        self.openai_api_key = openai_api_key
        
        self.deepinfra_api_key = os.getenv("DEEPINFRA_API_KEY")
        if not self.deepinfra_api_key:
            self.log_info("DeepInfra API Key not configured - LLM classification will fail")
            
        self.api_url = "https://api.deepinfra.com/v1/openai/chat/completions"
        self.model = "google/gemma-3-4b-it"
        self.headers = {
            "Authorization": f"Bearer {self.deepinfra_api_key}",
            "Content-Type": "application/json"
        }
    
    def process(self, state: ConversationState) -> ConversationState:
        """Analyze query and route to appropriate agent using single LLM classification"""
        
        try:
            self.log_info("=" * 60)
            self.log_info("MANAGER AGENT - SINGLE LLM ROUTING")
            self.log_info("Routing via Gemma 3 4B DeepInfra")
            self.log_info("=" * 60)
            
            # Check if medical triage has already provided an emergency response
            if state.medical_triage_detected and state.medical_severity == "emergency":
                self.log_info("✅ Emergency medical triage response already provided, skipping conversation routing")
                
                updates = {
                    "agent_outputs": {
                        **state.agent_outputs, 
                        "manager_agent": {
                            "route_decision": "emergency_bypass",
                            "routing_method": "emergency_bypass",
                            "is_medical": True,
                            "emergency_handled": True,
                            "analysis_text": "Emergency medical triage response provided"
                        }
                    }
                }
                
                return self.update_state(state, updates)
            
            # Get the text to analyze (use English text for better keyword matching)
            text_to_analyze = state.english_text.lower() if state.english_text else state.user_input.lower()
            
            self.log_info("\n🔍 LLM Classification with Conversation Context")
            
            if not self.deepinfra_api_key:
                self.log_info("❌ ERROR: DeepInfra API key not configured!")
                return self.update_state(state, {
                    "error_info": {
                        "step": "manager", 
                        "message": "DeepInfra API key required for context-aware routing. Please configure DEEPINFRA_API_KEY."
                    }
                })
            
            # Build short-term memory (last 3 conversation turns)
            stm = self._build_short_term_memory(state.conversation_history)
            
            if stm:
                self.log_info(f"📚 Conversation context: {len(stm)} turns available")
                self._log_stm(stm)
            else:
                self.log_info("📚 No conversation history (first query)")
            
            # Use LLM with conversation context for ALL queries
            llm_decision = self._llm_classify_intent(text_to_analyze, stm)
            
            if llm_decision:
                self.log_info(f"✅ LLM CLASSIFICATION: {llm_decision}")
                is_medical = (llm_decision == "medical_agent")
                is_transport = (llm_decision == "transport_agent")
                is_weather = (llm_decision == "weather_agent")
                is_media = (llm_decision == "general_agent") # Any media routes to general
                
                if llm_decision.endswith("_agent"):
                    route_decision = llm_decision.replace("_agent", "")
                else:
                    route_decision = llm_decision

                return self._create_routing_response(
                    state, route_decision, "llm_classification", text_to_analyze,
                    is_medical=is_medical, is_transport=is_transport,
                    is_weather=is_weather, is_media=is_media,
                    context_used=bool(stm), llm_used=True
                )
            else:
                # LLM failed - return error
                self.log_info("❌ LLM classification failed")
                return self.update_state(state, {
                    "error_info": {
                        "step": "manager", 
                        "message": "LLM classification failed. Please try again."
                    }
                })
            
        except Exception as e:
            self.log_error("Query routing failed", e)
            # Default to medical route on error for safety
            return self.update_state(state, {
                "agent_outputs": {
                    **state.agent_outputs,
                    "manager_agent": {
                        "route_decision": "medical",
                        "routing_method": "error_fallback",
                        "is_medical": True,
                        "error": str(e)
                    }
                },
                "error_info": {"step": "manager", "message": str(e)}
            })
    
    def _create_routing_response(self, state: ConversationState, route_decision: str, 
                                routing_method: str, analysis_text: str, 
                                is_medical: bool = False, is_transport: bool = False,
                                is_weather: bool = False, is_media: bool = False,
                                context_used: bool = False, llm_used: bool = False) -> ConversationState:
        """Create standardized routing response"""
        
        updates = {
            "agent_outputs": {
                **state.agent_outputs, 
                "manager_agent": {
                    "route_decision": route_decision,
                    "routing_method": routing_method,
                    "is_medical": is_medical,
                    "is_transport": is_transport,
                    "is_weather": is_weather,
                    "is_media": is_media,
                    "context_used": context_used,
                    "llm_used": llm_used,
                    "analysis_text": analysis_text[:200]
                }
            }
        }
        
        # Set transport flag if needed
        if is_transport:
            updates["transport_request_detected"] = True
        
        return self.update_state(state, updates)
    
    def _build_short_term_memory(self, conversation_history: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """Build short-term memory from last 3 conversation turns"""
        
        if not conversation_history:
            return []
        
        # Get last 6 messages (3 user + 3 assistant pairs)
        recent_history = conversation_history[-6:]
        
        # Structure into turns with agent tracking
        stm = []
        for i in range(0, len(recent_history), 2):
            if i + 1 < len(recent_history):
                user_msg = recent_history[i]
                assistant_msg = recent_history[i + 1]
                
                # Get agent from assistant message (if available)
                agent_used = assistant_msg.get("agent", "medical_agent")  # Default to medical if not specified
                
                stm.append({
                    "user": user_msg.get("content", ""),
                    "assistant": assistant_msg.get("content", ""),
                    "agent": agent_used
                })
        
        # Return last 3 turns
        return stm[-3:]
    
    def _log_stm(self, stm: List[Dict[str, str]]):
        """Log short-term memory for debugging"""
        for i, turn in enumerate(stm):
            self.log_info(f"  Turn {i+1}:")
            self.log_info(f"    User: {turn['user'][:80]}...")
            self.log_info(f"    Assistant: {turn['assistant'][:80]}...")
            self.log_info(f"    Agent: {turn['agent']}")
    
    def _detect_follow_up(self, current_query: str, stm: List[Dict[str, str]]) -> Optional[str]:
        """
        Detect if current query is a follow-up to a previous topic
        Returns: agent name to route to, or None if not a follow-up
        """
        
        if not stm:
            return None
        
        # Follow-up indicators (pronouns, references, continuity words)
        follow_up_patterns = [
            r'\b(this|that|it|these|those)\b',
            r'\b(what about|how about|tell me more)\b',
            r'\b(also|and|additionally|moreover)\b',
            r'\b(same|similar|like that)\b',
            r'\b(my|mine|i mentioned|i said|i told you)\b',
            r'\b(you said|you mentioned|you told me)\b',
            r'\b(earlier|before|previously|last time)\b',
            r'\b(continue|more|else|other)\b',
            r'\b(is it|is this)\b'
        ]
        
        # Check if query contains follow-up indicators
        has_follow_up_indicator = any(
            re.search(pattern, current_query, re.IGNORECASE) 
            for pattern in follow_up_patterns
        )
        
        if not has_follow_up_indicator:
            self.log_info("  No follow-up indicators found")
            return None
        
        self.log_info(f"  ✅ Follow-up indicators detected in query: '{current_query}'")
        
        # Get the most recent turn
        last_turn = stm[-1]
        last_user_query = last_turn["user"].lower()
        last_agent = last_turn["agent"]
        
        self.log_info(f"  Last turn agent: {last_agent}")
        self.log_info(f"  Last user query: {last_user_query[:80]}...")
        
        # Check semantic similarity with last query
        similarity_score = self._calculate_semantic_similarity(current_query, last_user_query)
        
        self.log_info(f"  Similarity with last query: {similarity_score:.2f}")
        
        # If high similarity or clear follow-up, route to same agent
        if similarity_score > 0.2 or self._is_clear_follow_up(current_query, last_user_query):
            self.log_info(f"  ✅ Follow-up confirmed (similarity: {similarity_score:.2f}) → routing to {last_agent}")
            
            # Map agent names to route decisions
            if "medical" in last_agent:
                return "medical"
            elif "general" in last_agent:
                return "general"
            elif "transport" in last_agent:
                return "transport"
            elif "weather" in last_agent:
                return "weather"
        else:
            self.log_info(f"  ❌ Similarity too low ({similarity_score:.2f}) for follow-up")
        
        return None
    
    def _calculate_semantic_similarity(self, query1: str, query2: str) -> float:
        """
        Calculate simple semantic similarity between two queries
        Uses word overlap and common topic detection
        """
        
        # Tokenize and remove stop words
        stop_words = {
            'i', 'me', 'my', 'you', 'your', 'the', 'a', 'an', 'is', 'are', 'was', 'were',
            'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will',
            'would', 'should', 'could', 'can', 'may', 'might', 'must', 'shall',
            'this', 'that', 'these', 'those', 'what', 'which', 'who', 'when', 'where',
            'why', 'how', 'to', 'for', 'of', 'in', 'on', 'at', 'by', 'with', 'from'
        }
        
        words1 = set(re.findall(r'\b\w+\b', query1.lower())) - stop_words
        words2 = set(re.findall(r'\b\w+\b', query2.lower())) - stop_words
        
        if not words1 or not words2:
            return 0.0
        
        # Calculate Jaccard similarity
        intersection = len(words1 & words2)
        union = len(words1 | words2)
        
        return intersection / union if union > 0 else 0.0
    
    def _is_clear_follow_up(self, current_query: str, previous_query: str) -> bool:
        """Check if current query is clearly a follow-up to previous query"""
        
        # Very short queries with pronouns are likely follow-ups
        if len(current_query.split()) <= 5:
            pronouns = ['this', 'that', 'it', 'these', 'those', 'is it', 'is this']
            if any(pronoun in current_query.lower() for pronoun in pronouns):
                self.log_info(f"  Clear follow-up: Short query with pronoun")
                return True
        
        # Questions about "same" or "similar" things
        same_patterns = [
            r'\bsame\b', r'\bsimilar\b', r'\blike that\b', r'\blike this\b'
        ]
        if any(re.search(pattern, current_query, re.IGNORECASE) for pattern in same_patterns):
            self.log_info(f"  Clear follow-up: 'same/similar' pattern")
            return True
        
        # Questions starting with "is it" or "is this"
        if re.match(r'\b(is it|is this)\b', current_query.lower()):
            self.log_info(f"  Clear follow-up: 'is it/is this' question")
            return True
        
        return False
    
    def _llm_classify_intent(self, current_query: str, stm: List[Dict[str, str]]) -> Optional[str]:
        """
        Use LLM to classify intent with conversation context
        Returns: "medical_agent", "general_agent", "transport_agent", or "weather_agent"
        """
        
        if not self.deepinfra_api_key:
            return None
        
        try:
            # Build context from STM (if available)
            if stm:
                context = self._resolve_context(stm)
                context_note = """IMPORTANT: This is a FOLLOW-UP question in an ongoing conversation.
- Look at the conversation history below to understand the context
- If the user mentioned a medical condition earlier (chest pain, diabetes, etc.), this query is likely related
- If they ask "can I apply oil", "what to eat", "is it serious" - check what they mentioned before
- Route to the SAME agent type as the previous conversation topic unless they explicitly change the topic"""
            else:
                context = "No previous conversation."
                context_note = "This is the FIRST query in a new conversation."
            
            prompt = f"""You are a query router for a multi-agent system. Your job is to classify queries into one of the following agents:
- medical_agent (for health, medical, wellness, symptoms, medications, conditions, diseases, treatments)
- transport_agent (for booking cabs, taxis, autos, rides, traveling, uber, ola)
- weather_agent (for weather, temperature, rain, hot, cold, forecasts)
- general_agent (for entertainment, music, movies, general knowledge, technology, non-medical topics not covered above)

{context_note}

Conversation History:
{context}

Current Query: "{current_query}"

ROUTING RULES:
1. If the query is about booking a cab/transport/traveling → transport_agent
2. If the query is about the weather/temperature/rain → weather_agent
3. If the query is about health/medical topics → medical_agent
4. If the query is about entertainment/general topics → general_agent
5. If this is a FOLLOW-UP question:
   - Check what the user mentioned in previous messages
   - If they mentioned a medical condition → medical_agent
   - If they mentioned entertainment/general topics → general_agent

CRITICAL: Return ONLY one word: "medical_agent", "general_agent", "transport_agent", or "weather_agent". Do not include any other text.
"""
            
            print("\n" + "=" * 80)
            print("🔍 DEBUG: MANAGER AGENT - LLM CLASSIFICATION via DeepInfra")
            print("=" * 80)
            
            # Build context from STM (if available)
            if stm:
                print(f"📚 Conversation Context Available: {len(stm)} turns")
                print(f"📚 Context Being Sent to LLM:")
                for i, turn in enumerate(stm):
                    print(f"   Turn {i+1}:")
                    print(f"     User: {turn['user'][:80]}...")
                    print(f"     Assistant: {turn['assistant'][:80]}...")
                    print(f"     Agent: {turn['agent']}")
            else:
                print(f"📚 No Conversation Context (First Query)")
            
            print(f"📝 Current Query: '{current_query}'")
            print(f"🤖 Calling DeepInfra (Gemma 3 4B) for classification...")
            
            self.log_info("  Calling DeepInfra for context-aware classification...")
            self.log_info(f"  Query: '{current_query}'")
            if stm:
                self.log_info(f"  Context: {len(stm)} previous turns")
            
            messages = [
                {"role": "system", "content": "You are a query classifier. Analyze the conversation context carefully and return only 'medical_agent', 'general_agent', 'transport_agent', or 'weather_agent'."},
                {"role": "user", "content": prompt}
            ]
            
            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": 0.0,
                "max_tokens": 20
            }

            response = requests.post(
                self.api_url,
                headers=self.headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code != 200:
                print(f"❌ API Error: {response.text}")
                self.log_error(f"DeepInfra API error: {response.text}")
                return None
                
            classification = response.json()["choices"][0]["message"]["content"].strip().lower()
            
            print(f"✅ LLM Raw Response: '{classification}'")
            self.log_info(f"  LLM raw response: {classification}")
            
            # Validate response
            if "medical" in classification:
                decision = "medical_agent"
            elif "transport" in classification:
                decision = "transport_agent"
            elif "weather" in classification:
                decision = "weather_agent"
            elif "general" in classification:
                decision = "general_agent"
            else:
                print(f"⚠️ UNEXPECTED LLM RESPONSE: '{classification}'")
                print("=" * 80 + "\n")
                self.log_info(f"  ⚠️ Unexpected LLM response: {classification}")
                return None
                
            print(f"✅ LLM DECISION: {decision}")
            if stm:
                print(f"   ✅ LLM USED CONTEXT: Analyzed {len(stm)} previous turns")
                print(f"   ✅ Routing to {decision} based on conversation history")
            else:
                print(f"   ℹ️ No context available (first query)")
            print("=" * 80 + "\n")
            self.log_info(f"  ✅ LLM Decision: {decision}")
            
            return decision
            
        except Exception as e:
            print(f"❌ LLM CLASSIFICATION ERROR: {str(e)}")
            print("=" * 80 + "\n")
            self.log_error("LLM classification failed", e)
            return None
    
    def _resolve_context(self, stm: List[Dict[str, str]]) -> str:
        """Resolve context from short-term memory into formatted string"""
        
        if not stm:
            return "No previous conversation."
        
        context_lines = []
        for i, turn in enumerate(stm):
            context_lines.append(f"Turn {i+1}:")
            context_lines.append(f"User: {turn['user']}")
            context_lines.append(f"Assistant: {turn['assistant']}")
            context_lines.append(f"Agent used: {turn['agent']}")
            context_lines.append("")
        
        return "\n".join(context_lines)
    
    def get_route_decision(self, state: ConversationState) -> str:
        """Get the routing decision from agent outputs"""
        manager_output = state.agent_outputs.get("manager_agent", {})
        return manager_output.get("route_decision", "medical")  # Default to medical for safety

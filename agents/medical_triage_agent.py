"""
Medical Triage Agent - Handles medical keyword detection and emergency response
Uses Gemma-3-4B-IT via DeepInfra for robust severity prediction.
"""
import os
import json
import requests
import logging
from typing import Dict, Any, List, Optional
from agents.base_agent import BaseAgent
from agents.state import ConversationState

# Configuration for DeepInfra
DEEPINFRA_API_URL = "https://api.deepinfra.com/v1/openai/chat/completions"


class MedicalTriageAgent(BaseAgent):
    """Agent responsible for medical triage and emergency detection using LLM analysis"""
    
    def __init__(self, model: str = "google/gemma-3-4b-it"):
        super().__init__("medical_triage_agent")
        self.model = model
        self.deepinfra_api_key = os.getenv("DEEPINFRA_API_KEY")
        
        self.headers = {
            "Authorization": f"Bearer {self.deepinfra_api_key}",
            "Content-Type": "application/json"
        }
        if not self.deepinfra_api_key:
            self.logger.warning("DEEPINFRA_API_KEY not found - LLM triage will fail. Fallback to keyword-based triage.")
    
    def run(self, state: ConversationState) -> ConversationState:
        """Process user input for medical triage and emergency detection."""
        try:
            self.log_info("Processing medical triage analysis")
            
            # Use English text for analysis
            analysis_text = state.english_text or state.user_input
            
            # 1. Attempt LLM-based triage FIRST (Robust Analysis)
            llm_result = None
            if self.deepinfra_api_key:
                llm_result = self._call_llm_triage(analysis_text, state.conversation_history)
            else:
                self.log_info("DEEPINFRA_API_KEY missing, skipping LLM triage")
            
            if llm_result and llm_result.get("severity") != "NONE":
                severity = llm_result.get("severity", "none").lower()
                triage_response = llm_result.get("triage_response", "")
                reasoning = llm_result.get("reasoning", "")
                
                self.log_info(f"LLM Triage Successful - Severity: {severity}, Reasoning: {reasoning}")
                
                # Update state with LLM results
                updates = {
                    "medical_triage_detected": True,
                    "medical_triage_response": triage_response,
                    "medical_severity": severity,
                    "medical_tags": ["llm_detected"],  # Indicate LLM prediction
                    "gemma_response": triage_response,
                    "agent_outputs": {**state.agent_outputs, "medical_triage_agent": {
                        "medical_tags_detected": True,
                        "severity": severity,
                        "triage_response": triage_response,
                        "reasoning": reasoning,
                        "emergency_escalation": severity == "emergency",
                        "method": "llm"
                    }}
                }
                
                if severity == "emergency":
                    updates["processing_step"] = "emergency_triage"
                
                return self.update_state(state, updates)

            # 2. FALLBACK — LLM unavailable or detected nothing
            self.log_info("LLM triage skipped or detected nothing — no medical concern found")
            return self.update_state(state, {
                "agent_outputs": {**state.agent_outputs, "medical_triage_agent": {
                    "medical_tags_detected": False,
                    "severity": "none",
                    "triage_response": None,
                    "method": "llm_none"
                }}
            })
            
        except Exception as e:
            self.log_error("Medical triage analysis failed", e)
            return self.update_state(state, {
                "agent_outputs": {**state.agent_outputs, "medical_triage_agent": {
                    "medical_tags_detected": False,
                    "error": str(e)
                }}
            })

    def _call_llm_triage(self, user_text: str, history: List[Dict[str, str]]) -> Optional[Dict[str, Any]]:
        """Call LLM to predict medical severity and triage response"""
        try:
            # Build history context
            history_context = "\n".join([f"{msg['role']}: {msg['content']}" for msg in history[-3:]])
            
            system_prompt = """You are an expert Medical Triage System for an elderly companion app.
Your task is to analyze the user's health concern and determine its SEVERITY.

CATEGORIES:
- EMERGENCY: Chest pain, shortness of breath, sudden weakness, heavy bleeding, life-threatening symptoms.
- HIGH: Serious concerns requiring prompt medical attention (e.g. high fever, severe joint pain).
- MEDIUM: Common symptoms like mild fever, cough, or fatigue.
- LOW: Minor scratches, slight headache, or general wellness queries.
- NONE: No medical concern mentioned.

RULES:
1. If the situation is an EMERGENCY, be direct and give immediate medical help (informing caregiver).
2. If it's a medical concern but NOT an emergency, give brief supportive information and advice for what they are experiencing and tell them I'll inform their caregiver.
3. Be EXTREMELY concise (maximum 4 sentences).
4. Do NOT give specific diagnoses or medicine names.

OUTPUT MUST BE VALID JSON:
{
  "severity": "EMERGENCY" | "HIGH" | "MEDIUM" | "LOW" | "NONE",
  "reasoning": "Briefly why you chose this severity",
  "triage_response": "The brief, reassuring response to show the user"
}
"""
            
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Recent Conversation Context:\n{history_context}\n\nUser Input: {user_text}"}
            ]
            
            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": 0.1,  # Low temperature for consistent classification
                "max_tokens": 150,
                "response_format": {"type": "json_object"} if "gemma" not in self.model else None # Gemma might not support JSON mode strictly in this API
            }
            
            response = requests.post(DEEPINFRA_API_URL, headers=self.headers, json=payload, timeout=10)
            
            if response.status_code != 200:
                self.log_error(f"DeepInfra API failed with status {response.status_code}")
                return None
            
            content = response.json().get("choices", [{}])[0].get("message", {}).get("content", "")
            
            # If Gemma didn't strictly follow JSON format, extract it
            if not content.strip().startswith("{"):
                import re
                match = re.search(r'\{(?:[^{}]|)*\}', content, re.DOTALL)
                if match:
                    content = match.group(0)
                else:
                    return None
            
            return json.loads(content)
            
        except Exception as e:
            self.log_error("LLM Triage call failed", e)
            return None
    
    def get_triage_questions(self, tags: list) -> list:
        """Placeholder — keyword-based triage removed. Returns empty list."""
        return []

    def should_escalate_immediately(self, tags: list) -> bool:
        """Placeholder — keyword-based triage removed. Returns False."""
        return False

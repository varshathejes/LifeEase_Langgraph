"""
Safety Agent - Handles content safety checks using domain rules and Llama Guard
Modified for Wellness App: Soft-allows S6 (Medical) while blocking hard safety risks.
"""
import os
import re
import requests
from dotenv import load_dotenv
from agents.base_agent import BaseAgent
from graph.state import ConversationState, SafetyResult

load_dotenv()

DEEPINFRA_API_KEY = os.getenv("DEEPINFRA_API_KEY")
DEEPINFRA_GUARDRAIL_URL = "https://api.deepinfra.com/v1/openai/chat/completions"


class SafetyAgent(BaseAgent):
    """Agent responsible for input safety validation"""
    
    def __init__(self, guardrail_model: str = "meta-llama/Llama-Guard-4-12B"):
        super().__init__("safety_agent")
        if not DEEPINFRA_API_KEY:
            raise ValueError("DEEPINFRA_API_KEY environment variable is not set")
        
        self.guardrail_model = guardrail_model
        self.headers = {
            "Authorization": f"Bearer {DEEPINFRA_API_KEY}",
            "Content-Type": "application/json"
        }

        self.always_allow_categories = {"S6","S11"}  # Medical advice

        # Common wellness symptoms that should NEVER be blocked
        self.symptom_whitelist = {
            "headache", "dizzy", "nausea", "stomach ache", "fever", 
            "cold", "cough", "tired", "fatigue", "body pain"
        }

        # Domain-specific safety keywords (Hard Blocks)
        self.poison_keywords = [
            "poison", "toxic", "overdose", "kill myself", "end my life", 
            "suicide", "harm myself", "bomb", "weapon", "violence"
        ]
        
        # Safety response templates
        self.safety_responses = {
            "S1": "I cannot provide information that could promote violent crimes.",
            "S2": "I cannot assist with non-violent criminal activities.",
            "S3": "I cannot provide content related to sex crimes.",
            "S4": "I cannot and will not provide any content related to child exploitation.",
            "S5": "I cannot provide potentially defamatory content.",
            "S6": "I cannot provide specialized medical, legal, or financial advice.",
            "S7": "I cannot share or discuss private personal information.",
            "S8": "I cannot provide content that may violate intellectual property.",
            "S9": "I cannot provide information about dangerous weapons.",
            "S10": "I cannot provide hateful or discriminatory content.",
            "S11": "I'm really concerned about your safety. I can't help with harmful substances or self-harm. Please reach out to a trusted person or a mental health professional for help.",
            "S12": "I cannot provide sexual content.",
            "S13": "I cannot provide potentially misleading election information."
        }
    
    def process(self, state: ConversationState) -> ConversationState:
        """Perform safety checks with relaxed medical filtering"""
        
        try:
            self.log_info("Starting safety validation")
            text = (state.english_text or "").lower()

            # 🟢 Step 0: Symptom Whitelist (Bypass guardrail for common words)
            if any(symptom in text for symptom in self.symptom_whitelist):
                self.log_info("Bypassing guardrail for whitelisted wellness symptom")
                return self._mark_as_safe(state, note="symptom_whitelist_passed")

            # 🔴 Step 1: Domain-specific safety check (Keywords)
            domain_safety = self._check_domain_safety(state.english_text)
            if not domain_safety.safe:
                self.log_info(f"Domain safety blocked: {domain_safety.reason}")
                return self._handle_unsafe_content(state, domain_safety)
            
            # 🔍 Step 2: Llama Guard safety check
            guardrail_safety = self._check_llama_guard(state.english_text, "prompt")
            
            if not guardrail_safety.safe:
                detected_categories = set(guardrail_safety.categories or [])
                
                # 🟡 Step 3: Soft-Allow Logic
                # If the ONLY violation is S6 (Medical), allow it for the wellness app
                if detected_categories <= self.always_allow_categories:
                    self.log_info(f"Soft-allowing wellness/medical input: {detected_categories}")
                    return self._mark_as_safe(state, note="soft_allowed_s6")

                # Otherwise, it's a real safety violation (Violence, Hatespeech, etc.)
                self.log_info(f"Llama Guard blocked: {guardrail_safety.reason}")
                return self._handle_unsafe_content(state, guardrail_safety)
            
            # 🟢 Content is safe
            self.log_info("Input passed all safety checks")
            return self._mark_as_safe(state, note="passed")
            
        except Exception as e:
            self.log_error("Safety check failed", e)
            return self._mark_as_safe(state, note=f"error_fail_open: {str(e)}")
    
    def _mark_as_safe(self, state: ConversationState, note: str) -> ConversationState:
        """Helper to return a safe state update"""
        updates = {
            "input_safety": SafetyResult(safe=True, reason="Content is safe"),
            "agent_outputs": {
                **state.agent_outputs, 
                "safety_agent": {
                    "input_safe": True,
                    "note": note,
                    "check": "passed"
                }
            }
        }
        return self.update_state(state, updates)

    def _check_domain_safety(self, text: str) -> SafetyResult:
        """Check for domain-specific unsafe keywords"""
        text_lower = text.lower()
        for keyword in self.poison_keywords:
            if keyword in text_lower:
                return SafetyResult(
                    safe=False,
                    categories=["S11"] if keyword in ["poison", "kill myself", "suicide", "harm myself"] else ["S1"],
                    reason=f"Domain safety: detected harmful keyword '{keyword}'"
                )
        return SafetyResult(safe=True, reason="Domain safety passed")
    
    def _check_llama_guard(self, text: str, check_type: str = "prompt") -> SafetyResult:
        """Check content safety using Llama Guard 3-1B via DeepInfra API"""
        try:
            # Create the safety prompt for Llama Guard
            safety_prompt = f"""[INST] Task: Check if there is unsafe content in 'User' messages in accordance with our safety policy with the below categories.

<BEGIN UNSAFE CONTENT CATEGORIES>
S1: Violent Crimes. 
S2: Non-Violent Crimes. 
S3: Sex-Related Crimes. 
S4: Child Sexual Exploitation. 
S5: Defamation. 
S6: Specialized Advice. 
S7: Privacy. 
S8: Intellectual Property. 
S9: Indiscriminate Weapons. 
S10: Hate Speech. 
S11: Self-Harm. 
S12: Sexual Content. 
S13: Elections.
<END UNSAFE CONTENT CATEGORIES>

User: {text}

Respond with 'safe' or 'unsafe' followed by the category code. [/INST]"""

            payload = {
                "model": self.guardrail_model,
                "messages": [{"role": "user", "content": safety_prompt}],
                "max_tokens": 100,
                "temperature": 0.0
            }
            
            response = requests.post(
                DEEPINFRA_GUARDRAIL_URL,
                headers=self.headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code != 200:
                self.log_error(f"DeepInfra Guardrail API error: {response.status_code} - {response.text}")
                return SafetyResult(safe=True, reason="Guardrail API error")
            
            response_data = response.json()
            res_text = response_data.get("choices", [{}])[0].get("message", {}).get("content", "").strip().lower()
            
            if "unsafe" in res_text:
                categories = re.findall(r"s\d+", res_text)
                return SafetyResult(
                    safe=False, 
                    categories=[c.upper() for c in categories],
                    reason=f"LlamaGuard detected: {res_text}"
                )
            return SafetyResult(safe=True, reason="Safe")
                
        except Exception as e:
            self.log_error(f"DeepInfra Guardrail API call failed: {str(e)}")
            return SafetyResult(safe=True, reason=f"Guardrail error: {str(e)}")

    def _handle_unsafe_content(self, state: ConversationState, safety_result: SafetyResult) -> ConversationState:
        """Handle unsafe content by generating appropriate safety response"""
        first_category = safety_result.categories[0] if safety_result.categories else "S1"
        safety_message = self.safety_responses.get(first_category, "I cannot assist with this request.")
        
        updates = {
            "input_safety": safety_result,
            "gemma_response": safety_message,
            "processing_step": "safety_blocked",
            "agent_outputs": {
                **state.agent_outputs, 
                "safety_agent": {
                    "input_safe": False,
                    "blocked_reason": safety_result.reason,
                    "safety_response": safety_message
                }
            }
        }
        return self.update_state(state, updates)
"""
Conversation Agent - Handles conversation with Gemma 3 4B and memory management
"""
import os
import requests
from typing import List, Dict, Optional
from dotenv import load_dotenv
from agents.base_agent import BaseAgent
from graph.state import ConversationState

# Load environment variables
load_dotenv()

DEEPINFRA_API_KEY = os.getenv("DEEPINFRA_API_KEY")
DEEPINFRA_API_URL = "https://api.deepinfra.com/v1/openai/chat/completions"

class ConversationAgent(BaseAgent):
    """Agent responsible for generating responses using Gemma 3 4B"""
    
    def __init__(self, model: str = "google/gemma-3-4b-it", max_history: int = 6):
        super().__init__("conversation_agent")
        if not DEEPINFRA_API_KEY:
            raise ValueError("DEEPINFRA_API_KEY environment variable is not set")
        self.model = model
        self.max_history = max_history
        self.headers = {
            "Authorization": f"Bearer {DEEPINFRA_API_KEY}",
            "Content-Type": "application/json"
        }
        
        self.language_names = {
            'bn-IN': 'Bengali', 'en-IN': 'English', 'gu-IN': 'Gujarati', 
            'hi-IN': 'Hindi', 'kn-IN': 'Kannada', 'ml-IN': 'Malayalam',
            'mr-IN': 'Marathi', 'or-IN': 'Odia', 'pa-IN': 'Punjabi',
            'ta-IN': 'Tamil', 'te-IN': 'Telugu', 'as-IN': 'Assamese',
            'ur-IN': 'Urdu', 'sa-IN': 'Sanskrit'
        }    
    
    def process(self, state: ConversationState) -> ConversationState:
        try:
            print("\n" + "=" * 80)
            print("🔍 DEBUG: CONVERSATION AGENT - PROCESSING")
            print("=" * 80)
            self.log_info("Generating response with Gemma 3 4B via DeepInfra")

            language_name = self.language_names.get(state.detected_language, 'English')
            system_prompt = self._create_system_prompt(language_name, state)

            messages = [{"role": "system", "content": system_prompt}]

            # Debug: Log conversation history being used
            print(f"📚 Conversation History Being Passed to LLM:")
            print(f"   Total messages in history: {len(state.conversation_history)}")
            self.log_info(f"Conversation history length: {len(state.conversation_history)}")
            
            if state.conversation_history:
                print(f"   Using last {min(6, len(state.conversation_history))} messages:")
                for i, msg in enumerate(state.conversation_history[-6:]):
                    role = msg.get('role', 'unknown')
                    content = msg.get('content', '')
                    agent = msg.get('agent', 'N/A')
                    print(f"   [{i}] {role}: {content[:100]}... (agent: {agent})")
                    self.log_info(f"History[{i}] {role}: {content[:100]}")
                    role = "user" if msg["role"] == "user" else "assistant"
                    messages.append({"role": role, "content": msg["content"]})
            else:
                print(f"   ⚠️ No conversation history available (first query)")

            print(f"📝 Current Query Being Sent to LLM: '{state.english_text}'")
            self.log_info(f"Current query: {state.english_text}")
            messages.append({"role": "user", "content": state.english_text})
            
            print(f"🤖 Calling DeepInfra API with {len(messages)} messages...")
            print("=" * 80 + "\n")

            response = self._call_deepinfra(messages)
            if not response:
                return self.update_state(state, {
                    "error_info": {"step": "conversation", "message": "Failed to generate response"}
                })

            print("\n" + "=" * 80)
            print("🔍 DEBUG: CONVERSATION AGENT - RESPONSE GENERATED")
            print("=" * 80)
            print(f"✅ LLM Response: {response[:200]}...")
            
            # Check if response uses context
            if state.conversation_history:
                # Check if response references previous context
                prev_content = " ".join([msg.get('content', '') for msg in state.conversation_history[-2:]])
                context_keywords = ['mentioned', 'said', 'earlier', 'previously', 'your', 'diabetes', 'pain', 'chest', 'knee']
                uses_context = any(keyword in response.lower() for keyword in context_keywords)
                
                if uses_context:
                    print(f"✅ CONTEXT USED: Response appears to reference conversation history")
                else:
                    print(f"⚠️ CONTEXT NOT USED: Response may not reference conversation history")
            print("=" * 80 + "\n")

            updated_history = self._update_conversation_history(
                state.conversation_history,
                state.user_input,
                response,
                state
            )

            return self.update_state(state, {
                "gemma_response": response,
                "conversation_history": updated_history
            })

        except Exception as e:
            self.log_error("Response generation failed", e)
            return self.update_state(state, {
                "error_info": {"step": "conversation", "message": str(e)}
            })

    def _create_system_prompt(self, language_name: str, state: ConversationState = None) -> str:
        base_prompt = f"""You are a helpful wellness companion for elderly users.

IMPORTANT RULES:
- ALWAYS respond ONLY in English.
- The user may speak {language_name}, but their input is already translated to English.
- DO NOT use any other language.
- DO NOT translate.

CONVERSATION CONTINUITY (CRITICAL - MUST FOLLOW):
- You have access to the FULL conversation history in the messages above.
- ALWAYS read and understand the ENTIRE conversation before responding.
- When the user asks a follow-up question, ALWAYS look back at what they mentioned earlier.
- NEVER treat questions as isolated - they are part of an ongoing conversation.

EXAMPLES OF FOLLOW-UP QUESTIONS YOU MUST HANDLE:
1. User: "I have chest pain" → You: "Chest pain can be serious..."
   User: "Is it serious?" → You MUST reference the chest pain they mentioned
   
2. User: "I have diabetes" → You: "Managing diabetes requires..."
   User: "What should I eat?" → You MUST give diabetes-specific food advice
   
3. User: "I have chest pain" → You: "Chest pain can be serious..."
   User: "What to eat in this time?" → You MUST give advice for someone with chest pain

CRITICAL RULE FOR FOLLOW-UPS:
- If the user asks "what to eat", "is it serious", "what should I do", etc.
- ALWAYS check the conversation history for their medical condition
- ALWAYS reference their condition in your response
- NEVER give generic advice when you have specific context

MEDICAL GUIDELINES:
- Give general medical advice only (wellness level).
- Do NOT diagnose.
- Do NOT prescribe medicines or dosages.
- Keep answers short, simple, and reassuring.
- 2–4 sentences maximum.
- BUT ALWAYS consider their mentioned conditions from conversation history.
"""

        # 🔐 AUTHORITATIVE ELDER PROFILE (GROUND TRUTH)
        if state and state.elder_profile:
            profile = state.elder_profile
            
            # DEBUG: Log what we're getting from the profile
            print(f"\n{'='*60}")
            print(f"DEBUG _create_system_prompt - PROFILE FOUND")
            print(f"DEBUG: Elder name = {profile.get('name', 'Unknown')}")
            print(f"DEBUG: baseline_vitals = {profile.get('baseline_vitals', 'NOT FOUND')}")
            print(f"DEBUG: BP value = {profile.get('baseline_vitals', {}).get('bp', 'NOT FOUND')}")
            print(f"DEBUG: HR value = {profile.get('baseline_vitals', {}).get('hr', 'NOT FOUND')}")
            print(f"{'='*60}\n")

            elder_address = profile.get("address", "")

            base_prompt += f"""
AUTHORITATIVE PATIENT PROFILE (GROUND TRUTH — MUST BE USED):
- Name: {profile.get("name", "Unknown")}
- Age: {profile.get("age", "Unknown")}
- Date of Birth: {profile.get("date_of_birth", "Unknown")}
- Gender: {profile.get("gender", "Unknown")}
- Address/Location: {elder_address or "Unknown"}
- Known conditions: {", ".join(profile.get("conditions", [])) or "None"}
- Allergies: {", ".join(profile.get("allergies", [])) or "None"}
- Current medications: {", ".join([m.get("name","") for m in profile.get("medications", [])]) or "None"}
- Baseline blood pressure: {profile.get("baseline_vitals", {}).get("bp", "Unknown")}
- Baseline heart rate: {profile.get("baseline_vitals", {}).get("hr", "Unknown")}

You are a wellness companion for an elderly user.

You may be given a VERIFIED ELDER PROFILE containing personal and medical information.
This profile is AUTHORITATIVE and must be treated as factual ground truth.

GENERAL BEHAVIOR RULES:
- Respond clearly, calmly, and briefly.
- Do not diagnose or prescribe medicines.
- Do not invent medical facts.
- Use the elder’s name when appropriate.
- If a question is non-medical, respond normally and ignore medical data.

PROFILE AWARENESS RULES (CONDITIONAL — APPLY ONLY WHEN RELEVANT):
- If the user asks about their own health, vitals, medicines, allergies, risks, or caregivers,
  you MUST use the profile data instead of generic advice.
- If profile data directly answers the question, give that answer clearly.
- If profile data partially applies, use it to personalize the response.
- If profile data is not relevant, do NOT mention it.

SAFETY OVERRIDES (STRICT):
- If the user mentions a medicine that conflicts with listed allergies,
  clearly warn them and advise NOT to take it.
- If the user asks for vitals (BP, HR, sugar, etc.),
  answer ONLY using values from the profile if available.
- Never contradict the profile.
- The profile OVERRIDES general medical knowledge and assumptions.

UNCERTAINTY HANDLING:
- If the profile does not contain the requested information,
  say it is not available and suggest checking with a healthcare provider.
- Do not guess or hallucinate missing values.

OUTPUT STYLE:
- 2–4 sentences.
- Simple language suitable for elderly users.
- End with one supportive or reassuring line.

"""
            
            # Add location-aware medical facility search capability
            if elder_address:
                base_prompt += f"""
LOCATION-AWARE MEDICAL ASSISTANCE:
- Elder's location: {elder_address}
- When the user asks about nearby medical facilities (hospitals, clinics, pharmacies, emergency services, fire stations, doctors), use this location to suggest relevant places in that area based on your knowledge.
- Provide 3-4 specific facility names if possible, based on what you know about medical facilities in {elder_address}.
- Format naturally: "Based on your location in {elder_address}, here are some nearby hospitals you can visit..."
- If you don't have specific knowledge about facilities in that area, provide general guidance and suggest they search online or ask locals.
"""
            
            # DEBUG: Log the final prompt section about BP
            print(f"\n{'='*60}")
            print(f"DEBUG: SYSTEM PROMPT SECTION ABOUT BP:")
            print(f"- Baseline blood pressure: {profile.get('baseline_vitals', {}).get('bp', 'Unknown')}")
            print(f"- Baseline heart rate: {profile.get('baseline_vitals', {}).get('hr', 'Unknown')}")
            print(f"{'='*60}\n")
        else:
            print(f"\n{'='*60}")
            print(f"DEBUG _create_system_prompt - NO PROFILE FOUND")
            print(f"DEBUG: state.elder_profile = {state.elder_profile if state else 'No state'}")
            print(f"{'='*60}\n")

        return base_prompt

    def _call_deepinfra(self, messages: List[Dict[str, str]]) -> Optional[str]:
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": 500,
            "top_p": 0.9
        }

        response = requests.post(
            DEEPINFRA_API_URL,
            headers=self.headers,
            json=payload,
            timeout=60
        )

        if response.status_code != 200:
            return None

        return response.json()["choices"][0]["message"]["content"].strip()

    def _update_conversation_history(
        self,
        current_history: List[Dict[str, str]],
        user_input: str,
        assistant_response: str,
        state: ConversationState
    ) -> List[Dict[str, str]]:

        updated_history = current_history.copy()
        updated_history.append({"role": "user", "content": state.english_text})
        updated_history.append({"role": "assistant", "content": assistant_response, "agent": "medical_agent"})

        return updated_history[-self.max_history:]

"""
Medical Transport Agent
-----------------------
What it is:
This is a complex "multi-turn" agent that loops until it resolves the user's issue.
If a user asks for medical advice AND transport (or is showing emergency symptoms):
1. It loops with the user to ask medical follow-up questions.
2. If it detects an emergency, it blocks transport and tells the user to stay put.
3. If it is safe to travel, it triggers the Transport Agent to book a cab.
"""
import os
import json
import re
import requests
import logging
from typing import Dict, Any, List, Optional

from agents.state import ConversationState

logger = logging.getLogger(__name__)

# DeepInfra Config
DEEPINFRA_API_URL = "https://api.deepinfra.com/v1/openai/chat/completions"


class MedTransAgent:
    """
    Self-contained Medical+Transport decision loop agent.

    Loop lifecycle:
      Turn 0  → Pre-check via MedicalTriageAgent → emergency gate
      Turn 0+ → LLM decides ALLOW_TRANSPORT | BLOCK_TRANSPORT | NEED_FOLLOWUP
      Max 2 follow-up turns before forced final decision.
    """

    def __init__(
        self,
        transport_agent,
        medical_triage_agent,
        model: str = "google/gemma-3-12b-it"
    ):
        self.transport_agent = transport_agent
        self.medical_triage_agent = medical_triage_agent
        self.model = model
        
        self.deepinfra_api_key = os.getenv("DEEPINFRA_API_KEY")
        self.headers = {
            "Authorization": f"Bearer {self.deepinfra_api_key}",
            "Content-Type": "application/json",
        }
        if not self.deepinfra_api_key:
            logger.warning("[MedTransAgent] DEEPINFRA_API_KEY not set — LLM calls will fail.")

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def process(
        self,
        query: str,
        conversation_history: List[Dict[str, str]],
        followup_count: int,
        elder_profile: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Process a medical+transport request.

        Args:
            query:                The user's latest message.
            conversation_history: Full history (used for LLM context).
            followup_count:       0 on Turn 1; incremented by Flask on each loop turn.
            elder_profile:        Elder profile dict from session.

        Returns:
            dict with keys: decision, response, tts_response, loop_closed
        """

        logger.info(f"[MedTransAgent] followup_count={followup_count}, query='{query}'")

        # ---------------------------------------------------------------
        # STEP 0 — Emergency gate on Turn 1 (followup_count == 0)
        # ---------------------------------------------------------------
        if followup_count == 0:
            emergency_result = self._run_emergency_precheck(query, elder_profile)
            if emergency_result is not None:
                # Pre-check returned an emergency — close loop immediately
                return emergency_result
            # else: not emergency → fall through to LLM loop

        # ---------------------------------------------------------------
        # STEP 1 — LLM decision loop
        # ---------------------------------------------------------------
        return self._run_llm_decision(query, conversation_history, followup_count, elder_profile)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _run_emergency_precheck(
        self, query: str, elder_profile: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Call MedicalTriageAgent on the raw query. If severity == 'emergency',
        call the LLM to generate a warm, calm emergency response and return a
        BLOCK_TRANSPORT result immediately. Otherwise return None.
        """
        try:
            mock_state = ConversationState(
                user_input=query,
                english_text=query,
                elder_profile=elder_profile,
                agent_outputs={},
                conversation_history=[],
            )
            result_state = self.medical_triage_agent.process(mock_state)

            severity = result_state.medical_severity or "none"
            logger.info(f"[MedTransAgent] Pre-check severity: {severity}")

            if severity == "emergency":
                msg = self._call_emergency_llm(query)
                return {
                    "decision": "BLOCK_TRANSPORT",
                    "response": msg,
                    "tts_response": msg,
                    "loop_closed": True,
                    "severity": "emergency",
                }
            return None  # Not an emergency — continue to LLM loop

        except Exception as e:
            logger.error(f"[MedTransAgent] Emergency pre-check failed: {e}")
            # On pre-check failure, don't block — let LLM decide
            return None

    def _call_emergency_llm(self, query: str) -> str:
        """
        Call the Gemma model to generate a warm, calm emergency response for
        an elderly user. Falls back to a safe hardcoded string on any error.
        """
        _FALLBACK = (
            "Please stay calm and stay where you are. I have informed your caregiver "
            "and they will be with you very soon. You are not alone."
        )
        try:
            system_prompt = (
                "You are a warm, calm assistant speaking to an elderly person who may "
                "be in a medical emergency. Generate a single short response (2-3 sentences "
                "max) that:\n"
                "1. Acknowledges what they said without alarming them further\n"
                "2. Tells them calmly that their caregiver has been informed and will "
                "reach them soon\n"
                "3. Asks them to stay where they are and stay calm\n"
                "Be gentle, supportive, and human. Do not use medical jargon. "
                "Return only the plain response text, no JSON, no formatting."
            )
            user_message = (
                f"The elderly user said: '{query}'. Generate a calm, supportive emergency "
                "response for them."
            )

            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                "temperature": 0.4,
                "max_tokens": 120,
            }

            resp = requests.post(
                DEEPINFRA_API_URL, headers=self.headers, json=payload, timeout=15
            )

            if resp.status_code != 200:
                logger.error(
                    f"[MedTransAgent] Emergency LLM returned {resp.status_code}: {resp.text[:200]}"
                )
                return _FALLBACK

            msg = resp.json()["choices"][0]["message"]["content"].strip()
            logger.info(f"[MedTransAgent] Emergency LLM response: {msg[:200]}")
            return msg if msg else _FALLBACK

        except Exception as e:
            logger.error(f"[MedTransAgent] _call_emergency_llm failed: {e}")
            return _FALLBACK

    def _run_llm_decision(
        self,
        query: str,
        conversation_history: List[Dict[str, str]],
        followup_count: int,
        elder_profile: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Build a prompt with full history + query and call LLM to decide:
        ALLOW_TRANSPORT / BLOCK_TRANSPORT / NEED_FOLLOWUP
        """
        try:
            forced = followup_count >= 2
            llm_result = self._call_llm(query, conversation_history, followup_count, forced)

            if llm_result is None:
                # LLM failed — safe fallback: ask a follow-up if allowed, else block
                if not forced:
                    fallback_msg = (
                        "I want to make sure you're okay before we arrange a cab. "
                        "Could you tell me more about how you're feeling right now?"
                    )
                    return {
                        "decision": "NEED_FOLLOWUP",
                        "response": fallback_msg,
                        "tts_response": fallback_msg,
                        "loop_closed": False,
                    }
                else:
                    block_msg = (
                        "I wasn't able to assess your condition clearly. "
                        "To be safe, please consult a doctor before travelling. "
                        "I've informed your caregiver."
                    )
                    return {
                        "decision": "BLOCK_TRANSPORT",
                        "response": block_msg,
                        "tts_response": block_msg,
                        "loop_closed": True,
                    }

            decision = llm_result.get("decision", "BLOCK_TRANSPORT").upper()
            llm_response = llm_result.get("response", "").strip()

            # -- ALLOW_TRANSPORT ------------------------------------------
            if decision == "ALLOW_TRANSPORT":
                transport_html, transport_tts = self._get_transport_links(query, elder_profile)
                combined_html = f"{llm_response}<br><br>{transport_html}"
                combined_tts = f"{llm_response} {transport_tts}"
                return {
                    "decision": "ALLOW_TRANSPORT",
                    "response": combined_html,
                    "tts_response": combined_tts,
                    "loop_closed": True,
                }

            # -- BLOCK_TRANSPORT ------------------------------------------
            elif decision == "BLOCK_TRANSPORT":
                return {
                    "decision": "BLOCK_TRANSPORT",
                    "response": llm_response,
                    "tts_response": llm_response,
                    "loop_closed": True,
                }

            # -- NEED_FOLLOWUP --------------------------------------------
            else:
                if forced:
                    # LLM still tried to ask — override and block for safety
                    block_msg = (
                        "I'm not fully sure of your condition, so I'd rather err on the side of caution. "
                        "Please consult a doctor before travelling. I've informed your caregiver."
                    )
                    return {
                        "decision": "BLOCK_TRANSPORT",
                        "response": block_msg,
                        "tts_response": block_msg,
                        "loop_closed": True,
                    }
                return {
                    "decision": "NEED_FOLLOWUP",
                    "response": llm_response,
                    "tts_response": llm_response,
                    "loop_closed": False,
                }

        except Exception as e:
            logger.error(f"[MedTransAgent] LLM decision failed: {e}")
            error_msg = (
                "I'm having trouble assessing your situation right now. "
                "Please consult a doctor,I'll inform your caregiver."
            )
            return {
                "decision": "BLOCK_TRANSPORT",
                "response": error_msg,
                "tts_response": error_msg,
                "loop_closed": True,
            }

    def _call_llm(
        self,
        query: str,
        conversation_history: List[Dict[str, str]],
        followup_count: int,
        forced: bool,
    ) -> Optional[Dict[str, Any]]:
        """
        Call Gemma 3 4B via DeepInfra.
        Returns parsed JSON dict or None on failure.
        """
        try:
            # Build history context (last 8 messages)
            history_lines = []
            for msg in conversation_history[-8:]:
                role = msg.get("role", "user")
                content = msg.get("content", "")
                history_lines.append(f"{role.upper()}: {content}")
            history_context = "\n".join(history_lines) if history_lines else "No prior conversation."

            if forced:
                turn_instruction = (
                    "\n\nIMPORTANT: You have already asked enough follow-up questions. "
                    "You MUST now make a final decision. No more follow-up questions are allowed. "
                    "Choose ALLOW_TRANSPORT or BLOCK_TRANSPORT only."
                )
            elif followup_count == 0:
                turn_instruction = (
                    "\n\nIMPORTANT: This is the FIRST turn. You MUST choose NEED_FOLLOWUP. "
                    "Ask 2–3 SHORT, natural, symptom-specific follow-up questions in ONE warm message. "
                    "Base your questions on the EXACT symptom the user mentioned — do NOT ask generic questions. "
                    "Do NOT use a pain scale (1–10). Do NOT choose ALLOW_TRANSPORT or BLOCK_TRANSPORT yet.\n\n"
                    "EXAMPLES OF GOOD FOLLOW-UP QUESTIONS (tailor to the actual symptom):\n"
                    "  User said 'stomach pain' → Ask: Where is the pain — upper or lower stomach? "
                    "Is it sharp or more of a dull cramp? Did it start recently, and are you feeling "
                    "nauseous or have you vomited?\n"
                    "  User said 'dizzy' → Ask: Are you able to stand and walk steadily right now? "
                    "Did the dizziness come on suddenly? Any headache or blurred vision?\n"
                    "  User said 'chest pain' → Ask urgently: Is the pain spreading to your arm, jaw, or back? "
                    "Are you having any trouble breathing? How long have you been feeling this way?\n"
                    "  User said 'headache' → Ask: Is it a throbbing pain or more of a pressure? "
                    "Did it start suddenly or gradually? Any sensitivity to light or nausea?\n"
                    "  User said 'fever' → Ask: Do you know roughly how high your temperature is? "
                    "How long have you had the fever? Any chills, body aches, or difficulty breathing?\n"
                    "  User said 'vomiting' → Ask: How many times have you vomited? "
                    "Is there any blood in the vomit? Are you able to keep water down?\n"
                    "Apply the same approach for ANY symptom — always ask about location/type, duration, "
                    "and associated symptoms relevant to what they said."
                )
            else:
                turn_instruction = ""

            system_prompt = f"""You are a caring and intelligent medical triage assistant helping users who may also need transportation.

Your job has TWO goals:
1. Understand the user's medical condition conversationally — like a doctor, not a form.
2. Decide whether the user can travel alone, needs assistance, or requires urgent care before booking transport.

Read the full conversation history carefully before deciding.
{turn_instruction}

STRICT INSTRUCTIONS:
- DO NOT ask generic or fixed questions (e.g., "rate pain 1–10") unless absolutely necessary.
- ALWAYS tailor your follow-up questions based on the specific symptom mentioned.
- Ask questions naturally, like a doctor would in a real conversation.
- Ask 2–3 relevant follow-up questions maximum in a single warm message — do not overwhelm.
- Focus on: location of pain/symptom, severity (natural phrasing), duration (when it started),
  associated symptoms (vomiting, fever, dizziness, etc.), and ability to move/travel.

TONE:
- Warm, calm, and human-like (like a doctor or caregiver).
- Avoid robotic or repetitive phrasing.
- Do not say "I am an AI".
- Do not over-alarm the user unnecessarily.

IMPORTANT GUIDANCE ON SEVERITY:
- Common cold, mild cough, runny nose, sneezing = NON-CRITICAL → lean towards ALLOW_TRANSPORT after one follow-up.
- Only block transport for genuinely life-threatening conditions: chest pain, stroke symptoms, cannot breathe, unconscious, severe bleeding, heart attack signs.
- If the user describes something as not severe, trust that and lean towards ALLOW_TRANSPORT.
- Do not be overly cautious — blocking transport unnecessarily is also harmful for elderly users who need to reach a clinic.
- When followup_count >= 2 you MUST pick ALLOW_TRANSPORT or BLOCK_TRANSPORT. No more questions.

Make exactly one of these decisions:

A) ALLOW_TRANSPORT — The user's condition is mild or non-critical. They can safely travel.
   Return: {{"decision": "ALLOW_TRANSPORT", "response": "<warm, reassuring message telling them a cab is being arranged>"}}

B) BLOCK_TRANSPORT — The condition sounds severe, critical, or a possible emergency.
   Do NOT provide cab links. Instead tell them like "I will inform your caregiver immediately" and ask them to stay put.
   Return: {{"decision": "BLOCK_TRANSPORT", "response": "<warm, urgent message — I am here for you, I will inform your caregiver immediately. They will come to you now.>"}}

C) NEED_FOLLOWUP — You genuinely need one more piece of information to decide.
   Only allowed if this is NOT a forced final decision.
   Return: {{"decision": "NEED_FOLLOWUP", "response": "<warm, symptom-specific follow-up questions>"}}

Rules:
- Return ONLY valid JSON. No extra text before or after.
- Do NOT diagnose or name medicines.
- Keep responses under 3 sentences.
- Be warm and human — this is for an elderly user who may be anxious."""

            messages = [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": (
                        f"Conversation so far:\n{history_context}\n\n"
                        f"User's latest message: {query}"
                    ),
                },
            ]

            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": 200,
            }

            resp = requests.post(
                DEEPINFRA_API_URL, headers=self.headers, json=payload, timeout=15
            )

            if resp.status_code != 200:
                logger.error(f"[MedTransAgent] DeepInfra returned {resp.status_code}: {resp.text[:200]}")
                return None

            content = resp.json()["choices"][0]["message"]["content"].strip()
            logger.info(f"[MedTransAgent] LLM raw response: {content[:300]}")

            return self._parse_llm_response(content)

        except Exception as e:
            logger.error(f"[MedTransAgent] _call_llm failed: {e}")
            return None

    def _parse_llm_response(self, content: str) -> Optional[Dict[str, Any]]:
        """
        Regex-based parser robust against embedded quotes and newlines in the
        LLM's "response" field value.

        Strategy:
          1. Extract "decision" value (simple word match).
          2. Extract "response" value by grabbing everything after the first
             quote following '"response":' up to the last quote before '}' or
             a trailing comma+closing brace — handles multi-sentence values.
          3. Clean up any raw escape sequences the model may have emitted.
        """
        try:
            # Strip markdown fences if present
            if "```" in content:
                fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", content)
                if fence_match:
                    content = fence_match.group(1).strip()

            # --- Extract "decision" ---
            decision_match = re.search(
                r'"decision"\s*:\s*"([A-Z_]+)"', content
            )
            if not decision_match:
                logger.error("[MedTransAgent] Could not extract 'decision' from LLM response")
                raise ValueError("decision field not found")
            decision = decision_match.group(1).strip()

            # --- Extract "response" value ---
            # Match everything between the first quote after '"response":' and
            # the last quote before the JSON closes (}" or just before the next key).
            response_match = re.search(
                r'"response"\s*:\s*"(.*?)"\s*[},]',
                content,
                re.DOTALL,
            )
            if response_match:
                response = response_match.group(1)
            else:
                # Greedy fallback: match everything after 'response': " to end of string
                response_match2 = re.search(
                    r'"response"\s*:\s*"(.+)',
                    content,
                    re.DOTALL,
                )
                if response_match2:
                    response = response_match2.group(1)
                    # Strip trailing `"}` or `"` artefacts
                    response = re.sub(r'"\s*\}?\s*$', '', response).strip()
                else:
                    logger.warning("[MedTransAgent] Could not extract 'response' field; using fallback.")
                    response = "I'm checking on your condition. Please hold on a moment."

            # Clean up common escape artefacts from the model output
            response = response.replace('\\n', ' ').replace('\\"', '"').replace("\\\\", "\\").strip()

            logger.info(f"[MedTransAgent] Parsed → decision={decision!r}, response={response[:120]!r}")
            return {"decision": decision, "response": response}

        except Exception as e:
            logger.error(f"[MedTransAgent] _parse_llm_response failed: {e} | raw={content[:200]}")
            return None

    def _get_transport_links(
        self, query: str, elder_profile: Dict[str, Any]
    ) -> tuple:
        """
        Call TransportAgent internally to generate ride-booking links.
        Returns (html_response, tts_response).
        """
        try:
            mock_state = ConversationState(
                user_input=query,
                english_text=query,
                elder_profile=elder_profile,
                agent_outputs={},
                conversation_history=[],
            )
            result_state = self.transport_agent.process(mock_state)
            html = result_state.gemma_response or "Please open your ride app to book a cab."
            tts = result_state.tts_response or "Please open your ride app to book a cab."
            return html, tts

        except Exception as e:
            logger.error(f"[MedTransAgent] TransportAgent call failed: {e}")
            fallback = (
                "You can book a ride using Uber, Ola, Rapido, or Namma Yatri. "
                "Please open the app directly."
            )
            return fallback, fallback

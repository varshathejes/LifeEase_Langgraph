"""
Shared state model for all agents.
ConversationState is the single data object passed through every agent's process() method.
"""
from typing import Dict, List, Optional, Any
from pydantic import BaseModel


class SafetyResult(BaseModel):
    safe: bool
    categories: List[str] = []
    reason: str = ""


class ConversationState(BaseModel):
    # Input
    user_input: str = ""
    english_text: str = ""
    input_type: str = "text"          # "text" | "audio"
    audio_file_path: Optional[str] = None

    # Language
    detected_language: str = "en-IN"

    # Session
    session_id: str = ""
    conversation_history: List[Dict[str, str]] = []

    # Elder profile (loaded from DB per session)
    elder_profile: Optional[Dict[str, Any]] = None

    # Medical triage results
    medical_triage_detected: bool = False
    medical_triage_response: str = ""
    medical_severity: str = "none"    # "none" | "low" | "medium" | "high" | "emergency"
    medical_tags: List[str] = []

    # Transport results
    transport_request_detected: bool = False
    transport_destination: str = ""
    transport_data: Optional[Dict[str, Any]] = None

    # Response
    gemma_response: str = ""          # HTML display response
    tts_response: str = ""            # Clean plain-text for TTS
    final_response: str = ""
    audio_url: Optional[str] = None

    # Agent outputs (keyed by agent name)
    agent_outputs: Dict[str, Any] = {}

    # Error / debug
    error_info: Dict[str, Any] = {}
    processing_step: str = "start"

    class Config:
        arbitrary_types_allowed = True

"""
State management for the LangGraph health companion workflow
"""
from typing import Dict, List, Optional, Any
from pydantic import BaseModel
from langchain_core.messages import BaseMessage


class SafetyResult(BaseModel):
    """Safety check result"""
    safe: bool
    categories: List[str] = []
    reason: str = ""


class ConversationState(BaseModel):
    """Shared state across all agents in the workflow"""
    
    # Input processing
    user_input: str = ""
    input_type: str = "text"  # "text" or "audio"
    audio_file_path: Optional[str] = None
    
    # Language processing
    detected_language: str = "en-IN"
    english_text: str = ""
    
    # Safety checks
    input_safety: Optional[SafetyResult] = None
    output_safety: Optional[SafetyResult] = None
    
    # Conversation
    conversation_history: List[Dict[str, str]] = []
    gemma_response: str = ""
    
    # Output
    final_response: str = ""
    tts_response: str = ""  # Clean text version for TTS (without HTML)
    audio_url: Optional[str] = None
    
    # Session management
    session_id: str = ""
    
    # Error handling
    error_info: Dict[str, Any] = {}
    processing_step: str = "start"
    
    # Agent communication
    agent_outputs: Dict[str, Any] = {}
    
    # Store original transcript for audio input
    original_transcript: str = ""
    
    # Elder Profile Integration
    elder_profile: Optional[Dict[str, Any]] = None
    elder_context_loaded: bool = False
    elder_identified: bool = False
    
    # Medical Triage Integration
    medical_triage_detected: bool = False
    medical_triage_response: str = ""
    medical_severity: str = "none"
    medical_tags: List[str] = []
    
    # Transport Integration
    transport_request_detected: bool = False
    transport_destination: str = ""
    transport_data: Optional[Dict[str, Any]] = None
    
    class Config:
        arbitrary_types_allowed = True


class AgentResult(BaseModel):
    """Standard result format for all agents"""
    success: bool
    data: Dict[str, Any] = {}
    error: Optional[str] = None
    next_step: Optional[str] = None
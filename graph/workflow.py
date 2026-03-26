"""
LangGraph workflow definition for the health companion
"""
import logging
from typing import Dict, Any
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from graph.state import ConversationState
from data.elder_profiles import elder_profile_manager
from agents.input_agent import InputAgent
from agents.profile_agent import ProfileAgent
from agents.medical_triage_agent import MedicalTriageAgent
from agents.safety_agent import SafetyAgent
from agents.manager_agent import ManagerAgent
from agents.conversation_agent import ConversationAgent
from agents.general_agent import GeneralAgent
from agents.transport_agent import TransportAgent
from agents.weather_agent import WeatherAgent
from agents.output_safety_agent import OutputSafetyAgent
from agents.response_agent import ResponseAgent


class HealthCompanionWorkflow:
    """LangGraph workflow for the health companion application"""
    
    # In workflow.py, update the __init__ method:
    def __init__(self, sarvam_client, session_id: str, openai_api_key: str = None):
        self.sarvam_client = sarvam_client
        self.session_id = session_id
        self.openai_api_key = openai_api_key
        self.logger = logging.getLogger("workflow")
        
        # Initialize agents
        self.input_agent = InputAgent(sarvam_client)
        self.profile_agent = ProfileAgent()
        self.medical_triage_agent = MedicalTriageAgent()
        self.safety_agent = SafetyAgent()  
        self.manager_agent = ManagerAgent(openai_api_key)  # Pass OpenAI key for LLM classification
        self.conversation_agent = ConversationAgent()
        self.general_agent = GeneralAgent(openai_api_key) if openai_api_key else None
        self.transport_agent = TransportAgent()
        self.weather_agent = WeatherAgent()
        self.output_safety_agent = OutputSafetyAgent()  
        self.response_agent = ResponseAgent(sarvam_client, session_id)
        
        # Build workflow
        self.workflow = self._build_workflow()
    
    def log_info(self, message: str):
        """Log info message"""
        self.logger.info(message)
    
    def _build_workflow(self) -> StateGraph:
        """Build the LangGraph workflow"""
        
        # Create state graph
        workflow = StateGraph(ConversationState)
        
        # Add nodes (agents)
        workflow.add_node("input_processing", self._input_node)
        workflow.add_node("profile_identification", self._profile_node)
        workflow.add_node("medical_triage", self._medical_triage_node)
        workflow.add_node("safety_check", self._safety_node)
        workflow.add_node("manager_routing", self._manager_node)
        workflow.add_node("medical_conversation", self._conversation_node)
        workflow.add_node("general_conversation", self._general_node)
        workflow.add_node("transport_booking", self._transport_node)
        workflow.add_node("weather_info", self._weather_node)
        workflow.add_node("output_safety", self._output_safety_node)
        workflow.add_node("response_generation", self._response_node)
        
        # Define edges (flow)
        workflow.set_entry_point("input_processing")
        
        # Input -> Profile Identification
        workflow.add_edge("input_processing", "profile_identification")
        
        # Profile -> Medical Triage
        workflow.add_edge("profile_identification", "medical_triage")
        
        # Medical Triage -> Safety Check (always continue through normal flow)
        workflow.add_edge("medical_triage", "safety_check")
        
        # Safety Check -> Manager (if safe) or Response (if unsafe)
        workflow.add_conditional_edges(
            "safety_check",
            self._safety_router,
            {
                "safe": "manager_routing",
                "unsafe": "response_generation"  # Skip conversation, go directly to response
            }
        )
        
        # Manager -> Medical, General, Transport, Weather, or Emergency Bypass
        workflow.add_conditional_edges(
            "manager_routing",
            self._manager_router,
            {
                "medical": "medical_conversation",
                "general": "general_conversation",
                "transport": "transport_booking",
                "weather": "weather_info",
                "emergency_bypass": "output_safety"  # Skip conversation, go directly to output safety
            }
        )
        
        # All conversation types -> Output Safety
        workflow.add_edge("medical_conversation", "output_safety")
        workflow.add_edge("general_conversation", "output_safety")
        workflow.add_edge("transport_booking", "output_safety")
        workflow.add_edge("weather_info", "output_safety")
        
        # Output Safety -> Response Generation
        workflow.add_edge("output_safety", "response_generation")
        
        # Response Generation -> END
        workflow.add_edge("response_generation", END)
        
        return workflow
    
    def _input_node(self, state: ConversationState) -> ConversationState:
        """Input processing node"""
        return self.input_agent.process(state)
    
    def _profile_node(self, state: ConversationState) -> ConversationState:
        """Profile identification node"""
        return self.profile_agent.process(state)
    
    def _medical_triage_node(self, state: ConversationState) -> ConversationState:
        """Medical triage analysis node"""
        return self.medical_triage_agent.process(state)
    
    def _safety_node(self, state: ConversationState) -> ConversationState:
        """Safety check node"""
        return self.safety_agent.process(state)
    
    def _manager_node(self, state: ConversationState) -> ConversationState:
        """Manager routing node"""
        return self.manager_agent.process(state)
    
    def _conversation_node(self, state: ConversationState) -> ConversationState:
        """Medical conversation generation node"""
        return self.conversation_agent.process(state)
    
    def _general_node(self, state: ConversationState) -> ConversationState:
        """General conversation generation node"""
        if not self.general_agent:
            # Fallback to medical agent if OpenAI not available
            self.log_info("OpenAI not available, falling back to medical agent")
            return self.conversation_agent.process(state)
        return self.general_agent.process(state)
    
    def _transport_node(self, state: ConversationState) -> ConversationState:
        """Transport booking node"""
        return self.transport_agent.process(state)
    
    def _weather_node(self, state: ConversationState) -> ConversationState:
        """Weather information node"""
        return self.weather_agent.process(state)
    
    def _output_safety_node(self, state: ConversationState) -> ConversationState:
        """Output safety check node"""
        return self.output_safety_agent.process(state)
    
    def _response_node(self, state: ConversationState) -> ConversationState:
        """Response generation node"""
        return self.response_agent.process(state)
    
    def _safety_router(self, state: ConversationState) -> str:
        """Route based on safety check results"""
        if state.input_safety and not state.input_safety.safe:
            return "unsafe"
        return "safe"
    
    def _manager_router(self, state: ConversationState) -> str:
        """Route based on manager agent decision"""
        manager_output = state.agent_outputs.get("manager_agent", {})
        route_decision = manager_output.get("route_decision", "medical")
        
        # Handle emergency bypass (medical triage already provided response)
        if route_decision == "emergency_bypass":
            return "emergency_bypass"
        
        # Check for weather request (high priority)
        if route_decision == "weather":
            return "weather"
        
        # Check for transport request (high priority after emergency)
        if route_decision == "transport":
            return "transport"
        
        # If OpenAI is not available, route general queries to medical
        if route_decision == "general" and not self.general_agent:
            return "medical"
        
        return route_decision
    
    def compile(self) -> StateGraph:
        """Compile the workflow"""
        # Add memory for conversation persistence
        memory = MemorySaver()
        return self.workflow.compile(checkpointer=memory)
    
    def process_input(self, user_input: str, input_type: str = "text", 
                     audio_file_path: str = None, conversation_history: list = None) -> Dict[str, Any]:
        """
        Process user input through the complete workflow
        
        Args:
            user_input: User's text input
            input_type: "text" or "audio"
            audio_file_path: Path to audio file if input_type is "audio"
            conversation_history: Previous conversation history
            
        Returns:
            Dict with response, audio_url, and processing info
        """
        
        # Create initial state
        initial_state = ConversationState(
            user_input=user_input,
            input_type=input_type,
            audio_file_path=audio_file_path,
            session_id=self.session_id,
            conversation_history=conversation_history or []
        )
        
        # Note: Elder profile will be loaded by profile_agent after input processing
        # This ensures audio transcription happens first

        # Compile and run workflow
        app = self.compile()
        
        # Run the workflow
        config = {"configurable": {"thread_id": self.session_id}}
        result = app.invoke(initial_state, config=config)
        
        # Extract results
        return {
            "success": not bool(result.get("error_info")),
            "transcript": result.get("original_transcript") if result.get("input_type") == "audio" else None,  # Return original transcript
            "response": result.get("final_response", ""),
            "audio_url": result.get("audio_url"),
            "language": result.get("detected_language", "en"),
            "conversation_history": result.get("conversation_history", []),
            "processing_info": {
                "agents_used": list((result.get("agent_outputs") or {}).keys()),
                "processing_step": result.get("processing_step"),
                "safety_checks": {
                    "input_safe": (
                        result.get("input_safety", {}).get("safe")
                        if isinstance(result.get("input_safety"), dict)
                        else getattr(result.get("input_safety"), "safe", None)
                    ),
                    "output_safe": (
                        result.get("output_safety", {}).get("safe")
                        if isinstance(result.get("output_safety"), dict)
                        else getattr(result.get("output_safety"), "safe", None)
                    )
                }
            },
            "error": result.get("error_info")
        }

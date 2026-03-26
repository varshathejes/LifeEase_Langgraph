"""
Adapters to integrate existing LangGraph agents with async orchestrator
"""
import logging
from typing import Dict, Any
from graph.state import ConversationState


logger = logging.getLogger(__name__)


class AgentAdapter:
    """Base adapter for converting between orchestrator and LangGraph agent interfaces"""
    
    def __init__(self, agent_instance):
        """
        Initialize adapter with agent instance
        
        Args:
            agent_instance: Instance of a LangGraph agent
        """
        self.agent = agent_instance
        self.agent_name = agent_instance.__class__.__name__
    
    def execute(self, agent_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute agent with orchestrator input format
        
        Args:
            agent_input: Dict with query, profile, conversation_history, previous_results
            
        Returns:
            Standardized result dict
        """
        try:
            # Convert orchestrator input to ConversationState
            state = self._create_conversation_state(agent_input)
            
            # Execute agent
            result_state = self.agent.process(state)
            
            # Convert result back to orchestrator format
            return self._extract_result(result_state, agent_input)
            
        except Exception as e:
            logger.error(f"{self.agent_name} execution failed: {e}")
            return {
                "agent_name": self.agent_name,
                "response": f"Error: {str(e)}",
                "structured_data": {},
                "error": str(e),
                "success": False
            }
    
    def _create_conversation_state(self, agent_input: Dict[str, Any]) -> ConversationState:
        """Convert orchestrator input to ConversationState"""
        return ConversationState(
            user_input=agent_input.get("query", ""),
            english_text=agent_input.get("query", ""),
            conversation_history=agent_input.get("conversation_history", []),
            elder_profile=agent_input.get("profile", {}),
            agent_outputs=agent_input.get("previous_results", {})
        )
    
    def _extract_result(self, state: ConversationState, original_input: Dict[str, Any]) -> Dict[str, Any]:
        """Extract result from ConversationState"""
        # Default implementation - override in subclasses
        response = state.gemma_response or state.final_response or "No response generated"
        
        return {
            "agent_name": self.agent_name,
            "response": response,
            "structured_data": state.agent_outputs.get(self.agent.name, {}),
            "success": True
        }


class MedicalAgentAdapter(AgentAdapter):
    """Adapter for Medical Triage Agent"""
    
    def _extract_result(self, state: ConversationState, original_input: Dict[str, Any]) -> Dict[str, Any]:
        """Extract medical-specific result"""
        medical_output = state.agent_outputs.get("medical_triage_agent", {})

        response = state.medical_triage_response or state.gemma_response or "Medical assessment complete"

        return {
            "agent_name": "medical_agent",
            "response": response,
            # medical_triage_response is always plain text — safe to pass directly to TTS
            "tts_response": state.medical_triage_response or state.gemma_response or "",
            "structured_data": {
                "severity": state.medical_severity,
                "tags": state.medical_tags,
                "triage_detected": state.medical_triage_detected,
                **medical_output
            },
            "success": True
        }


class WeatherAgentAdapter(AgentAdapter):
    """Adapter for Weather Agent"""
    
    def _extract_result(self, state: ConversationState, original_input: Dict[str, Any]) -> Dict[str, Any]:
        """Extract weather-specific result"""
        weather_output = state.agent_outputs.get("weather_agent", {})

        response = state.final_response or state.gemma_response or "Weather information retrieved"

        return {
            "agent_name": "weather_agent",
            "response": response,
            # Let the orchestrator use the LLM-synthesized conversational response for TTS
            "tts_response": "",
            "structured_data": {
                "weather_data": weather_output.get("weather_data", {}),
                "location": weather_output.get("location", {}),
                **weather_output
            },
            "success": True
        }


class TransportAgentAdapter(AgentAdapter):
    """Adapter for Transport Agent"""
    
    def _extract_result(self, state: ConversationState, original_input: Dict[str, Any]) -> Dict[str, Any]:
        """Extract transport-specific result"""
        transport_output = state.agent_outputs.get("transport_agent", {})

        response = state.gemma_response or state.final_response or "Transport booking information provided"

        return {
            "agent_name": "transport_agent",
            "response": response,
            # Preserve the agent's own clean TTS text (no HTML, no links) so
            # the orchestrator can use it directly instead of stripping HTML.
            "tts_response": state.tts_response or "",
            "structured_data": {
                "transport_booked": transport_output.get("transport_booked", False),
                "destination": transport_output.get("destination", ""),
                "services_available": transport_output.get("services_available", []),
                **transport_output
            },
            "success": True
        }


class GeneralAgentAdapter(AgentAdapter):
    """Adapter for General Agent (handles media/YouTube)"""
    
    def _extract_result(self, state: ConversationState, original_input: Dict[str, Any]) -> Dict[str, Any]:
        """Extract general agent result"""
        general_output = state.agent_outputs.get("general_agent", {})

        response = state.gemma_response or state.final_response or "Information retrieved"

        return {
            "agent_name": "general_agent",
            "response": response,
            # Preserve the agent's own clean TTS text so YouTube results
            # say "Here are some videos I found. Please check your screen."
            # instead of reading out every title.
            "tts_response": state.tts_response or "",
            "structured_data": {
                "media_results": general_output.get("media_results", []),
                "query_type": general_output.get("query_type", "general"),
                **general_output
            },
            "success": True
        }


class EmergencyHandlerAdapter(AgentAdapter):
    """Adapter for Emergency Handler"""
    
    def _extract_result(self, state: ConversationState, original_input: Dict[str, Any]) -> Dict[str, Any]:
        """Extract emergency handler result"""
        response = state.medical_triage_response or state.gemma_response or "Emergency assessment complete"
        
        return {
            "agent_name": "emergency_handler",
            "response": response,
            "structured_data": {
                "severity": state.medical_severity,
                "emergency_detected": state.medical_severity == "emergency",
                "tags": state.medical_tags
            },
            "success": True
        }



class LocationAgentAdapter(AgentAdapter):
    """Adapter for Location Agent"""

    def _extract_result(self, state: ConversationState, original_input: Dict[str, Any]) -> Dict[str, Any]:
        """Extract location-specific result"""
        location_output = state.agent_outputs.get("location_agent", {})

        response = state.gemma_response or state.final_response or "Location information retrieved"

        return {
            "agent_name": "location_agent",
            "response": response,
            # tts_response is plain text built by LocationAgent (no HTML/links)
            "tts_response": state.tts_response or "",
            "structured_data": {
                "results": location_output.get("results", []),
                **location_output,
            },
            "success": True,
        }


def create_adapted_agents(
    medical_agent,
    weather_agent,
    transport_agent,
    general_agent,
    emergency_handler,
    location_agent=None,
) -> Dict[str, AgentAdapter]:
    """
    Create adapted versions of all agents

    Args:
        medical_agent:     Medical agent instance
        weather_agent:     Weather agent instance
        transport_agent:   Transport agent instance
        general_agent:     General agent instance
        emergency_handler: Emergency handler instance
        location_agent:    Location agent instance (optional)

    Returns:
        Dict of adapted agents
    """
    adapters: Dict[str, AgentAdapter] = {
        "medical": MedicalAgentAdapter(medical_agent),
        "weather": WeatherAgentAdapter(weather_agent),
        "transport": TransportAgentAdapter(transport_agent),
        "general": GeneralAgentAdapter(general_agent),
        "emergency": EmergencyHandlerAdapter(emergency_handler),
    }
    if location_agent is not None:
        adapters["location"] = LocationAgentAdapter(location_agent)
    return adapters

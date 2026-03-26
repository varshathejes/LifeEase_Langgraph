"""
Base agent class for all health companion agents
"""
from abc import ABC, abstractmethod
from typing import Dict, Any
import logging
from graph.state import ConversationState, AgentResult


class BaseAgent(ABC):
    """Base class for all agents in the health companion workflow"""
    
    def __init__(self, name: str):
        self.name = name
        self.logger = logging.getLogger(f"agent.{name}")
    
    @abstractmethod
    def process(self, state: ConversationState) -> ConversationState:
        """
        Process the current state and return updated state
        
        Args:
            state: Current conversation state
            
        Returns:
            Updated conversation state
        """
        pass
    
    def log_info(self, message: str):
        """Log info message with agent name"""
        self.logger.info(f"[{self.name}] {message}")
    
    def log_error(self, message: str, error: Exception = None):
        """Log error message with agent name"""
        if error:
            self.logger.error(f"[{self.name}] {message}: {str(error)}")
        else:
            self.logger.error(f"[{self.name}] {message}")
    
    def create_result(self, success: bool, data: Dict[str, Any] = None, 
                     error: str = None, next_step: str = None) -> AgentResult:
        """Create standardized agent result"""
        return AgentResult(
            success=success,
            data=data or {},
            error=error,
            next_step=next_step
        )
    
    def update_state(self, state: ConversationState, updates: Dict[str, Any]) -> ConversationState:
        """Helper to update state with new values"""
        for key, value in updates.items():
            if hasattr(state, key):
                setattr(state, key, value)
        
        # Update processing step
        state.processing_step = self.name
        
        return state
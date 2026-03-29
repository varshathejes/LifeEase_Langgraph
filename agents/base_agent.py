"""
BaseAgent — template skeleton for all stateful agents.

Subclasses implement:
    run(state: ConversationState) -> ConversationState

Optional overrides:
    should_run(state) -> bool   (skip without side effects)
    on_error(state, error)      (custom failure handling)
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import logging
from agents.state import ConversationState


class BaseAgent(ABC):
    def __init__(self, name: str):
        self.name = name
        self.logger = logging.getLogger(f"agent.{name}")

    def process(self, state: ConversationState) -> ConversationState:
        """Public entry — orchestrators and adapters call this."""
        if not self.should_run(state):
            return state
        try:
            return self.run(state)
        except Exception as e:
            return self.on_error(state, e)

    def should_run(self, state: ConversationState) -> bool:
        """Override to skip execution (e.g. another agent already answered)."""
        return True

    @abstractmethod
    def run(self, state: ConversationState) -> ConversationState:
        """Core agent logic; raise to trigger on_error."""
        pass

    def on_error(self, state: ConversationState, error: Exception) -> ConversationState:
        """Default failure path — override for agent-specific fallbacks."""
        self.log_error("run failed", error)
        return self.update_state(state, {
            "error_info": {"step": self.name, "message": str(error)},
        })

    def log_info(self, message: str):
        self.logger.info(f"[{self.name}] {message}")

    def log_error(self, message: str, error: Optional[Exception] = None):
        if error:
            self.logger.error(f"[{self.name}] {message}: {error}")
        else:
            self.logger.error(f"[{self.name}] {message}")

    def update_state(self, state: ConversationState, updates: Dict[str, Any]) -> ConversationState:
        """Apply a dict of field updates to state."""
        for key, value in updates.items():
            if hasattr(state, key):
                setattr(state, key, value)
        state.processing_step = self.name
        return state

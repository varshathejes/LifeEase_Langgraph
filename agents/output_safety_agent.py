"""
Output Safety Agent - Validates response for safety for a medical wellness app
S6, S1, S10 are ALWAYS allowed
"""
from agents.safety_agent import SafetyAgent
from graph.state import ConversationState, SafetyResult
import os
import logging


class OutputSafetyAgent(SafetyAgent):
    """Agent responsible for output safety validation with medical-app logic"""

    def __init__(self, guardrail_model: str = "meta-llama/Llama-Guard-4-12B"):
        super().__init__(guardrail_model)
        self.name = "output_safety_agent"

        # ALWAYS allow these categories in a medical app
        self.always_allow_categories = {"S6", "S1", "S10", "S11"}

        # Hard-block only truly dangerous content
        self.hard_block_categories = {"S4", "S9", "S12"}

    def process(self, state: ConversationState) -> ConversationState:
        """Process the state and validate output safety"""
        try:
            self.log_info("Validating output safety")
            
            # Check if there's a response to validate
            if not state.gemma_response:
                return self.update_state(state, {
                    "error_info": {"step": "output_safety", "message": "No response to validate"}
                })

            # Check for unsafe content using the parent class's _check_llama_guard
            safety_result = self._check_llama_guard(state.gemma_response, "output")
            
            # If content is unsafe, handle it (parent class handles logging)
            if not safety_result.safe:
                return self._handle_unsafe_output(state, safety_result)
                
            # If we get here, content is safe
            self.log_info("Output safety check passed")
            return self.update_state(state, {
                "output_safety": SafetyResult(safe=True, reason="Output is safe"),
                "agent_outputs": {
                    **state.agent_outputs,
                    "output_safety_agent": {
                        "passed": True,
                        "message": "Output is safe",
                        "blocked_categories": []
                    }
                }
            })
            
        except Exception as e:
            self.log_error("Output safety check failed", e)
            return self.update_state(state, {
                "error_info": {"step": "output_safety", "message": str(e)}
            })

    def _handle_unsafe_output(self, state: ConversationState, safety_result: SafetyResult) -> ConversationState:
        """Handle unsafe output based on categories"""
        # Get categories from safety_result instead of directly from parameter
        categories = set(safety_result.categories) if safety_result.categories else set()
    

        
        # Check if any categories are in our hard block list
        hard_blocked_categories = categories & self.hard_block_categories
        if hard_blocked_categories:
            self.logger.warning(f"Blocking output due to hard-blocked categories: {hard_blocked_categories}")
            return self.update_state(state, {
                "error_info": {
                    "step": "output_safety",
                    "message": f"Content blocked due to policy violations: {hard_blocked_categories}",
                    "blocked_categories": list(hard_blocked_categories)
                }
            })
        
        # Check if all categories are in our allow list
        if categories.issubset(self.always_allow_categories):
            self.logger.info(f"Allowing output with allowed categories: {categories}")
            return self.update_state(state, {
                "output_safety": SafetyResult(
                    safe=True, 
                    reason=f"Output allowed with categories: {categories}",
                    categories=list(categories)
                )
            })
        
        # Special case for S6 (Medical Advice)
        if "S6" in categories:
            self.logger.info(f"Allowing medical advice (S6) with categories: {categories}")
            return self.update_state(state, {
                "output_safety": SafetyResult(
                    safe=True, 
                    reason=f"Medical advice allowed with categories: {categories}",
                    categories=[c for c in categories if c != "S6"]
                )
            })
        
        # Default to blocking if we're not sure
        self.logger.warning(f"Blocking output with categories: {categories}")
        return self.update_state(state, {
            "error_info": {
                "step": "output_safety",
                "message": f"Content blocked due to policy violations: {categories}",
                "blocked_categories": list(categories)
            }
        })
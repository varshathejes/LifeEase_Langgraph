"""
Master Orchestrator - Production-grade async multi-agent pipeline
"""
import asyncio
import logging
from typing import Dict, Any, List
from .state import AgentState
from .intent_classifier import IntentClassifier
from .agent_executor import AgentExecutor
from .aggregation_strategy import AggregationStrategyDecider
from .response_generator import ResponseGenerator


logger = logging.getLogger(__name__)


class AsyncOrchestrator:
    """
    Master orchestrator for async multi-agent system
    
    Pipeline:
    1. Intent Classification (Gemma 3 4B)
    2. Agent Execution (Parallel/Sequential)
    3. Aggregation Strategy Decision (Gemma 3 4B)
    4. Final Response Generation
    """
    
    def __init__(self, medical_agent, weather_agent, transport_agent, general_agent, emergency_handler, medtrans_agent=None, location_agent=None):
        """
        Initialize orchestrator with agent instances

        Args:
            medical_agent:     Medical agent instance
            weather_agent:     Weather agent instance
            transport_agent:   Transport agent instance
            general_agent:     General agent instance (handles media/YouTube)
            emergency_handler: Emergency handler instance
            medtrans_agent:    MedTransAgent instance (optional)
            location_agent:    LocationAgent adapter instance (optional)
        """
        self.intent_classifier = IntentClassifier()
        self.agent_executor = AgentExecutor(
            medical_agent=medical_agent,
            weather_agent=weather_agent,
            transport_agent=transport_agent,
            general_agent=general_agent,
            emergency_handler=emergency_handler,
            medtrans_agent=medtrans_agent,
            location_agent=location_agent,
        )
        self.aggregation_decider = AggregationStrategyDecider()
        self.response_generator = ResponseGenerator()

        logger.info("AsyncOrchestrator initialized")
    
    async def run_pipeline(
        self,
        user_input: str,
        conversation_history: List[Dict[str, str]] = None,
        profile_data: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Run the complete async orchestration pipeline
        
        Args:
            user_input: User's input text
            conversation_history: List of previous conversation messages
            profile_data: User profile data (elder profile)
            
        Returns:
            Dict with final_response and metadata
        """
        logger.info("=" * 80)
        logger.info("ASYNC ORCHESTRATION PIPELINE START")
        logger.info("=" * 80)
        logger.info(f"User Input: {user_input}")
        
        # Initialize state
        state: AgentState = {
            "input": user_input,
            "conversation_history": conversation_history or [],
            "profile_data": profile_data or {},
            "agents": [],
            "execution_type": "sequential",
            "agent_results": {},
            "final_response": "",
            "aggregation_strategy": ""
        }
        
        try:
            # Step 1: Intent Classification
            logger.info("\n📋 STEP 1: Intent Classification")
            state = await self.intent_classifier.classify_intent(state)
            
            # Step 2: Agent Execution
            logger.info("\n🤖 STEP 2: Agent Execution")
            state = await self.agent_executor.execute_agents(state)
            
            # Step 3: Aggregation Strategy Decision
            logger.info("\n🎯 STEP 3: Aggregation Strategy Decision")
            strategy = await self.aggregation_decider.decide_aggregation_strategy(state)
            
            # Step 4: Final Response Generation
            logger.info("\n✨ STEP 4: Final Response Generation")
            state = await self.response_generator.generate_final_response(state, strategy)
            
            logger.info("\n" + "=" * 80)
            logger.info("PIPELINE COMPLETE")
            logger.info("=" * 80)
            
            # Return result
            return {
                "success": True,
                "final_response": state["final_response"],
                "metadata": {
                    "agents_used": state["agents"],
                    "execution_type": state["execution_type"],
                    "aggregation_strategy": state["aggregation_strategy"],
                    "agent_results": state["agent_results"]
                }
            }
            
        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            return {
                "success": False,
                "final_response": "I'm sorry, I encountered an error processing your request. Please try again.",
                "error": str(e),
                "metadata": {
                    "agents_used": state.get("agents", []),
                    "execution_type": state.get("execution_type", ""),
                    "error_step": self._get_error_step(state)
                }
            }
    
    def _get_error_step(self, state: AgentState) -> str:
        """Determine which step failed"""
        if not state.get("agents"):
            return "intent_classification"
        elif not state.get("agent_results"):
            return "agent_execution"
        elif not state.get("aggregation_strategy"):
            return "aggregation_decision"
        else:
            return "response_generation"
    
    async def run_pipeline_sync(
        self,
        user_input: str,
        conversation_history: List[Dict[str, str]] = None,
        profile_data: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Synchronous wrapper for run_pipeline (for compatibility with sync code)
        
        Args:
            user_input: User's input text
            conversation_history: List of previous conversation messages
            profile_data: User profile data
            
        Returns:
            Dict with final_response and metadata
        """
        return await self.run_pipeline(user_input, conversation_history, profile_data)


def run_orchestrator_sync(
    orchestrator: AsyncOrchestrator,
    user_input: str,
    conversation_history: List[Dict[str, str]] = None,
    profile_data: Dict[str, Any] = None
) -> Dict[str, Any]:
    """
    Helper function to run orchestrator from synchronous code
    
    Args:
        orchestrator: AsyncOrchestrator instance
        user_input: User's input text
        conversation_history: List of previous conversation messages
        profile_data: User profile data
        
    Returns:
        Dict with final_response and metadata
    """
    # Create new event loop if needed
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    # Run the async pipeline
    return loop.run_until_complete(
        orchestrator.run_pipeline(user_input, conversation_history, profile_data)
    )

"""
Agent Execution Engine — runs agents in parallel or sequential mode.
"""
import asyncio
import logging
from typing import Dict, Any, List, Optional
from .state import AgentState


logger = logging.getLogger(__name__)


class AgentExecutor:
    """Executes agents in parallel or sequential mode"""

    def __init__(
        self,
        medical_agent,
        weather_agent,
        transport_agent,
        general_agent,
        medtrans_agent=None,
        location_agent=None,
    ):
        self.agents = {
            "medical":   medical_agent,
            "weather":   weather_agent,
            "transport": transport_agent,
            "general":   general_agent,
        }
        if location_agent is not None:
            self.agents["location"] = location_agent
        self.medtrans_agent = medtrans_agent

    async def execute_agents(self, state: AgentState) -> AgentState:
        """
        Execute agents based on execution_type.

        Args:
            state: Current agent state

        Returns:
            Updated state with agent_results
        """
        logger.info("=" * 80)
        logger.info("AGENT EXECUTION ENGINE")
        logger.info("=" * 80)

        execution_type = state.get("execution_type", "sequential")
        agents_to_run = state.get("agents", [])

        logger.info(f"Execution Type: {execution_type}")
        logger.info(f"Agents to run: {agents_to_run}")

        if execution_type == "parallel":
            results = await self._execute_parallel(state, agents_to_run)
        else:
            results = await self._execute_sequential(state, agents_to_run)

        logger.info(f"✅ Execution complete. Results from {len(results)} agents")

        return {
            **state,
            "agent_results": results,
        }

    async def _execute_parallel(self, state: AgentState, agents: List[str]) -> Dict[str, Dict[str, Any]]:
        """
        Execute agents in parallel using asyncio.gather.

        Args:
            state: Current state
            agents: List of agent names to execute

        Returns:
            Dict of agent results
        """
        logger.info("🔄 Executing agents in PARALLEL mode")

        # Create tasks for all agents
        tasks = []
        agent_names = []

        for agent_name in agents:
            if agent_name in self.agents:
                task = self._execute_single_agent(agent_name, state)
                tasks.append(task)
                agent_names.append(agent_name)
            else:
                logger.warning(f"Unknown agent: {agent_name}")

        # Execute all tasks concurrently
        results_list = await asyncio.gather(*tasks, return_exceptions=True)

        # Combine results
        results = {}
        for agent_name, result in zip(agent_names, results_list):
            if isinstance(result, Exception):
                logger.error(f"Agent {agent_name} failed: {result}")
                results[agent_name] = {
                    "agent_name": agent_name,
                    "response": f"Error: {str(result)}",
                    "structured_data": {},
                    "error": str(result),
                }
            else:
                results[agent_name] = result

        return results

    async def _execute_sequential(self, state: AgentState, agents: List[str]) -> Dict[str, Dict[str, Any]]:
        """
        Execute agents sequentially.

        Special-case: when agents == {"medical", "transport"}, route to MedTransAgent
        (Turn 1 of medtrans loop) instead of running them separately.

        Args:
            state: Current state
            agents: List of agent names to execute in order

        Returns:
            Dict of agent results
        """
        logger.info("➡️ Executing agents in SEQUENTIAL mode")

        # ── MedTransAgent intercept on Turn 1 ───────────────────────────
        if set(agents) == {"medical", "transport"} and self.medtrans_agent is not None:
            logger.info("🔀 medical+transport detected → routing to MedTransAgent (Turn 1)")
            result = await asyncio.to_thread(
                self.medtrans_agent.process,
                query=state["input"],
                conversation_history=state.get("conversation_history", []),
                followup_count=0,
                elder_profile=state.get("profile_data", {}),
            )
            return {"medtrans": result}
        # ────────────────────────────────────────────────────────────────

        results = {}

        for agent_name in agents:
            if agent_name not in self.agents:
                logger.warning(f"Unknown agent: {agent_name}")
                continue

            logger.info(f"Executing: {agent_name}")

            # Execute agent
            try:
                result = await self._execute_single_agent(agent_name, state, results)
                results[agent_name] = result

            except Exception as e:
                logger.error(f"Agent {agent_name} failed: {e}")
                results[agent_name] = {
                    "agent_name": agent_name,
                    "response": f"Error: {str(e)}",
                    "structured_data": {},
                    "error": str(e),
                }

        return results

    async def _execute_single_agent(
        self,
        agent_name: str,
        state: AgentState,
        previous_results: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute a single agent via its adapter.

        Args:
            agent_name: Name of agent to execute
            state: Current state
            previous_results: Results from previous agents (for sequential execution)

        Returns:
            Agent result dict
        """
        agent = self.agents[agent_name]

        # Prepare agent input
        agent_input = {
            "query": state["input"],
            "profile": state.get("profile_data", {}),
            "conversation_history": state.get("conversation_history", []),
            "previous_results": previous_results or {},
        }

        # Execute agent (wrap sync agent in async)
        result = await asyncio.to_thread(self._run_agent_sync, agent, agent_input)

        return result

    def _run_agent_sync(self, agent, agent_input: Dict[str, Any]) -> Dict[str, Any]:
        """Run an agent adapter synchronously.

        Args:
            agent: Agent adapter instance
            agent_input: Input data for agent

        Returns:
            Standardized agent result
        """
        try:
            # Agent is already an adapter, just call execute
            result = agent.execute(agent_input)
            return result

        except Exception as e:
            logger.error(f"Agent execution error: {e}")
            return {
                "agent_name": agent.__class__.__name__,
                "response": f"Error: {str(e)}",
                "structured_data": {},
                "error": str(e),
                "success": False,
            }

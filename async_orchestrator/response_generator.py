"""
Final Response Generation with multiple aggregation strategies
"""
import os
import logging
import requests
from typing import Dict, Any
from .state import AgentState


logger = logging.getLogger(__name__)


class ResponseGenerator:
    """Generates final response based on aggregation strategy"""
    
    def __init__(self):
        self.deepinfra_api_key = os.getenv("DEEPINFRA_API_KEY")
        if not self.deepinfra_api_key:
            raise ValueError("DEEPINFRA_API_KEY not found in environment")
        
        self.api_url = "https://api.deepinfra.com/v1/openai/chat/completions"
        self.model = "google/gemma-3-4b-it"
        self.headers = {
            "Authorization": f"Bearer {self.deepinfra_api_key}",
            "Content-Type": "application/json"
        }
    
    async def generate_final_response(self, state: AgentState, strategy: str) -> AgentState:
        """
        Generate final response based on aggregation strategy
        
        Args:
            state: Current agent state
            strategy: Aggregation strategy ("join" | "synthesize" | "prioritized_synthesis")
            
        Returns:
            Updated state with final_response
        """
        logger.info("=" * 80)
        logger.info(f"FINAL RESPONSE GENERATION - Strategy: {strategy}")
        logger.info("=" * 80)
        
        agent_results = state.get("agent_results", {})
        
        if strategy == "join":
            final_response = self._join_responses(agent_results)
        elif strategy == "synthesize":
            final_response = await self._synthesize_responses(state, agent_results)
        elif strategy == "prioritized_synthesis":
            final_response = await self._prioritized_synthesis(state, agent_results)
        else:
            # Fallback
            final_response = self._join_responses(agent_results)
        
        logger.info(f"✅ Final response generated ({len(final_response)} chars)")
        
        return {
            **state,
            "final_response": final_response,
            "aggregation_strategy": strategy
        }
    
    def _join_responses(self, agent_results: Dict[str, Any]) -> str:
        """
        Simple concatenation of responses in logical order
        
        Args:
            agent_results: Dict of agent results
            
        Returns:
            Joined response string
        """
        logger.info("Using JOIN strategy - concatenating responses")
        
        # Define logical order
        agent_order = ["medical", "weather", "transport", "general", "emergency"]
        
        responses = []
        for agent_name in agent_order:
            if agent_name in agent_results:
                result = agent_results[agent_name]
                response = result.get("response", "")
                if response:
                    responses.append(response)
        
        # Add any remaining agents not in order
        for agent_name, result in agent_results.items():
            if agent_name not in agent_order:
                response = result.get("response", "")
                if response:
                    responses.append(response)
        
        return "\n\n".join(responses)
    
    async def _synthesize_responses(self, state: AgentState, agent_results: Dict[str, Any]) -> str:
        """
        Synthesize responses using LLM reasoning
        
        Args:
            state: Current state
            agent_results: Dict of agent results
            
        Returns:
            Synthesized response
        """
        logger.info("Using SYNTHESIZE strategy - LLM reasoning")
        
        user_input = state["input"]
        
        # Format agent outputs
        outputs_text = []
        for agent_name, result in agent_results.items():
            response = result.get("response", "")
            outputs_text.append(response)
        
        outputs_str = "\n".join(outputs_text)
        
        prompt = f"""You are an elderly assistant. Combine these agent outputs into ONE coherent, elderly-friendly response.

Original Query: "{user_input}"

Agent Outputs:
{outputs_str}

REQUIREMENTS:
1. Write a short, natural response.
2. Do NOT mention agents.
3. Merge information logically.
4. If medical advice exists, present it first.
5. Weather or other info should support the advice.
6. Avoid repeating structured data.
7. Keep the answer concise and friendly.

Generate the final response:"""
        
        try:
            response = await self._call_llm(prompt, max_tokens=500)
            return response
        except Exception as e:
            logger.error(f"Synthesis failed: {e}")
            # Fallback to join
            return self._join_responses(agent_results)
    
    async def _prioritized_synthesis(self, state: AgentState, agent_results: Dict[str, Any]) -> str:
        """
        Prioritized synthesis with medical advice first
        
        Args:
            state: Current state
            agent_results: Dict of agent results
            
        Returns:
            Prioritized synthesized response
        """
        logger.info("Using PRIORITIZED_SYNTHESIS strategy - medical first")
        
        user_input = state["input"]
        
        # Separate medical from other outputs
        medical_output = ""
        other_outputs = []
        
        for agent_name, result in agent_results.items():
            response = result.get("response", "")
            if "medical" in agent_name.lower() or "emergency" in agent_name.lower():
                medical_output = response
            else:
                other_outputs.append(response)
        
        other_str = "\n".join(other_outputs) if other_outputs else "None"
        
        prompt = f"""You are an elderly assistant. Combine these outputs with MEDICAL ADVICE as the priority.

Original Query: "{user_input}"

MEDICAL/EMERGENCY OUTPUT (PRIORITY):
{medical_output}

OTHER OUTPUTS:
{other_str}

REQUIREMENTS:
- Medical/safety advice MUST appear first and be emphasized
- Use serious, caring tone for medical content
- Add other information only if relevant and non-conflicting
- Do NOT mention "agents" or technical terms
- Use simple language for elderly users
- Keep response clear and actionable

Generate the final response:"""
        
        try:
            response = await self._call_llm(prompt, max_tokens=500)
            return response
        except Exception as e:
            logger.error(f"Prioritized synthesis failed: {e}")
            # Fallback: medical first, then others
            if medical_output:
                if other_outputs:
                    return f"{medical_output}\n\n{self._join_responses({k: v for k, v in agent_results.items() if 'medical' not in k.lower()})}"
                return medical_output
            return self._join_responses(agent_results)
    
    async def _call_llm(self, prompt: str, max_tokens: int = 500) -> str:
        """Call Gemma 3 4B via DeepInfra API"""
        messages = [
            {
                "role": "system",
                "content": "You are a helpful elderly assistant. Provide clear, warm, and supportive responses."
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": max_tokens
        }
        
        response = requests.post(
            self.api_url,
            headers=self.headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code != 200:
            raise Exception(f"API error: {response.text}")
        
        return response.json()["choices"][0]["message"]["content"].strip()

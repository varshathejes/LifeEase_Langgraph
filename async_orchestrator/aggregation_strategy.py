"""
Aggregation Strategy Decision using Gemma 3 4B
"""
import os
import json
import logging
import requests
from typing import Dict, Any
from .state import AgentState


logger = logging.getLogger(__name__)


class AggregationStrategyDecider:
    """Decides how to aggregate agent outputs using LLM"""
    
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
    
    async def decide_aggregation_strategy(self, state: AgentState) -> str:
        """
        Decide aggregation strategy based on agent outputs
        
        Args:
            state: Current agent state with agent_results
            
        Returns:
            Strategy string: "join" | "synthesize" | "prioritized_synthesis"
        """
        logger.info("=" * 80)
        logger.info("AGGREGATION STRATEGY DECISION - Gemma 3 4B")
        logger.info("=" * 80)
        
        user_input = state["input"]
        agent_results = state.get("agent_results", {})

        # Short-circuit: Single agent result — no aggregation needed
        if len(agent_results) == 1:
            agent_name = list(agent_results.keys())[0]
            logger.info(f"⚡ Single agent result ({agent_name}) — skipping LLM, using 'join' strategy")
            return "join"

        # Short-circuit: MedTransAgent already produced a complete response —
        # no LLM aggregation needed, just use the "join" passthrough.
        if set(agent_results.keys()) == {"medtrans"}:
            logger.info("⚡ medtrans-only result — skipping LLM, using 'join' strategy")
            return "join"

        # Short-circuit: Transport-only result — skip LLM synthesis so that
        # the HTML anchor links (Uber, Ola, Rapido, Namma Yatri) are preserved
        # exactly as the TransportAgent generated them. Synthesizing via LLM
        # rewrites them into plain prose and loses the clickable links.
        if set(agent_results.keys()) == {"transport"}:
            logger.info("⚡ transport-only result — skipping LLM, using 'join' strategy")
            return "join"

        # Create decision prompt
        prompt = self._create_decision_prompt(user_input, agent_results)
        
        try:
            # Call Gemma 3 4B
            response = await self._call_llm(prompt)
            
            # Parse strategy
            strategy = self._parse_strategy(response)
            
            logger.info(f"✅ Aggregation Strategy: {strategy}")
            
            return strategy
            
        except Exception as e:
            logger.error(f"Strategy decision failed: {e}")
            # Default to synthesize for safety
            return "synthesize"
    
    def _create_decision_prompt(self, user_input: str, agent_results: Dict[str, Any]) -> str:
        """Create prompt for aggregation strategy decision"""
        
        # Format agent outputs
        outputs_text = []
        for agent_name, result in agent_results.items():
            response = result.get("response", "")
            outputs_text.append(f"{agent_name}: {response}")
        
        outputs_str = "\n".join(outputs_text)
        
        return f"""You are an aggregation strategy controller for a multi-agent system.

Original Query: "{user_input}"

Agent Outputs:
{outputs_str}

Decide how to combine these outputs into a final response.

STRATEGY OPTIONS:
1. "join" - Simply concatenate outputs in logical order (use when outputs are independent)
2. "synthesize" - Combine outputs with reasoning into ONE coherent response (use when outputs need integration)
3. "prioritized_synthesis" - Medical/safety advice must dominate, then add other info (use when medical agent is involved)

RULES:
- If outputs are independent (weather + music) → "join"
- If outputs require reasoning (medical + transport) → "synthesize"
- If medical advice is present → "prioritized_synthesis"
- If emergency detected → "prioritized_synthesis"

Return ONLY a valid JSON object:
{{
  "strategy": "join or synthesize or prioritized_synthesis"
}}

Return ONLY the JSON, no other text."""
    
    async def _call_llm(self, prompt: str) -> str:
        """Call Gemma 3 4B via DeepInfra API"""
        messages = [
            {
                "role": "system",
                "content": "You are an aggregation strategy decider. Return only valid JSON."
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.0,
            "max_tokens": 50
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
    
    def _parse_strategy(self, response: str) -> str:
        """Parse and validate strategy response"""
        try:
            # Extract JSON from response
            response = response.strip()
            
            # Handle markdown code blocks
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0].strip()
            elif "```" in response:
                response = response.split("```")[1].split("```")[0].strip()
            
            # Parse JSON
            strategy_obj = json.loads(response)
            strategy = strategy_obj.get("strategy", "synthesize")
            
            # Validate strategy
            valid_strategies = ["join", "synthesize", "prioritized_synthesis"]
            if strategy not in valid_strategies:
                logger.warning(f"Invalid strategy '{strategy}', defaulting to 'synthesize'")
                return "synthesize"
            
            return strategy
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {e}")
            logger.error(f"Response was: {response}")
            return "synthesize"
        except Exception as e:
            logger.error(f"Strategy parse error: {e}")
            return "synthesize"

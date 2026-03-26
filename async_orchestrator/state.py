"""
State structure for async multi-agent orchestration
"""
from typing import TypedDict, List, Dict, Any


class AgentState(TypedDict):
    """Typed state for async agent orchestration"""
    
    # Input
    input: str
    conversation_history: List[Dict[str, str]]
    profile_data: Dict[str, Any]
    
    # Routing
    agents: List[str]
    execution_type: str  # "parallel" | "sequential"
    
    # Results
    agent_results: Dict[str, Dict[str, Any]]
    
    # Output
    final_response: str
    aggregation_strategy: str  # "join" | "synthesize" | "prioritized_synthesis"

"""
Example usage of the async orchestrator system
"""
import asyncio
import logging
from orchestrator import AsyncOrchestrator, run_orchestrator_sync


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)


# Mock agent classes for demonstration
class MockMedicalAgent:
    """Mock medical agent"""
    pass


class MockWeatherAgent:
    """Mock weather agent"""
    pass


class MockTransportAgent:
    """Mock transport agent"""
    pass


class MockGeneralAgent:
    """Mock general agent (handles media/YouTube)"""
    pass


class MockEmergencyHandler:
    """Mock emergency handler"""
    pass


async def example_parallel_execution():
    """Example: Parallel execution of independent agents"""
    print("\n" + "=" * 80)
    print("EXAMPLE 1: Parallel Execution (Weather + Music)")
    print("=" * 80)
    
    # Initialize orchestrator
    orchestrator = AsyncOrchestrator(
        medical_agent=MockMedicalAgent(),
        weather_agent=MockWeatherAgent(),
        transport_agent=MockTransportAgent(),
        general_agent=MockGeneralAgent(),
        emergency_handler=MockEmergencyHandler()
    )
    
    # Run pipeline
    result = await orchestrator.run_pipeline(
        user_input="What's the weather and play some music",
        conversation_history=[],
        profile_data={"name": "Ramesh", "age": 75, "address_area": "Chennai"}
    )
    
    print("\n📊 RESULT:")
    print(f"Success: {result['success']}")
    print(f"Final Response: {result['final_response']}")
    print(f"Agents Used: {result['metadata']['agents_used']}")
    print(f"Execution Type: {result['metadata']['execution_type']}")
    print(f"Aggregation Strategy: {result['metadata']['aggregation_strategy']}")


async def example_sequential_execution():
    """Example: Sequential execution with conditional logic"""
    print("\n" + "=" * 80)
    print("EXAMPLE 2: Sequential Execution (Medical → Transport)")
    print("=" * 80)
    
    orchestrator = AsyncOrchestrator(
        medical_agent=MockMedicalAgent(),
        weather_agent=MockWeatherAgent(),
        transport_agent=MockTransportAgent(),
        general_agent=MockGeneralAgent(),
        emergency_handler=MockEmergencyHandler()
    )
    
    result = await orchestrator.run_pipeline(
        user_input="I have chest pain, should I go to hospital?",
        conversation_history=[],
        profile_data={"name": "Lakshmi", "age": 68, "address_area": "Bangalore"}
    )
    
    print("\n📊 RESULT:")
    print(f"Success: {result['success']}")
    print(f"Final Response: {result['final_response']}")
    print(f"Agents Used: {result['metadata']['agents_used']}")
    print(f"Execution Type: {result['metadata']['execution_type']}")
    print(f"Dependency Type: {result['metadata']['dependency_type']}")
    print(f"Aggregation Strategy: {result['metadata']['aggregation_strategy']}")


async def example_prioritized_synthesis():
    """Example: Prioritized synthesis with medical priority"""
    print("\n" + "=" * 80)
    print("EXAMPLE 3: Prioritized Synthesis (Medical Priority)")
    print("=" * 80)
    
    orchestrator = AsyncOrchestrator(
        medical_agent=MockMedicalAgent(),
        weather_agent=MockWeatherAgent(),
        transport_agent=MockTransportAgent(),
        general_agent=MockGeneralAgent(),
        emergency_handler=MockEmergencyHandler()
    )
    
    result = await orchestrator.run_pipeline(
        user_input="I have fever and need to go to doctor",
        conversation_history=[
            {"role": "user", "content": "I'm not feeling well"},
            {"role": "assistant", "content": "I'm sorry to hear that. What symptoms are you experiencing?"}
        ],
        profile_data={"name": "Suresh", "age": 72, "address_area": "Mumbai"}
    )
    
    print("\n📊 RESULT:")
    print(f"Success: {result['success']}")
    print(f"Final Response: {result['final_response']}")
    print(f"Agents Used: {result['metadata']['agents_used']}")
    print(f"Aggregation Strategy: {result['metadata']['aggregation_strategy']}")


def example_sync_usage():
    """Example: Using orchestrator from synchronous code"""
    print("\n" + "=" * 80)
    print("EXAMPLE 4: Synchronous Usage")
    print("=" * 80)
    
    orchestrator = AsyncOrchestrator(
        medical_agent=MockMedicalAgent(),
        weather_agent=MockWeatherAgent(),
        transport_agent=MockTransportAgent(),
        general_agent=MockGeneralAgent(),
        emergency_handler=MockEmergencyHandler()
    )
    
    # Use sync wrapper
    result = run_orchestrator_sync(
        orchestrator=orchestrator,
        user_input="Book a cab to the hospital",
        conversation_history=[],
        profile_data={"name": "Meera", "age": 70, "address_area": "Delhi"}
    )
    
    print("\n📊 RESULT:")
    print(f"Success: {result['success']}")
    print(f"Final Response: {result['final_response']}")
    print(f"Agents Used: {result['metadata']['agents_used']}")


async def main():
    """Run all examples"""
    print("\n" + "=" * 80)
    print("ASYNC ORCHESTRATOR - EXAMPLE USAGE")
    print("=" * 80)
    
    # Run examples
    await example_parallel_execution()
    await example_sequential_execution()
    await example_prioritized_synthesis()
    example_sync_usage()
    
    print("\n" + "=" * 80)
    print("ALL EXAMPLES COMPLETED")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())

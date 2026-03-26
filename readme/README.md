# Health Companion - LangGraph Agentic Architecture

A multilingual AI health companion built with **LangGraph** for agentic workflow orchestration, featuring multi-layered safety and conversation memory.

## 🏗️ Architecture Overview

### 🤖 Agentic Workflow
```
User Input → Input Agent → Safety Agent → Conversation Agent → Output Safety Agent → Response Agent → Final Output
```

### 🔄 Agent Responsibilities

| Agent | Purpose | Key Features |
|-------|---------|--------------|
| **Input Agent** | STT, language detection, translation to English | Sarvam Saarika, batch API support |
| **Safety Agent** | Input validation with domain + LLM safety | Keyword filtering + Llama Guard 3-1B |
| **Conversation Agent** | Response generation with memory | Gemma 3 4B via Ollama |
| **Output Safety Agent** | Response validation | Llama Guard 3-1B output checking |
| **Response Agent** | Translation back + TTS generation | Sarvam Bulbul TTS |

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Ollama with required models
- Sarvam AI API key

### Installation

1. **Install dependencies:**
```bash
cd langgraph_version
pip install -r requirements.txt
```

2. **Setup Ollama models:**
```bash
ollama pull gemma3:4b
ollama pull llama-guard3:1b
```

3. **Configure environment:**
```bash
# Create .env file
echo "SARVAM_API_KEY=your_api_key_here" > .env
echo "SECRET_KEY=your_secret_key_here" >> .env
```

### Running the Application

```bash
# Start the LangGraph application
python app_langgraph.py
```

Visit: http://localhost:5000

### Testing

```bash
# Run comprehensive test suite
python test_langgraph.py
```

## 🔧 Key Features

### 🛡️ Multi-layered Safety
- **Domain-specific keywords** for wellness context
- **Llama Guard 3-1B** for comprehensive safety checking
- **Input and output validation** at separate stages
- **Graceful fallbacks** if safety checks fail

### 🌍 Multilingual Support
- **13+ Indian languages** supported
- **Automatic language detection** from text/speech
- **Translation pipeline** (User Lang → English → Processing → User Lang)
- **Native TTS** in user's language

### 🧠 Conversation Memory
- **Session-based memory** with automatic cleanup
- **Context-aware responses** using conversation history
- **Topic decay** to prevent memory overflow
- **Per-session workflow isolation**

### 📊 Agent Monitoring
- **Real-time agent status** tracking
- **Processing step visibility** in responses
- **Safety check results** displayed
- **Agent execution flow** logging

## 🔍 API Endpoints

### Core Endpoints
- `POST /process_text` - Process text input through workflow
- `POST /process_audio` - Process audio input through workflow
- `GET /workflow_status` - Get current workflow and agent status
- `POST /clear_session` - Clear current session data
- `GET /health` - Health check with architecture info

### Response Format
```json
{
  "response": "Generated response text",
  "audio": "/static/audio/tts_session_timestamp.wav",
  "language": "hi-IN",
  "processing_info": {
    "agents_used": ["input_agent", "safety_agent", "conversation_agent", "output_safety_agent", "response_agent"],
    "processing_step": "response_agent",
    "safety_checks": {
      "input_safe": true,
      "output_safe": true
    }
  }
}
```

## 🏗️ Architecture Benefits

### vs. Original Monolithic Design

| Aspect | Original | LangGraph Agentic |
|--------|----------|-------------------|
| **Modularity** | Single function chain | Independent agents |
| **Debugging** | Hard to isolate issues | Agent-level visibility |
| **Scalability** | Monolithic scaling | Per-agent scaling |
| **Testing** | End-to-end only | Agent-level unit tests |
| **Monitoring** | Basic logging | Agent execution tracking |
| **Flexibility** | Fixed pipeline | Dynamic routing |

### 🔄 Dynamic Routing
- **Conditional flows** based on safety results
- **Early termination** for unsafe content
- **Parallel processing** where possible
- **Agent-specific error handling**

## 🛠️ Development

### Adding New Agents

1. **Create agent class:**
```python
from agents.base_agent import BaseAgent
from graph.state import ConversationState

class MyAgent(BaseAgent):
    def __init__(self):
        super().__init__("my_agent")
    
    def process(self, state: ConversationState) -> ConversationState:
        # Your processing logic
        return self.update_state(state, updates)
```

2. **Add to workflow:**
```python
# In workflow.py
workflow.add_node("my_agent", self._my_agent_node)
workflow.add_edge("previous_agent", "my_agent")
```

### Agent Communication
- **Shared state** via `ConversationState`
- **Agent outputs** stored in `agent_outputs` dict
- **Error propagation** through `error_info`
- **Processing step tracking** via `processing_step`

## 🔧 Configuration

### Model Configuration
```python
# In app_langgraph.py
OLLAMA_BASE_URL = "http://localhost:11434"
GEMMA_MODEL = "gemma3:4b"
GUARDRAIL_MODEL = "llama-guard3:1b"
```

### Agent Parameters
```python
# Conversation Agent
max_history = 6  # Number of messages to remember
temperature = 0.3  # Response creativity

# Safety Agent
poison_keywords = ["poison", "suicide", "bomb"]  # Domain keywords
safety_timeout = 30  # Llama Guard timeout
```

## 📊 Monitoring & Debugging

### Agent Execution Logs
```
[input_agent] Processing audio input
[safety_agent] Running safety validation
[conversation_agent] Generating response with Gemma 3 4B
[output_safety_agent] Validating output safety
[response_agent] Processing final response
```

### Workflow Status
```bash
curl http://localhost:5000/workflow_status
```

### Processing Info in Responses
Every response includes detailed processing information showing which agents were used and their results.

## 🚀 Production Deployment

### Environment Variables
```bash
SARVAM_API_KEY=your_production_api_key
SECRET_KEY=your_production_secret_key
OLLAMA_BASE_URL=http://your-ollama-server:11434
```

### Scaling Considerations
- **Agent-level scaling** for high-load components
- **Session isolation** for multi-user support
- **Memory management** with automatic cleanup
- **Error resilience** with agent-level fallbacks

## 🤝 Contributing

1. **Agent Development** - Add new processing agents
2. **Safety Improvements** - Enhance safety checking logic
3. **Language Support** - Add new language capabilities
4. **Performance Optimization** - Optimize agent execution
5. **Monitoring** - Add agent performance metrics

## 📚 References

- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)
- [Sarvam AI API](https://docs.sarvam.ai/)
- [Ollama Documentation](https://ollama.com/docs)
- [Llama Guard 3-1B](https://github.com/meta-llama/PurpleLlama)
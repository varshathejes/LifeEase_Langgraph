"""
Flask application using LangGraph agentic architecture
"""
from flask import Flask, request, jsonify, session, render_template
from flask_cors import CORS
import os
import tempfile
import logging
from dotenv import load_dotenv
from sarvamai import SarvamAI
from graph.workflow import HealthCompanionWorkflow

# ---------------------------------------------------
# ENV + CONFIG
# ---------------------------------------------------
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-me")

CORS(
    app,
    supports_credentials=True,
    resources={
        r"/*": {
            "origins": [
                "http://localhost:3000",
                "https://*.vercel.app",
                "https://*.ngrok-free.dev",
                "https://sas-elderly-ui.vercel.app",
            ]
        }
    },
)

# ---------------------------------------------------
# CLIENTS
# ---------------------------------------------------
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

client = SarvamAI(api_subscription_key=SARVAM_API_KEY)

# ---------------------------------------------------
# SESSION STATE WITH PERSISTENT STORAGE
# ---------------------------------------------------
import json
from pathlib import Path

# Session storage file
SESSION_FILE = Path("session_conversations.json")

def load_sessions():
    """Load all sessions from JSON file"""
    if SESSION_FILE.exists():
        try:
            with open(SESSION_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_sessions(sessions):
    """Save all sessions to JSON file"""
    try:
        with open(SESSION_FILE, 'w', encoding='utf-8') as f:
            json.dump(sessions, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving sessions: {e}")

# Load existing sessions on startup
session_conversations = load_sessions()
session_workflows = {}


def get_session_id():
    """Get or create session ID"""
    if "session_id" not in session:
        session["session_id"] = os.urandom(16).hex()
        print(f"\n🆕 NEW SESSION CREATED: {session['session_id']}")
    return session["session_id"]


def get_workflow():
    """Get or create workflow for session"""
    sid = get_session_id()
    if sid not in session_workflows:
        session_workflows[sid] = HealthCompanionWorkflow(
            sarvam_client=client,
            session_id=sid,
            openai_api_key=OPENAI_API_KEY,
        )
    return session_workflows[sid]


def get_conversation_history():
    """Get conversation history for current session from persistent storage"""
    sid = get_session_id()
    if sid not in session_conversations:
        session_conversations[sid] = []
        save_sessions(session_conversations)
    return session_conversations[sid]


def update_conversation_history(history):
    """Update conversation history for current session and save to file"""
    sid = get_session_id()
    session_conversations[sid] = history
    save_sessions(session_conversations)


def clear_session():
    """Clear current session's conversation history"""
    sid = get_session_id()
    if sid in session_conversations:
        session_conversations[sid] = []
        save_sessions(session_conversations)
        print(f"\n🗑️ SESSION CLEARED: {sid}")
    return True


# ---------------------------------------------------
# ROUTES
# ---------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/health")
def health():
    return jsonify({"status": "ok"}), 200


@app.route("/clear_session", methods=["POST"])
def clear_session_endpoint():
    """Clear current session's conversation history"""
    try:
        clear_session()
        return jsonify({"status": "success", "message": "Session cleared"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/session_info", methods=["GET"])
def session_info():
    """Get current session information"""
    sid = get_session_id()
    history = get_conversation_history()
    return jsonify({
        "session_id": sid,
        "message_count": len(history),
        "messages": history
    }), 200


@app.route("/process_text", methods=["POST"])
def process_text():
    data = request.get_json()
    user_text = data.get("text", "").strip()

    if not user_text:
        return jsonify({"error": "No text provided"}), 400

    workflow = get_workflow()
    history = get_conversation_history()
    sid = get_session_id()
    
    # 🔍 DEBUG: Show conversation history before processing
    print("\n" + "=" * 80)
    print("🔍 DEBUG: FLASK APP - BEFORE PROCESSING")
    print("=" * 80)
    print(f"🆔 Session ID: {sid}")
    print(f"📝 User Input: '{user_text}'")
    print(f"📚 Conversation History Length: {len(history)} messages")
    if history:
        print(f"📚 Conversation History Content:")
        for i, msg in enumerate(history):
            role = msg.get('role', 'unknown')
            content = msg.get('content', '')[:80]
            agent = msg.get('agent', 'N/A')
            print(f"   [{i}] {role}: {content}... (agent: {agent})")
    else:
        print(f"📚 No conversation history (first query in this session)")
    print("=" * 80 + "\n")

    result = workflow.process_input(
        user_input=user_text,
        input_type="text",
        conversation_history=history,
    )

    if not result["success"]:
        return jsonify({"error": "Processing failed"}), 500

    update_conversation_history(result["conversation_history"])
    
    # 🔍 DEBUG: Show conversation history after processing
    print("\n" + "=" * 80)
    print("🔍 DEBUG: FLASK APP - AFTER PROCESSING")
    print("=" * 80)
    print(f"🆔 Session ID: {sid}")
    print(f"✅ Response Generated: {result['response'][:100]}...")
    print(f"📚 Updated Conversation History Length: {len(result['conversation_history'])} messages")
    if result['conversation_history']:
        print(f"📚 Updated Conversation History Content:")
        for i, msg in enumerate(result['conversation_history']):
            role = msg.get('role', 'unknown')
            content = msg.get('content', '')[:80]
            agent = msg.get('agent', 'N/A')
            print(f"   [{i}] {role}: {content}... (agent: {agent})")
    print(f"💾 Conversation history saved to: {SESSION_FILE}")
    print("=" * 80 + "\n")

    return jsonify({
        "response": result["response"],
        "audio": result.get("audio_url"),
        "language": result["language"],
        "processing_info": result["processing_info"],
    })


@app.route("/process_audio", methods=["POST"])
def process_audio():
    if "audio" not in request.files:
        return jsonify({"error": "No audio file"}), 400

    audio_file = request.files["audio"]
    suffix = os.path.splitext(audio_file.filename or "")[1] or ".webm"

    temp_path = tempfile.mktemp(suffix=suffix)
    audio_file.save(temp_path)

    try:
        workflow = get_workflow()
        history = get_conversation_history()

        result = workflow.process_input(
            user_input="",
            input_type="audio",
            audio_file_path=temp_path,
            conversation_history=history,
        )

        if not result["success"]:
            return jsonify({"error": "Processing failed"}), 500

        update_conversation_history(result["conversation_history"])

        return jsonify({
            "transcript": result.get("transcript"),
            "response": result["response"],
            "audio": result.get("audio_url"),
            "language": result["language"],
            "processing_info": result["processing_info"],
        })

    finally:
        if os.path.exists(temp_path):
            print(temp_path)


# ---------------------------------------------------
# MAIN
# ---------------------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

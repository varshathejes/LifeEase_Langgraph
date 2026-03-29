"""
Flask application using Async Orchestrator for parallel agent execution

This is an alternative implementation that uses the async orchestrator
for improved performance through parallel agent execution.
"""
from flask import Flask, request, jsonify, session, render_template
from flask_cors import CORS
import os
import tempfile
import logging
import re
from dotenv import load_dotenv

# ---------------------------------------------------
# ENV + CONFIG
# ---------------------------------------------------
load_dotenv()

from sarvamai import SarvamAI  # Official Sarvam SDK for Speech-to-Text (STT) and Text-to-Speech (TTS) inside India

# Import async orchestrator
from async_orchestrator.orchestrator import AsyncOrchestrator, run_orchestrator_sync
from async_orchestrator.agent_adapters import create_adapted_agents

# Import agents
from agents.medical_triage_agent import MedicalTriageAgent
from agents.weather_agent import WeatherAgent
from agents.transport_agent import TransportAgent
from agents.general_agent import GeneralAgent
from agents.medtrans_agent import MedTransAgent
from agents.location_agent import LocationAgent

# Import DB profile layer
from db.profile import init_db, get_profile, upsert_profile, get_history, append_messages, clear_history

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------
# TTS TEXT CLEANER
# ---------------------------------------------------

def clean_for_tts(text: str) -> str:
    """
    Strip everything that should NOT be read aloud by TTS:
      1. HTML anchor tags            <a href="...">label</a>  → "label"
      2. Markdown links              [label](url)             → "label"
      3. Raw URLs                    https://...              → ""
      4. All remaining HTML tags     <br>, <b>, <strong> …   → ""
      5. Collapse extra whitespace
    The visual HTML response shown in the chat is never touched.
    """
    if not text:
        return text
    # 1. HTML anchor → keep inner label
    text = re.sub(r'<a\b[^>]*>(.*?)</a>', r'\1', text, flags=re.IGNORECASE | re.DOTALL)
    # 2. Markdown links → keep label only
    text = re.sub(r'\[([^\]]+)\]\(https?://[^)]+\)', r'\1', text)
    # 3. Any remaining bare URLs
    text = re.sub(r'https?://\S+', '', text)
    # 4. All HTML tags
    text = re.sub(r'<[^>]+>', ' ', text)
    # 5. Tidy up whitespace
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{2,}', '\n', text)
    return text.strip()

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
DEEPINFRA_API_KEY = os.getenv("DEEPINFRA_API_KEY")

if not DEEPINFRA_API_KEY:
    logger.warning("DEEPINFRA_API_KEY not found - async orchestrator will not work")

client = SarvamAI(api_subscription_key=SARVAM_API_KEY)

# ---------------------------------------------------
# SESSION HELPERS
# ---------------------------------------------------

def get_session_id():
    """Get or create session ID. Resets medtrans state on new session."""
    if "session_id" not in session:
        session["session_id"] = os.urandom(16).hex()
        session["medtrans_active"] = False
        session["medtrans_followup_count"] = 0
        logger.info(f"New session created: {session['session_id']}")
    return session["session_id"]

def get_conversation_history():
    """Load conversation history from Postgres."""
    return get_history(get_session_id())

def update_conversation_history(new_messages: list):
    """Append new messages to Postgres conversation history."""
    append_messages(get_session_id(), new_messages)

def clear_session():
    """Clear conversation history and reset medtrans state."""
    sid = get_session_id()
    clear_history(sid)
    session["medtrans_active"] = False
    session["medtrans_followup_count"] = 0
    logger.info(f"Session cleared: {sid}")

# ---------------------------------------------------
# ASYNC ORCHESTRATOR SETUP
# ---------------------------------------------------

# Initialize agents
medical_agent = MedicalTriageAgent()
weather_agent = WeatherAgent()
transport_agent = TransportAgent()
general_agent = GeneralAgent(openai_api_key=OPENAI_API_KEY)
location_agent = LocationAgent()

# MedTransAgent must come after transport_agent and medical_agent
medtrans_agent = MedTransAgent(
    transport_agent=transport_agent,
    medical_triage_agent=medical_agent
)

# Create adapted agents
adapted_agents = create_adapted_agents(
    medical_agent=medical_agent,
    weather_agent=weather_agent,
    transport_agent=transport_agent,
    general_agent=general_agent,
    location_agent=location_agent,
)

# Initialize orchestrator
try:
    orchestrator = AsyncOrchestrator(
        medical_agent=adapted_agents["medical"],
        weather_agent=adapted_agents["weather"],
        transport_agent=adapted_agents["transport"],
        general_agent=adapted_agents["general"],
        medtrans_agent=medtrans_agent,
        location_agent=adapted_agents["location"],
    )
    logger.info("✅ Async orchestrator initialized successfully")
except Exception as e:
    logger.error(f"❌ Failed to initialize async orchestrator: {e}")
    orchestrator = None

# Initialize DB (create tables if needed)
try:
    init_db()
except Exception as e:
    logger.warning(f"DB init failed (profiles unavailable): {e}")

# ---------------------------------------------------
# ROUTES
# ---------------------------------------------------

@app.route("/")
def index():
    """Root endpoint - serve the UI"""
    return render_template("index.html")

@app.route("/health")
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "ok",
        "orchestrator_enabled": orchestrator is not None
    }), 200

@app.route("/clear_session", methods=["POST"])
def clear_session_endpoint():
    """Clear current session's conversation history"""
    try:
        clear_session()
        return jsonify({"status": "success", "message": "Session cleared"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/new_session", methods=["POST"])
def new_session_endpoint():
    """Start a fresh session — clears history and medtrans state."""
    try:
        old_sid = session.pop("session_id", None)
        session.pop("medtrans_active", None)
        session.pop("medtrans_followup_count", None)
        if old_sid:
            clear_history(old_sid)
        new_sid = get_session_id()
        logger.info(f"New session started: {new_sid} (replaced: {old_sid})")
        return jsonify({"status": "success", "session_id": new_sid}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/session_info", methods=["GET"])
def session_info():
    """Get current session information."""
    sid = get_session_id()
    history = get_conversation_history()
    return jsonify({
        "session_id": sid,
        "message_count": len(history),
        "messages": history
    }), 200

@app.route("/process_text", methods=["POST"])
def process_text():
    """
    Process text input using async orchestrator.

    If a MedTrans loop is active (medtrans_active == True in session), the query
    is routed directly to MedTransAgent without going through the orchestrator
    pipeline. The loop closes when medtrans_agent returns loop_closed == True.
    """
    data = request.get_json()
    user_text = data.get("text", "").strip()

    if not user_text:
        return jsonify({"error": "No text provided"}), 400

    if not orchestrator:
        return jsonify({"error": "Async orchestrator not initialized"}), 500

    history = get_conversation_history()
    sid = get_session_id()

    logger.info(f"Processing text for session {sid}: '{user_text}'")
    logger.info(f"Conversation history: {len(history)} messages")

    # Load elder profile from DB (falls back to minimal defaults)
    elder_profile = get_profile(sid) or {
        "name": "User", "age": 0,
        "address_area": "", "address": "",
    }

    # Merge GPS coordinates from request into profile
    device_loc = data.get("device_location") or {}
    if device_loc.get("lat") and device_loc.get("lng"):
        elder_profile["user_lat"] = device_loc["lat"]
        elder_profile["user_lng"] = device_loc["lng"]

    try:
        # ----------------------------------------------------------------
        # MEDTRANS LOOP BRANCH — active on Turn 2+ of medical+transport flow
        # ----------------------------------------------------------------
        if session.get("medtrans_active"):
            followup_count = session.get("medtrans_followup_count", 1)
            logger.info(
                f"[MedTrans Loop] Active — followup_count={followup_count}, "
                f"query='{user_text}'"
            )

            mt_result = medtrans_agent.process(
                query=user_text,
                conversation_history=history,
                followup_count=followup_count,
                elder_profile=elder_profile,
            )

            if mt_result["loop_closed"]:
                session["medtrans_active"] = False
                session["medtrans_followup_count"] = 0
                logger.info("[MedTrans Loop] Closed — loop_closed=True")
            else:
                session["medtrans_followup_count"] = followup_count + 1
                logger.info(
                    f"[MedTrans Loop] Continuing — "
                    f"next followup_count={session['medtrans_followup_count']}"
                )

            # Pick the best text for TTS (prefer tts_response, fall back to response)
            tts_text = clean_for_tts(mt_result.get("tts_response") or mt_result.get("response", ""))
            display_text = mt_result.get("response", "")

            # Update conversation history
            update_conversation_history([
                {"role": "user", "content": user_text},
                {"role": "assistant", "content": display_text, "agent": "medtrans"},
            ])

            # Generate audio
            audio_url = None
            try:
                tts_resp = client.text_to_speech.convert(
                    text=tts_text,
                    target_language_code="en-IN",
                    speaker="priya",
                    model="bulbul:v3",
                )
                if tts_resp and hasattr(tts_resp, "audios") and tts_resp.audios:
                    audio_url = f"data:audio/wav;base64,{tts_resp.audios[0]}"
            except Exception as tts_err:
                logger.warning(f"[MedTrans Loop] Audio generation failed: {tts_err}")

            return jsonify({
                "response": display_text,
                "audio": audio_url,
                "language": "en-IN",
                "processing_info": {
                    "agents_used": ["medtrans"],
                    "execution_type": "medtrans_loop",
                    "dependency_type": "medtrans",
                    "aggregation_strategy": "direct",
                    "medtrans_decision": mt_result.get("decision"),
                    "loop_closed": mt_result["loop_closed"],
                },
            })

        # ----------------------------------------------------------------
        # NORMAL ORCHESTRATOR BRANCH
        # ----------------------------------------------------------------
        result = run_orchestrator_sync(
            orchestrator=orchestrator,
            user_input=user_text,
            conversation_history=history,
            profile_data=elder_profile,
        )

        if not result["success"]:
            logger.error(f"Orchestrator failed: {result.get('error', 'Unknown error')}")
            return jsonify({"error": "Processing failed"}), 500

        # Check if MedTransAgent handled Turn 1 (medical + transport)
        agents_used = result["metadata"]["agents_used"]
        agent_results = result["metadata"].get("agent_results", {})

        if set(agents_used) == {"medical", "transport"} and "medtrans" in agent_results:
            # MedTransAgent handled Turn 1 — activate loop for subsequent turns
            mt_turn1 = agent_results["medtrans"]
            if not mt_turn1.get("loop_closed", True):
                session["medtrans_active"] = True
                session["medtrans_followup_count"] = 1
                logger.info("[MedTrans Loop] Activated — followup_count set to 1")
            else:
                # Loop closed immediately (e.g. emergency on Turn 1)
                session["medtrans_active"] = False
                session["medtrans_followup_count"] = 0
                logger.info("[MedTrans Loop] Closed on Turn 1 (loop_closed=True)")

        # Update conversation history
        update_conversation_history([
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": result["final_response"], "agent": ",".join(agents_used)},
        ])

        logger.info("✅ Response generated successfully")
        logger.info(f"Agents used: {agents_used}")
        logger.info(f"Execution type: {result['metadata']['execution_type']}")
        logger.info(f"Aggregation strategy: {result['metadata']['aggregation_strategy']}")

        # ----------------------------------------------------------------
        # UNIVERSAL TTS RULE
        # Prefer a dedicated tts_response already produced by the agent
        # (e.g. GeneralAgent sets a short "Here are some videos..." string).
        # Only fall back to clean_for_tts(final_response) when no agent
        # produced a specific TTS string — this prevents video titles and
        # ride-booking links from being read aloud.
        # ----------------------------------------------------------------
        audio_url = None
        try:
            # Collect per-agent tts_response values (non-empty ones)
            agent_tts_texts = [
                v.get("tts_response", "")
                for v in agent_results.values()
                if v.get("tts_response", "").strip()
            ]

            if agent_tts_texts:
                # Use the agent-provided TTS text (already clean, no HTML/links)
                tts_text_final = " ".join(agent_tts_texts)
            else:
                # Fallback: strip HTML and links from the display response
                tts_text_final = clean_for_tts(result["final_response"])

            tts_response = client.text_to_speech.convert(
                text=tts_text_final,
                target_language_code="en-IN",
                speaker="priya",
                model="bulbul:v3",
            )
            if tts_response and hasattr(tts_response, "audios") and tts_response.audios:
                audio_url = f"data:audio/wav;base64,{tts_response.audios[0]}"
                logger.info("✅ Audio generated successfully")
        except Exception as e:
            logger.warning(f"Audio generation failed: {e}")

        return jsonify({
            "response": result["final_response"],
            "audio": audio_url,
            "language": "en-IN",
            "processing_info": {
                "agents_used": agents_used,
                "execution_type": result["metadata"]["execution_type"],
                "dependency_type": result["metadata"].get("dependency_type", ""),
                "aggregation_strategy": result["metadata"]["aggregation_strategy"],
            },
        })

    except Exception as e:
        logger.error(f"Error processing text: {e}", exc_info=True)
        return jsonify({"error": f"Processing failed: {str(e)}"}), 500

@app.route("/process_audio", methods=["POST"])
def process_audio():
    """
    Process audio input via Sarvam STT → orchestrator → Sarvam TTS.

    Accepts a multipart/form-data POST with an 'audio' file field.
    Transcribes the audio using Sarvam speech_to_text_translate, then routes
    the transcript through the same pipeline as /process_text.
    """
    if "audio" not in request.files:
        return jsonify({"error": "No audio file provided"}), 400

    if not SARVAM_API_KEY:
        return jsonify({"error": "SARVAM_API_KEY not configured"}), 500

    if not orchestrator:
        return jsonify({"error": "Async orchestrator not initialized"}), 500

    audio_file = request.files["audio"]
    suffix = os.path.splitext(audio_file.filename or "")[1] or ".webm"
    temp_path = tempfile.mktemp(suffix=suffix)
    audio_file.save(temp_path)

    try:
        # ----------------------------------------------------------------
        # STEP 1 — Speech-to-Text (Sarvam STT)
        # ----------------------------------------------------------------
        try:
            with open(temp_path, "rb") as f:
                stt_response = client.speech_to_text.translate(
                    file=f,
                    model="saaras:v3",
                    prompt="Medical, transport, elderly care",
                )
            transcript = (stt_response.transcript or "").strip()
            logger.info(f"STT transcript: '{transcript}'")
        except Exception as stt_err:
            logger.error(f"STT failed: {stt_err}", exc_info=True)
            return jsonify({"error": f"Speech recognition failed: {str(stt_err)}"}), 500

        if not transcript:
            return jsonify({"error": "Could not understand audio — transcript is empty"}), 400

        # ----------------------------------------------------------------
        # STEP 2 — Route transcript through orchestrator (same as /process_text)
        # ----------------------------------------------------------------
        history = get_conversation_history()
        sid = get_session_id()

        logger.info(f"Processing audio transcript for session {sid}: '{transcript}'")

        elder_profile = get_profile(sid) or {
            "name": "User", "age": 0,
            "address_area": "", "address": "",
        }

        # MedTrans loop branch
        if session.get("medtrans_active"):
            followup_count = session.get("medtrans_followup_count", 1)
            logger.info(
                f"[MedTrans Loop / Audio] Active — followup_count={followup_count}"
            )

            mt_result = medtrans_agent.process(
                query=transcript,
                conversation_history=history,
                followup_count=followup_count,
                elder_profile=elder_profile,
            )

            if mt_result["loop_closed"]:
                session["medtrans_active"] = False
                session["medtrans_followup_count"] = 0
            else:
                session["medtrans_followup_count"] = followup_count + 1

            tts_text    = clean_for_tts(mt_result.get("tts_response") or mt_result.get("response", ""))
            display_text = mt_result.get("response", "")

            update_conversation_history([
                {"role": "user", "content": transcript},
                {"role": "assistant", "content": display_text, "agent": "medtrans"},
            ])

            audio_url = None
            try:
                tts_resp = client.text_to_speech.convert(
                    text=tts_text,
                    target_language_code="en-IN",
                    speaker="priya",
                    model="bulbul:v3",
                )
                if tts_resp and hasattr(tts_resp, "audios") and tts_resp.audios:
                    audio_url = f"data:audio/wav;base64,{tts_resp.audios[0]}"
            except Exception as tts_err:
                logger.warning(f"[MedTrans Loop / Audio] TTS failed: {tts_err}")

            return jsonify({
                "transcript": transcript,
                "response": display_text,
                "audio": audio_url,
                "language": "en-IN",
                "processing_info": {
                    "agents_used": ["medtrans"],
                    "execution_type": "medtrans_loop",
                    "dependency_type": "medtrans",
                    "aggregation_strategy": "direct",
                    "medtrans_decision": mt_result.get("decision"),
                    "loop_closed": mt_result["loop_closed"],
                },
            })

        # Normal orchestrator branch
        result = run_orchestrator_sync(
            orchestrator=orchestrator,
            user_input=transcript,
            conversation_history=history,
            profile_data=elder_profile,
        )

        if not result["success"]:
            logger.error(f"Orchestrator failed: {result.get('error', 'Unknown')}")
            return jsonify({"error": "Processing failed"}), 500

        agents_used   = result["metadata"]["agents_used"]
        agent_results = result["metadata"].get("agent_results", {})

        if set(agents_used) == {"medical", "transport"} and "medtrans" in agent_results:
            mt_turn1 = agent_results["medtrans"]
            if not mt_turn1.get("loop_closed", True):
                session["medtrans_active"] = True
                session["medtrans_followup_count"] = 1
            else:
                session["medtrans_active"] = False
                session["medtrans_followup_count"] = 0

        update_conversation_history([
            {"role": "user", "content": transcript},
            {"role": "assistant", "content": result["final_response"], "agent": ",".join(agents_used)},
        ])

        logger.info(f"✅ Audio response generated — agents: {agents_used}")

        # ----------------------------------------------------------------
        # UNIVERSAL TTS RULE (same as /process_text)
        # ----------------------------------------------------------------
        audio_url = None
        try:
            tts_text_final = clean_for_tts(result["final_response"])
            tts_response = client.text_to_speech.convert(
                text=tts_text_final,
                target_language_code="en-IN",
                speaker="priya",
                model="bulbul:v3",
            )
            if tts_response and hasattr(tts_response, "audios") and tts_response.audios:
                audio_url = f"data:audio/wav;base64,{tts_response.audios[0]}"
                logger.info("✅ Audio (TTS) generated successfully")
        except Exception as tts_err:
            logger.warning(f"TTS generation failed: {tts_err}")

        return jsonify({
            "transcript": transcript,
            "response": result["final_response"],
            "audio": audio_url,
            "language": "en-IN",
            "processing_info": {
                "agents_used": agents_used,
                "execution_type": result["metadata"]["execution_type"],
                "dependency_type": result["metadata"].get("dependency_type", ""),
                "aggregation_strategy": result["metadata"]["aggregation_strategy"],
            },
        })

    except Exception as e:
        logger.error(f"Error processing audio: {e}", exc_info=True)
        return jsonify({"error": f"Audio processing failed: {str(e)}"}), 500

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

@app.route("/profile", methods=["GET"])
def get_profile_endpoint():
    """Get the current session's user profile."""
    sid = get_session_id()
    profile = get_profile(sid)
    if not profile:
        return jsonify({"profile": None}), 200
    return jsonify({"profile": profile}), 200


@app.route("/profile", methods=["POST"])
def save_profile_endpoint():
    """Create or update the current session's user profile."""
    sid = get_session_id()
    data = request.get_json() or {}
    try:
        profile = upsert_profile(sid, data)
        return jsonify({"status": "success", "profile": profile}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ---------------------------------------------------
# MAIN
# ---------------------------------------------------
if __name__ == "__main__":
    if not DEEPINFRA_API_KEY:
        logger.warning("=" * 80)
        logger.warning("WARNING: DEEPINFRA_API_KEY not set!")
        logger.warning("Async orchestrator will not work without this key.")
        logger.warning("Please set DEEPINFRA_API_KEY in your .env file.")
        logger.warning("=" * 80)
    
    logger.info("=" * 80)
    logger.info("Starting Flask app with Async Orchestrator")
    logger.info("=" * 80)
    logger.info(f"Orchestrator enabled: {orchestrator is not None}")
    logger.info("=" * 80)
    
    app.run(host="0.0.0.0", port=5000, debug=False)

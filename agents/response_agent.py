"""
Response Agent - Handles translation back to user language and TTS generation
"""
import os
import time
import re
from sarvamai import SarvamAI
from sarvamai.play import save as sarvam_save
from agents.base_agent import BaseAgent
from graph.state import ConversationState
from pydub import AudioSegment   # ✅ FIX: REQUIRED IMPORT


class ResponseAgent(BaseAgent):
    """Agent responsible for final response preparation - translation and TTS"""
    
    def __init__(self, sarvam_client: SarvamAI, session_id: str):
        super().__init__("response_agent")
        self.client = sarvam_client
        self.session_id = session_id
    
    def process(self, state: ConversationState) -> ConversationState:
        """Translate response back to user language and generate TTS"""
        
        try:
            self.log_info("Processing final response")
            
            # Use tts_response for TTS generation if available, otherwise use gemma_response
            tts_text = state.tts_response if state.tts_response else state.gemma_response
            display_text = state.gemma_response  # Always use gemma_response for display
            
            if not display_text:
                # Fallback if no response
                display_text = "I apologize, but I couldn't generate a response."
                tts_text = display_text
            
            # Step 1: Translate back to user's language (use TTS text for translation)
            final_text = self._translate_from_english(
                tts_text, 
                state.detected_language
            )
            
            # Step 2: Generate TTS audio (use the translated TTS text)
            audio_url = self._generate_tts(final_text, state.detected_language)
            
            # Step 3: Update state (use display text for final response)
            final_display_text = self._translate_from_english(
                display_text,
                state.detected_language
            )
            
            updates = {
                "final_response": final_display_text,  # HTML version for display
                "audio_url": audio_url,
                "agent_outputs": {**state.agent_outputs, "response_agent": {
                    "translation_completed": True,
                    "tts_generated": audio_url is not None,
                    "final_language": state.detected_language,
                    "used_separate_tts_text": bool(state.tts_response)
                }}
            }
            
            self.log_info("Response processing completed successfully")
            return self.update_state(state, updates)
            
        except Exception as e:
            self.log_error("Response processing failed", e)
            # Fallback to English response without audio
            updates = {
                "final_response": state.gemma_response or "I apologize, but I couldn't process your request.",
                "audio_url": None,
                "error_info": {"step": "response_processing", "message": str(e)}
            }
            return self.update_state(state, updates)
    
    def _translate_from_english(self, text: str, target_language_code: str) -> str:
        """Translate English text back to target language"""
        try:
            if target_language_code == 'en-IN':
                return text
                
            self.log_info(f"Translating from English to {target_language_code}")
            
            response = self.client.text.translate(
                input=text,
                source_language_code="en-IN",
                target_language_code=target_language_code,
                mode="formal",
                model="sarvam-translate:v1",
                numerals_format="native",
                speaker_gender="Male",
                enable_preprocessing=False
            )
            
            # Ensure we're getting the translated text properly
            if hasattr(response, 'translated_text'):
                translated_text = response.translated_text
            else:
                # Fallback if response structure is different
                translated_text = str(response)
                self.log_warning("Unexpected response format from translation API")
                
            self.log_info(f"Translated text: {translated_text[:100]}...")  # Log first 100 chars
            return translated_text
            
        except Exception as e:
            self.log_error(f"Translation failed. Source text: {text[:200]}", e)
            return text  # Return original text if translation fails
    
    def _generate_tts(self, text: str, target_language_code: str):
        """
        Generate TTS audio using Sarvam Bulbul
        and return Base64-encoded WAV (browser safe)
        """
        try:
            import base64

            spoken_text = self._clean_for_tts(text)

            if not spoken_text.strip():
                self.log_error("Text is empty after cleaning, cannot generate TTS")
                return None

            tmp_dir = "tmp_audio"
            os.makedirs(tmp_dir, exist_ok=True)

            raw_path = os.path.join(tmp_dir, f"tts_raw_{self.session_id}.wav")
            final_path = os.path.join(tmp_dir, f"tts_final_{self.session_id}.wav")

            self.log_info(f"Generating TTS: {spoken_text[:50]}...")

            # 🔹 Step 1 — Generate WAV from Sarvam
            tts_response = self.client.text_to_speech.convert(
                text=spoken_text,
                target_language_code=target_language_code,
                speaker="anushka",
                pace=0.9,
                speech_sample_rate=22050,
                model="bulbul:v3"
            )

            sarvam_save(tts_response, raw_path)

            # 🔹 Step 2 — Convert to browser-safe WAV
            audio = AudioSegment.from_file(raw_path)
            audio = (
                audio.set_frame_rate(16000)
                    .set_channels(1)
                    .set_sample_width(2)   # 16-bit PCM
            )
            audio.export(final_path, format="wav")

            # 🔹 Step 3 — Encode as Base64
            with open(final_path, "rb") as f:
                audio_base64 = base64.b64encode(f.read()).decode("utf-8")

            # Cleanup
            os.remove(raw_path)
            #os.remove(final_path)

            self.log_info("TTS generated and encoded as Base64")
            
            
            return f"data:audio/wav;base64,{audio_base64}"


            #return audio_base64

        except Exception as e:
            self.log_error("TTS generation failed", e)
            return None

    
    def _generate_tts_fallback(self, text: str) -> str:

        try:

            spoken_text = self._clean_for_tts(text)
    
            audio_dir = os.path.join("static", "audio")

            os.makedirs(audio_dir, exist_ok=True)
    
            timestamp = str(int(time.time() * 1000))

            raw_filename = f"tts_raw_fallback_{self.session_id}_{timestamp}.wav"

            final_filename = f"tts_fallback_{self.session_id}_{timestamp}.wav"
    
            raw_audio_path = os.path.join(audio_dir, raw_filename)

            final_audio_path = os.path.join(audio_dir, final_filename)
    
            tts_response = self.client.text_to_speech.convert(

                text=spoken_text,

                target_language_code="en-IN",

                speaker="priya",

                pace=0.7,

                speech_sample_rate=22050,

                model="bulbul:v3"

            )
    
            sarvam_save(tts_response, raw_audio_path)
    
            audio = AudioSegment.from_file(raw_audio_path)

            audio = audio.set_frame_rate(16000).set_channels(1).set_sample_width(2)
    
            audio.export(final_audio_path, format="wav", codec="pcm_s16le")
    
            os.remove(raw_audio_path)
    
            if os.path.exists(final_audio_path):

                return f"/static/audio/{final_filename}"
    
            return None
    
        except Exception as e:

            self.log_error("Fallback TTS failed", e)

            return None

 
    
    def _clean_for_tts(self, text: str) -> str:
        """Clean text for stable TTS output"""
        # Remove HTML tags completely
        text = re.sub(r'<[^>]+>', '', text)
        
        # Remove HTML entities
        text = re.sub(r'&[a-zA-Z0-9#]+;', '', text)
        
        # Remove markdown
        text = re.sub(r'[*_#`]', '', text)
        
        # Replace special characters with pauses instead of reading them
        # | (pipe) and / (slash) become commas for natural pauses
        text = text.replace('|', ', ')
        text = text.replace('/', ', ')
        text = text.replace('\\', ', ')
        
        # Remove other special characters that might be read aloud
        text = re.sub(r'[~@#$%^&*()_+=\[\]{};<>]', ' ', text)
        
        # Normalize pauses
        text = re.sub(r'\n+', '. ', text)
        
        # Clean whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Ensure proper ending
        if not text.endswith(('.', '!', '?')):
            text += '.'
        
        return text
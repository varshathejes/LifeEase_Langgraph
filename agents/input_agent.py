"""
Input Agent - Handles STT, language detection, and translation to English
"""
import os
import tempfile
from langdetect import detect
from sarvamai import SarvamAI
from agents.base_agent import BaseAgent
from graph.state import ConversationState


class InputAgent(BaseAgent):
    """Agent responsible for processing user input (text/audio) and preparing it for processing"""
    
    def __init__(self, sarvam_client: SarvamAI):
        super().__init__("input_agent")
        self.client = sarvam_client
        
        # Language mapping
        self.language_mapping = {
            'bn': 'bn-IN', 'en': 'en-IN', 'gu': 'gu-IN', 'hi': 'hi-IN',
            'kn': 'kn-IN', 'ml': 'ml-IN', 'mr': 'mr-IN', 'or': 'or-IN',
            'pa': 'pa-IN', 'ta': 'ta-IN', 'te': 'te-IN', 'as': 'as-IN',
            'ur': 'ur-IN', 'sa': 'sa-IN'
        }
    
    def process(self, state: ConversationState) -> ConversationState:
        """Process user input - transcribe audio if needed, detect language, translate to English"""
        
        try:
            self.log_info(f"Processing {state.input_type} input")
            
            # Step 1: Get text from input
            if state.input_type == "audio":
                transcript, detected_lang = self._transcribe_audio(state.audio_file_path)
                if not transcript:
                    return self.update_state(state, {
                        "error_info": {"step": "transcription", "message": "Failed to transcribe audio"}
                    })
                
                text = transcript
                language_code = detected_lang or self._detect_language(transcript)
            else:
                text = state.user_input
                language_code = self._detect_language(text)
            
            self.log_info(f"Detected language: {language_code}")
            
            # Step 2: Translate to English if needed
            english_text = self._translate_to_english(text, language_code)
            
            # Step 3: Update state
            updates = {
                "user_input": text,
                "original_transcript": text,  # Store original for audio input
                "detected_language": language_code,
                "english_text": english_text,
                "agent_outputs": {**state.agent_outputs, "input_agent": {
                    "original_text": text,
                    "detected_language": language_code,
                    "english_text": english_text
                }}
            }
            
            self.log_info("Input processing completed successfully")
            return self.update_state(state, updates)
            
        except Exception as e:
            self.log_error("Input processing failed", e)
            return self.update_state(state, {
                "error_info": {"step": "input_processing", "message": str(e)}
            })
    
    def _transcribe_audio(self, audio_file_path: str):
        """Transcribe audio using Sarvam Saarika"""
        try:
            import time
            import wave
            import struct

            self.log_info(f"Transcribing audio: {audio_file_path}")

            # Small delay to ensure file is fully written (Windows fix)
            time.sleep(0.2)

            # File existence check
            if not os.path.exists(audio_file_path):
                self.log_error(f"❌ Audio file does not exist at: {audio_file_path}")
                return None, None

            # File size check (avoid empty / very short audio)
            file_size = os.path.getsize(audio_file_path)
            self.log_info(f"Audio file size: {file_size} bytes")
            
            if file_size < 10:  # Very small files are likely invalid
                self.log_error(f"❌ Audio file too small ({file_size} bytes)")
                return None, None

            # Convert to WAV if needed
            self.log_info("Converting audio to WAV format...")
            wav_file_path = self._ensure_wav_format(audio_file_path)
            if not wav_file_path:
                self.log_error("❌ Audio format conversion failed")
                return None, None

            self.log_info(f"✅ WAV file ready: {wav_file_path}")

            # Validate WAV file
            try:
                with wave.open(wav_file_path, 'rb') as wf:
                    self.log_info(
                        f"Audio info → channels={wf.getnchannels()}, "
                        f"rate={wf.getframerate()}, frames={wf.getnframes()}"
                    )
            except Exception as e:
                self.log_error(f"❌ Error validating WAV file: {e}")
                return None, None

            # Transcribe using the WAV file
            self.log_info("Calling Sarvam ASR API...")
            with open(wav_file_path, "rb") as audio_stream:
                response = self.client.speech_to_text.transcribe(
                    file=audio_stream,
                    model="saarika:v2.5"
                )

            transcript = getattr(response, 'transcript', None)
            language_code = getattr(response, 'language_code', None)

            # Clean up converted file if it's different from original
            if wav_file_path != audio_file_path and os.path.exists(wav_file_path):
                try:
                    os.remove(wav_file_path)
                except:
                    pass

            if transcript:
                self.log_info(f"✅ Transcription successful: {transcript[:50]}...")
                return transcript, language_code
            else:
                self.log_error("❌ No transcript returned from API")

            return None, None

        except Exception as e:
            if "duration greater than 30 seconds" in str(e):
                self.log_info("Audio too long, trying batch API...")
                return self._transcribe_batch_api(audio_file_path)

            self.log_error(f"❌ Transcription failed with error: {e}")
            import traceback
            traceback.print_exc()
            return None, None

    def _ensure_wav_format(self, audio_file_path: str) -> str:
        """Ensure the audio file is in WAV format, convert if necessary"""
        try:
            # First, detect the actual file format
            with open(audio_file_path, 'rb') as f:
                header = f.read(12)
                
            # Check if it's already a valid WAV file
            if header.startswith(b'RIFF') and b'WAVE' in header:
                self.log_info("File is already in WAV format")
                return audio_file_path
            
            # Try to identify the format and convert
            self.log_info(f"File header: {header[:4]}, attempting format conversion")
            
            # Use ffmpeg directly first (since it's available and working)
            try:
                import subprocess
                wav_path = audio_file_path.replace('.webm', '_converted.wav').replace('.ogg', '_converted.wav').replace('.mp3', '_converted.wav').replace('.flac', '_converted.wav')
                
                self.log_info(f"Converting audio using ffmpeg: {audio_file_path} -> {wav_path}")
                
                # Try ffmpeg conversion with optimized settings for speech recognition
                result = subprocess.run([
                    'ffmpeg', '-i', audio_file_path, 
                    '-acodec', 'pcm_s16le',  # 16-bit PCM
                    '-ar', '16000',          # 16kHz sample rate (good for speech)
                    '-ac', '1',              # Mono channel
                    wav_path, '-y'           # Overwrite output file
                ], capture_output=True, text=True, timeout=30)
                
                if result.returncode == 0 and os.path.exists(wav_path):
                    file_size = os.path.getsize(wav_path)
                    self.log_info(f"Successfully converted audio using ffmpeg: {wav_path} ({file_size} bytes)")
                    return wav_path
                else:
                    self.log_error(f"ffmpeg conversion failed: {result.stderr}")
                    
            except (subprocess.TimeoutExpired, FileNotFoundError, Exception) as e:
                self.log_error(f"ffmpeg conversion failed: {e}")
                
            # Fallback: try with pydub if ffmpeg fails
            try:
                self.log_info("Trying pydub as fallback...")
                from pydub import AudioSegment
                
                # Detect format based on header
                if header.startswith(b'\x1a\x45\xdf\xa3'):  # WebM/Matroska
                    audio = AudioSegment.from_file(audio_file_path, format="webm")
                elif header.startswith(b'OggS'):  # OGG
                    audio = AudioSegment.from_file(audio_file_path, format="ogg")
                elif header.startswith(b'ID3') or header[1:4] == b'ID3':  # MP3
                    audio = AudioSegment.from_file(audio_file_path, format="mp3")
                elif header.startswith(b'fLaC'):  # FLAC
                    audio = AudioSegment.from_file(audio_file_path, format="flac")
                else:
                    # Try to let pydub auto-detect
                    audio = AudioSegment.from_file(audio_file_path)
                
                # Convert to WAV
                wav_path = audio_file_path.replace('.webm', '_converted.wav').replace('.ogg', '_converted.wav').replace('.mp3', '_converted.wav').replace('.flac', '_converted.wav')
                audio.export(wav_path, format="wav")
                
                self.log_info(f"Successfully converted audio to WAV format using pydub: {wav_path}")
                return wav_path
                
            except ImportError:
                self.log_error("pydub not available for audio conversion")
            except Exception as e:
                self.log_error(f"Audio conversion failed with pydub: {e}")
                
            # If both methods fail, return None
            self.log_error("All audio conversion methods failed")
            return None
                    
        except Exception as e:
            self.log_error(f"Error in format detection/conversion: {e}")
            return None

    
    def _transcribe_batch_api(self, audio_file_path: str):
        """Handle long audio files using batch API"""
        try:
            self.log_info("Processing with batch API...")
            
            job = self.client.speech_to_text_job.create_job(
                model="saarika:v2.5",
                with_diarization=False,
                num_speakers=1
            )
            
            job.upload_files(file_paths=[audio_file_path])
            job.start()
            job.wait_until_complete()
            
            file_results = job.get_file_results()
            
            if len(file_results['successful']) == 0:
                self.log_error("Batch processing failed")
                return None, None
            
            output_dir = "./batch_output"
            os.makedirs(output_dir, exist_ok=True)
            job.download_outputs(output_dir=output_dir)
            
            # Parse results
            import json
            for file in os.listdir(output_dir):
                if file.endswith('.json'):
                    with open(os.path.join(output_dir, file), 'r', encoding='utf-8') as f:
                        result = json.load(f)
                        
                        if 'transcript' in result:
                            transcript = result['transcript']
                            language_code = result.get('language_code', 'unknown')
                            self.log_info("Batch transcription successful")
                            return transcript, language_code
            
            return None, None
            
        except Exception as e:
            self.log_error("Batch API failed", e)
            return None, None
    
    def _detect_language(self, text: str) -> str:
        """Detect language from text"""
        try:
            lang = detect(text)
            return self.language_mapping.get(lang, 'en-IN')
        except:
            return 'en-IN'
    
    def _translate_to_english(self, text: str, source_language_code: str) -> str:
        """Translate text to English using Sarvam"""
        try:
            if source_language_code == 'en-IN':
                return text
            
            self.log_info(f"Translating from {source_language_code} to English")
            
            response = self.client.text.translate(
                input=text,
                source_language_code=source_language_code,
                target_language_code="en-IN",
                mode="formal",
                model="sarvam-translate:v1",
                numerals_format="native",
                speaker_gender="Male",
                enable_preprocessing=False
            )
            
            translated_text = response.translated_text
            self.log_info("Translation successful")
            return translated_text
            
        except Exception as e:
            self.log_error("Translation failed", e)
            return text  # Return original if translation fails
"""
General Agent - Handles non-medical queries using OpenAI GPT with YouTube search integration
"""
import os
import openai
from typing import List, Dict
from agents.base_agent import BaseAgent
import re
from graph.state import ConversationState
try:
    from youtube_search import YoutubeSearch
    YOUTUBE_SEARCH_AVAILABLE = True
except ImportError:
    YOUTUBE_SEARCH_AVAILABLE = False
    print("Warning: youtube_search not available. Install with: pip install youtube-search==2.1.2")


class GeneralAgent(BaseAgent):
    """Agent responsible for handling general (non-medical) queries using OpenAI with YouTube search"""
    
    def __init__(self, openai_api_key: str, model: str = "gpt-3.5-turbo", max_history: int = 6):
        super().__init__("general_agent")
        self.client = openai.OpenAI(api_key=openai_api_key)
        self.model = model
        self.max_history = max_history
        
        # YouTube API key (optional - falls back to youtube-search if not available)
        self.youtube_api_key = os.getenv("YOUTUBE_API_KEY")
        
        # Language names for better prompts
        self.language_names = {
            'bn-IN': 'Bengali', 'en-IN': 'English', 'gu-IN': 'Gujarati', 
            'hi-IN': 'Hindi', 'kn-IN': 'Kannada', 'ml-IN': 'Malayalam',
            'mr-IN': 'Marathi', 'or-IN': 'Odia', 'pa-IN': 'Punjabi',
            'ta-IN': 'Tamil', 'te-IN': 'Telugu', 'as-IN': 'Assamese',
            'ur-IN': 'Urdu', 'sa-IN': 'Sanskrit'
        }
        
        # Entertainment/YouTube search keywords
        self.entertainment_keywords = [
            'song', 'music', 'movie', 'film', 'video', 'watch', 'play', 'listen',
            'singer', 'actor', 'actress', 'show', 'series', 'cinema', 'bollywood',
            'hollywood', 'kollywood', 'tollywood', 'album', 'track', 'melody',
            'tune', 'dance', 'comedy', 'drama', 'action', 'romance', 'thriller',
            'documentary', 'trailer', 'scene', 'clip', 'performance', 'concert',
            'live', 'cover', 'remix', 'mashup', 'playlist', 'channel'
        ]
        
        # Blocked/inappropriate content keywords for YouTube search
        self.blocked_keywords = [
            'xxx', 'porn', 'sex', 'nude', 'naked', 'adult', 'explicit', 'nsfw',
            'kiss', 'intimate', 'erotic', 'seductive', 'sensual', 'hot scenes',
            'bedroom', 'romantic scenes', 'love making', 'passionate', 'steamy',
            'violence', 'gore', 'blood', 'killing', 'murder', 'death', 'suicide',
            'drugs', 'alcohol', 'smoking', 'gambling', 'betting', 'casino',
            'hate', 'racist', 'discrimination', 'offensive', 'vulgar', 'abuse'
        ]
    
    def process(self, state: ConversationState) -> ConversationState:
        """Generate response using OpenAI GPT for general queries with YouTube search integration"""
        
        try:
            self.log_info("Processing general query with potential YouTube search")
            
            # Check if medical triage already provided a response
            if state.medical_triage_detected and state.gemma_response:
                self.log_info("Medical triage response already exists, skipping general conversation generation")
                return self.update_state(state, {
                    "agent_outputs": {**state.agent_outputs, "general_agent": {
                        "response_generated": False,
                        "skipped_reason": "medical_triage_response_exists",
                        "existing_response": state.gemma_response
                    }}
                })
            
            # Get the query text
            query_text = state.english_text or state.user_input
            
            # Check if this is an entertainment/YouTube search request
            if self._is_entertainment_request(query_text):
                self.log_info("Detected entertainment request, attempting YouTube search")
                
                # Check for blocked content
                if self._is_blocked_content(query_text):
                    self.log_info("Blocked inappropriate content request")
                    blocked_response = self._get_blocked_content_response()
                    html_response = blocked_response
                    tts_response = blocked_response
                else:
                    # Perform YouTube search (returns both HTML and TTS versions)
                    html_response, tts_response = self._handle_youtube_search(query_text, state)
                
                # Update state with YouTube search response
                updates = {
                    "gemma_response": html_response,  # HTML version for web display
                    "tts_response": tts_response,     # Clean text for TTS
                    "agent_outputs": {**state.agent_outputs, "general_agent": {
                        "response_generated": True,
                        "response_type": "youtube_search",
                        "query_processed": query_text,
                        "blocked_content": self._is_blocked_content(query_text)
                    }}
                }
                
                return self.update_state(state, updates)
            
            # Handle regular general queries with OpenAI
            return self._handle_regular_query(state)
            
        except Exception as e:
            self.log_error("General query processing failed", e)
            return self.update_state(state, {
                "error_info": {"step": "general_conversation", "message": str(e)}
            })
    
    def _build_conversation_messages(self, state: ConversationState, language_name: str) -> List[Dict[str, str]]:
        """Build conversation messages for OpenAI API with selective elder context"""
        
        # Base system prompt
        system_content = f"""You are a helpful AI assistant for elderly users.

CRITICAL: - Respond ONLY in English.
- Do NOT translate.
- Do NOT use the user's language.

You handle general queries (non-medical topics) such as:
- General knowledge questions
- Technology help
- Daily life advice
- Entertainment recommendations
- Weather, news, current events
- Cooking, recipes
- Travel information
- Educational topics
- Hobbies and interests

CONVERSATION CONTINUITY (CRITICAL):
- You have access to the FULL conversation history above.
- ALWAYS read and understand the ENTIRE conversation before responding.
CONVERSATION CONTINUITY (CRITICAL - MUST FOLLOW):
- You have access to the FULL conversation history in the messages above.
- ALWAYS read and understand the ENTIRE conversation before responding.
- When the user asks a follow-up question, ALWAYS look back at what they mentioned earlier.
- NEVER treat questions as isolated - they are part of an ongoing conversation.

EXAMPLES OF FOLLOW-UP QUESTIONS YOU MUST HANDLE:
1. User: "I have diabetes" → You: "Managing diabetes..."
   User: "What should I eat?" → You MUST give diabetes-specific food advice
   
2. User: "I have chest pain" → You: "Chest pain can be serious..."
   User: "What to eat?" → You MUST give advice for someone with chest pain

CRITICAL RULE FOR FOLLOW-UPS:
- If the user asks "what to eat", "what should I do", etc.
- ALWAYS check the conversation history for context (health conditions, preferences)
- ALWAYS reference relevant context in your response
- NEVER give generic advice when you have specific context

IMPORTANT: 
- If the user asks medical questions, politely redirect them to consult healthcare professionals.
- Do NOT provide medical advice, diagnoses, or medication recommendations.
- However, if they mentioned a health condition earlier in the conversation, you CAN reference it when giving general lifestyle advice.

Provide helpful, accurate, and age-appropriate responses.
Keep your answers clear, concise, and easy to understand.
Be warm, friendly, and patient.
Follow the conversation naturally.
If the user continues a topic, stay on it.
If the user asks something unrelated, answer it freshly.
Provide a concise response suitable for an elderly person.

Remember: Your entire response must be in English"""

        # Add elder context if available - BASIC PERSONAL INFO ONLY
        if state and state.elder_profile:
            profile = state.elder_profile
            elder_name = profile.get("name", "")
            elder_age = profile.get("age", "")
            elder_dob = profile.get("date_of_birth", "")
            elder_gender = profile.get("gender", "")
            elder_address = profile.get("address", "")
            
            if elder_name:
                system_content += f"\n\nELDER CONTEXT:\n- You are speaking with {elder_name}\n"
                if elder_age:
                    system_content += f"- Age: {elder_age}\n"
                if elder_dob:
                    system_content += f"- Date of Birth: {elder_dob}\n"
                if elder_gender:
                    system_content += f"- Gender: {elder_gender}\n"
                if elder_address:
                    system_content += f"- Lives in: {elder_address}\n"
                system_content += "- Use their name naturally in conversation when appropriate\n"
                system_content += "- Be personalized and friendly\n"
                system_content += "- You can share their basic personal information (name, age, date of birth, gender, address) when they ask\n"
                system_content += "- Do NOT mention their medical conditions, medications, or health details unless they specifically ask about them\n"
                system_content += "- For any medical questions, redirect them to consult their healthcare provider\n"
        
        messages = [{"role": "system", "content": system_content}]
        
        # Add conversation history (last 6 messages for context)
        for msg in state.conversation_history[-6:]:
            role = "user" if msg["role"] == "user" else "assistant"
            messages.append({
                "role": role,
                "content": msg["content"]
            })
        
        # Add current user message
        messages.append({
            "role": "user",
            "content": state.english_text
        })
        
        return messages
    
    def _call_openai(self, messages: List[Dict[str, str]]) -> str:
        """Call OpenAI API"""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7,
                max_tokens=500,
                top_p=0.9
            )
            
            if not response.choices:
                self.log_error("No choices in OpenAI response")
                return None
            
            content = response.choices[0].message.content
            if not content:
                self.log_error("Empty content in OpenAI response")
                return None
            
            return content.strip()
            
        except Exception as e:
            self.log_error("OpenAI API call failed", e)
            return None
    
    def _update_conversation_history(self, current_history: List[Dict[str, str]], 
                                   user_input: str, assistant_response: str) -> List[Dict[str, str]]:
        """Update conversation history with new exchange"""
        
        # Create new history list
        updated_history = current_history.copy()
        
        # Add new messages with agent tracking
        updated_history.append({"role": "user", "content": user_input})
        updated_history.append({"role": "assistant", "content": assistant_response, "agent": "general_agent"})
        
        # Keep memory manageable
        if len(updated_history) > self.max_history:
            updated_history = updated_history[-self.max_history:]
        
        return updated_history
    


    def _is_generic_music_request(self, text: str) -> bool:
        """
        Detect generic music request reliably.
        Works for BOTH typed text and speech transcription.
        """

        if not text:
            return False

        text_lower = text.lower().strip()

        # Remove punctuation from speech transcripts
        text_lower = re.sub(r"[^\w\s]", "", text_lower)

        words = text_lower.split()

        music_words = {
            "song", "songs", "music", "video", "videos","any","my favourite"
        }

        filler_words = {
            "play", "some", "me", "my", "for", "please",
            "can", "you", "could", "would", "something",
            "anything", "the", "a", "an", "to", "put",
            "on", "show", "find", "listen"
        }

        # Remove filler words
        core_words = [w for w in words if w not in filler_words]

        # Debug
        print("🔍 Generic Music Request Check:")
        print("   Original:", text)
        print("   Cleaned:", text_lower)
        print("   Core words:", core_words)

        # If no meaningful words left → generic
        if len(core_words) == 0:
            return True

        # If remaining words are only music-related → generic
        if all(word in music_words for word in core_words):
            return True

        return False

    
    def _is_entertainment_request(self, text: str) -> bool:
        """Check if the query is an entertainment/YouTube search request"""
        text_lower = text.lower()
        
        # Check for entertainment keywords
        has_entertainment_keyword = any(keyword in text_lower for keyword in self.entertainment_keywords)
        
        # Check for specific phrases that indicate entertainment requests
        entertainment_phrases = [
            'play', 'show me', 'find', 'search for', 'i want to watch',
            'i want to listen', 'put on', 'can you play', 'show', 'find me'
        ]
        
        has_entertainment_phrase = any(phrase in text_lower for phrase in entertainment_phrases)
        
        return has_entertainment_keyword or (has_entertainment_phrase and 
                                           any(word in text_lower for word in ['song', 'music', 'movie', 'video']))
    
    def _is_blocked_content(self, text: str) -> bool:
        """Check if the query contains blocked/inappropriate content"""
        text_lower = text.lower()
        return any(blocked_word in text_lower for blocked_word in self.blocked_keywords)
    
    def _get_blocked_content_response(self) -> str:
        """Return appropriate response for blocked content"""
        return ("I'm sorry, but I can't search for that type of content. "
                "I'm here to help you find family-friendly entertainment like songs, movies, "
                "educational videos, and other appropriate content. "
                "Please try searching for something else!")
    
    def _handle_youtube_search(self, query: str, state: ConversationState = None) -> tuple[str, str]:
        """Handle YouTube search requests with music preferences support"""
        
        query = query.strip().lower()
        is_generic = self._is_generic_music_request(query)

        
        self.log_info(f"🎵 YouTube Search Debug:")
        self.log_info(f"   Original query: '{query}'")
        self.log_info(f"   Is generic request: {is_generic}")
        self.log_info(f"   State exists: {state is not None}")
        self.log_info(f"   Elder profile exists: {state.elder_profile is not None if state else False}")
        
        # Debug: Show full profile keys if profile exists
        if state and state.elder_profile:
            print(f"   Profile keys: {list(state.elder_profile.keys())}")
            print(f"   Profile has music_preferences key: {'music_preferences' in state.elder_profile}")
        
        # If generic music request and elder has music preferences, use those
        if is_generic and state and state.elder_profile:
            music_prefs = state.elder_profile.get("music_preferences", "")
            self.log_info(f"   Music preferences from DB: '{music_prefs}'")
            
            if music_prefs and music_prefs.strip():
                self.log_info(f"✅ Using elder's music preferences: {music_prefs}")
                query = music_prefs  # Replace query with their preferences
            else:
                self.log_info("⚠️ Generic music request but no music preferences found in profile")
        else:
            if not is_generic:
                self.log_info(f"ℹ️ Specific request detected, using original query: {query}")
            else:
                self.log_info(f"⚠️ Generic request but missing state or profile")
        
        self.log_info(f"   Final search query: '{query}'")
        
        # Try YouTube API first if available, then fall back to youtube-search
        if self.youtube_api_key:
            return self._youtube_api_search(query)
        elif YOUTUBE_SEARCH_AVAILABLE:
            return self._youtube_search_fallback(query)
        else:
            error_msg = ("I'd love to help you find videos, but the YouTube search feature isn't available right now. "
                        "Please try asking me other questions!")
            return error_msg, error_msg
    
    def _youtube_api_search(self, query: str) -> tuple[str, str]:
        """Search using YouTube API (like your working code)"""
        try:
            import requests
            from urllib.parse import quote
            
            self.log_info(f"Performing YouTube API search for: {query}")
            
            url = (
                "https://www.googleapis.com/youtube/v3/search"
                "?part=snippet&type=video&maxResults=4"
                f"&q={quote(query)}"
                f"&key={self.youtube_api_key}"
            )
            
            response = requests.get(url, timeout=10)
            
            if response.status_code != 200:
                self.log_error(f"YouTube API error: {response.status_code}")
                return self._youtube_search_fallback(query)
            
            data = response.json()
            items = data.get('items', [])
            
            if not items:
                error_msg = f"I couldn't find any videos for '{query}'. Try using different keywords!"
                return error_msg, error_msg
            
            # Create HTML version with clickable links
            html_links = [
                f"<a href='https://www.youtube.com/watch?v={item['id']['videoId']}' target='_blank'>🎬 {item['snippet']['title']}</a>"
                for item in items
            ]
            html_response = "<b>🎬 Here are some videos I found:</b><br><br>" + "<br>".join(html_links)
            
            # TTS — short and general; do NOT read titles or links aloud
            tts_response = "Here are some videos I found. Please check your screen to select one."
            
            return html_response, tts_response
            
        except Exception as e:
            self.log_error("YouTube API search failed", e)
            return self._youtube_search_fallback(query)
    
    def _youtube_search_fallback(self, query: str) -> tuple[str, str]:
        """Fallback search using youtube-search library"""
        if not YOUTUBE_SEARCH_AVAILABLE:
            error_msg = ("I'd love to help you find videos, but the YouTube search feature isn't available right now. "
                        "Please try asking me other questions!")
            return error_msg, error_msg
        
        try:
            self.log_info(f"Performing fallback YouTube search for: {query}")
            
            # Perform the search using YoutubeSearch (limit to 4 results)
            results = YoutubeSearch(query, max_results=4).to_dict()
            
            if not results:
                error_msg = f"I couldn't find any videos for '{query}'. Try using different keywords!"
                return error_msg, error_msg
            
            # Create HTML version with clickable links
            html_links = []
            video_titles = []
            
            for video in results:
                title = video.get('title', 'Unknown Title')
                url_suffix = video.get('url_suffix', '')
                if url_suffix:
                    link = f"https://www.youtube.com{url_suffix}"
                    html_links.append(f"<a href='{link}' target='_blank'>🎬 {title}</a>")
                    video_titles.append(title)
            
            if html_links:
                html_response = "<b>🎬 Here are some videos I found:</b><br><br>" + "<br>".join(html_links)
                # TTS — short and general; do NOT read titles or links aloud
                tts_response = "Here are some videos I found. Please check your screen to select one."
                return html_response, tts_response
            else:
                error_msg = f"I couldn't find any videos for '{query}'. Try using different keywords!"
                return error_msg, error_msg
            
        except Exception as e:
            self.log_error("YouTube search failed", e)
            error_msg = ("I'm having trouble searching for videos right now. "
                        "Please try again later or ask me something else!")
            return error_msg, error_msg
    
    def _handle_regular_query(self, state: ConversationState) -> ConversationState:
        """Handle regular non-entertainment queries with OpenAI"""
        try:
            # Get language name for prompt
            language_name = self.language_names.get(state.detected_language, 'English')
            
            # Build conversation messages
            messages = self._build_conversation_messages(state, language_name)
            
            # Call OpenAI API
            response = self._call_openai(messages)
            
            if not response:
                return self.update_state(state, {
                    "error_info": {"step": "general_conversation", "message": "Failed to generate response"}
                })
            
            self.log_info(f"Generated response: {response[:100]}...")
            
            # Update conversation history
            updated_history = self._update_conversation_history(
                state.conversation_history, 
                state.user_input, 
                response
            )
            
            updates = {
                "gemma_response": response,  # Using same field for consistency
                "tts_response": response,    # For regular responses, HTML and TTS are the same
                "conversation_history": updated_history,
                "agent_outputs": {**state.agent_outputs, "general_agent": {
                    "response_generated": True,
                    "response_type": "openai_chat",
                    "response_length": len(response),
                    "language_context": language_name,
                    "model_used": self.model
                }}
            }
            
            self.log_info("General response generation completed successfully")
            return self.update_state(state, updates)
            
        except Exception as e:
            self.log_error("Regular query processing failed", e)
            return self.update_state(state, {
                "error_info": {"step": "general_conversation", "message": str(e)}
            })
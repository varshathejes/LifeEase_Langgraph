"""
General Agent — handles non-medical queries via OpenAI GPT and YouTube search.
"""
import os
import re
import requests
import openai
from typing import List, Dict, Optional
from urllib.parse import quote
from agents.base_agent import BaseAgent
from agents.state import ConversationState

try:
    from youtube_search import YoutubeSearch
    YOUTUBE_SEARCH_AVAILABLE = True
except ImportError:
    YOUTUBE_SEARCH_AVAILABLE = False


class GeneralAgent(BaseAgent):
    def __init__(self, openai_api_key: str, model: str = "gpt-3.5-turbo"):
        super().__init__("general_agent")
        self.client = openai.OpenAI(api_key=openai_api_key)
        self.model = model
        self.youtube_api_key = os.getenv("YOUTUBE_API_KEY")

        self.entertainment_keywords = [
            'song', 'music', 'movie', 'film', 'video', 'watch', 'play', 'listen',
            'singer', 'actor', 'actress', 'show', 'series', 'cinema', 'bollywood',
            'hollywood', 'kollywood', 'tollywood', 'album', 'track', 'melody',
            'tune', 'dance', 'comedy', 'drama', 'action', 'romance', 'thriller',
            'documentary', 'trailer', 'scene', 'clip', 'performance', 'concert',
            'live', 'cover', 'remix', 'mashup', 'playlist', 'channel',
        ]
        self.blocked_keywords = [
            'xxx', 'porn', 'sex', 'nude', 'naked', 'adult', 'explicit', 'nsfw',
            'erotic', 'seductive', 'sensual', 'hot scenes', 'love making', 'steamy',
            'gore', 'killing', 'murder', 'suicide', 'drugs', 'gambling', 'casino',
            'hate', 'racist', 'discrimination', 'offensive', 'vulgar', 'abuse',
        ]

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def run(self, state: ConversationState) -> ConversationState:
        try:
            query = state.english_text or state.user_input

            if self._is_entertainment_request(query):
                if self._is_blocked_content(query):
                    msg = (
                        "I'm sorry, I can't search for that content. "
                        "Please try something family-friendly!"
                    )
                    return self.update_state(state, {
                        "gemma_response": msg, "tts_response": msg,
                        "agent_outputs": {**state.agent_outputs, "general_agent": {
                            "response_type": "blocked"
                        }}
                    })
                html, tts = self._youtube_search(query, state)
                return self.update_state(state, {
                    "gemma_response": html, "tts_response": tts,
                    "agent_outputs": {**state.agent_outputs, "general_agent": {
                        "response_type": "youtube_search"
                    }}
                })

            return self._handle_chat(state)

        except Exception as e:
            self.log_error("General agent failed", e)
            return self.update_state(state, {
                "error_info": {"step": "general_conversation", "message": str(e)}
            })

    # ------------------------------------------------------------------
    # YouTube search
    # ------------------------------------------------------------------

    def _youtube_search(self, query: str, state: ConversationState) -> tuple:
        """Search YouTube, substituting music preferences for generic requests."""
        query = query.strip().lower()

        if self._is_generic_music_request(query) and state.elder_profile:
            prefs = state.elder_profile.get("music_preferences", "")
            if prefs and prefs.strip():
                self.log_info(f"Using music preferences: {prefs}")
                query = prefs

        self.log_info(f"YouTube search: '{query}'")

        if self.youtube_api_key:
            return self._youtube_api_search(query)
        if YOUTUBE_SEARCH_AVAILABLE:
            return self._youtube_library_search(query)

        msg = "YouTube search is unavailable right now. Please try again later."
        return msg, msg

    def _youtube_api_search(self, query: str) -> tuple:
        try:
            url = (
                "https://www.googleapis.com/youtube/v3/search"
                f"?part=snippet&type=video&maxResults=4&q={quote(query)}"
                f"&key={self.youtube_api_key}"
            )
            r = requests.get(url, timeout=10)
            if r.status_code != 200:
                return self._youtube_library_search(query)
            items = r.json().get("items", [])
            if not items:
                msg = f"No videos found for '{query}'."
                return msg, msg
            links = [
                f"<a href='https://www.youtube.com/watch?v={i['id']['videoId']}' target='_blank'>"
                f"🎬 {i['snippet']['title']}</a>"
                for i in items
            ]
            html = "<b>🎬 Here are some videos I found:</b><br><br>" + "<br>".join(links)
            tts = "Here are some videos I found. Please check your screen to select one."
            return html, tts
        except Exception as e:
            self.log_error("YouTube API search failed", e)
            return self._youtube_library_search(query)

    def _youtube_library_search(self, query: str) -> tuple:
        if not YOUTUBE_SEARCH_AVAILABLE:
            msg = "YouTube search is unavailable right now."
            return msg, msg
        try:
            results = YoutubeSearch(query, max_results=4).to_dict()
            if not results:
                msg = f"No videos found for '{query}'."
                return msg, msg
            links = [
                f"<a href='https://www.youtube.com{v['url_suffix']}' target='_blank'>🎬 {v['title']}</a>"
                for v in results if v.get("url_suffix")
            ]
            if not links:
                msg = f"No videos found for '{query}'."
                return msg, msg
            html = "<b>🎬 Here are some videos I found:</b><br><br>" + "<br>".join(links)
            tts = "Here are some videos I found. Please check your screen to select one."
            return html, tts
        except Exception as e:
            self.log_error("YouTube library search failed", e)
            msg = "I'm having trouble searching for videos right now."
            return msg, msg

    # ------------------------------------------------------------------
    # OpenAI chat
    # ------------------------------------------------------------------

    def _handle_chat(self, state: ConversationState) -> ConversationState:
        messages = self._build_messages(state)
        response = self._call_openai(messages)
        if not response:
            return self.update_state(state, {
                "error_info": {"step": "general_conversation", "message": "No response from OpenAI"}
            })
        self.log_info(f"Chat response: {response[:80]}...")
        return self.update_state(state, {
            "gemma_response": response,
            "tts_response": response,
            "agent_outputs": {**state.agent_outputs, "general_agent": {
                "response_type": "openai_chat", "model": self.model
            }}
        })

    def _build_messages(self, state: ConversationState) -> List[Dict[str, str]]:
        system = (
            "You are a helpful, warm assistant for elderly users. "
            "Respond only in English. Keep answers concise (2-4 sentences). "
            "Do not diagnose or prescribe medicines. "
            "Always consider conversation history for follow-up questions."
        )
        if state.elder_profile:
            p = state.elder_profile
            name = p.get("name", "")
            if name:
                system += (
                    f"\n\nYou are speaking with {name}, age {p.get('age', 'unknown')}, "
                    f"from {p.get('address', 'unknown location')}. "
                    "Use their name naturally. Be warm and personalized."
                )
        msgs = [{"role": "system", "content": system}]
        for m in state.conversation_history[-6:]:
            msgs.append({"role": m["role"] if m["role"] in ("user", "assistant") else "user",
                         "content": m["content"]})
        msgs.append({"role": "user", "content": state.english_text or state.user_input})
        return msgs

    def _call_openai(self, messages: List[Dict]) -> Optional[str]:
        try:
            r = self.client.chat.completions.create(
                model=self.model, messages=messages,
                temperature=0.7, max_tokens=500
            )
            return (r.choices[0].message.content or "").strip() or None
        except Exception as e:
            self.log_error("OpenAI call failed", e)
            return None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _is_generic_music_request(self, text: str) -> bool:
        text = re.sub(r"[^\w\s]", "", text.lower().strip())
        music_words = {"song", "songs", "music", "video", "videos", "any", "favourite"}
        filler = {
            "play", "some", "me", "my", "for", "please", "can", "you", "could",
            "would", "something", "anything", "the", "a", "an", "to", "put",
            "on", "show", "find", "listen",
        }
        core = [w for w in text.split() if w not in filler]
        return len(core) == 0 or all(w in music_words for w in core)

    def _is_entertainment_request(self, text: str) -> bool:
        t = text.lower()
        if any(k in t for k in self.entertainment_keywords):
            return True
        phrases = ['play', 'show me', 'find', 'search for', 'i want to watch',
                   'i want to listen', 'put on', 'can you play']
        return any(p in t for p in phrases) and any(
            w in t for w in ['song', 'music', 'movie', 'video']
        )

    def _is_blocked_content(self, text: str) -> bool:
        t = text.lower()
        return any(k in t for k in self.blocked_keywords)

"""
Weather Agent
-------------
What it is:
This agent handles all user queries related to the weather.
1. It looks at the user's stored address in `elder_profile`.
2. It uses Mapbox to convert the address into exact GPS coordinates (lat, lon).
3. It calls the Open-Meteo API to get real-time current weather or forecast data.
4. It returns structured temperature, wind, and rainfall data back to the Orchestrator.
"""
import logging
import requests
import os
from datetime import datetime, timedelta
from typing import Dict, Any, Tuple, Optional
from urllib.parse import quote
from graph.state import ConversationState, AgentResult
from agents.base_agent import BaseAgent


def extract_date_from_text(text: str):
    """Extract the target forecast date from user query text."""
    today = datetime.utcnow().date()

    if "day after tomorrow" in text:
        return today + timedelta(days=2)

    if "tomorrow" in text:
        return today + timedelta(days=1)

    return today


class WeatherAgent(BaseAgent):
    """Agent for handling weather information requests with date-aware forecasting"""

    def __init__(self):
        super().__init__("weather_agent")
        self.logger = logging.getLogger("weather_agent")
        self.mapbox_api_key = os.getenv("MAPBOX_API_KEY")

        if not self.mapbox_api_key:
            self.logger.warning("MAPBOX_API_KEY not found in environment variables")

    def process(self, state: ConversationState) -> ConversationState:
        """Process weather request with date-aware forecasting"""
        try:
            self.logger.info("Processing weather request")

            # ── Debug header ──────────────────────────────────────────────────
            print(f"\n{'='*60}")
            print(f"🌤 WEATHER AGENT DEBUG")
            print(f"{'='*60}")
            print(f"Elder profile exists: {state.elder_profile is not None}")

            if state.elder_profile:
                print(f"Elder profile keys: {list(state.elder_profile.keys())}")
                print(f"Elder name: {state.elder_profile.get('name', 'N/A')}")
                print(f"Address: {state.elder_profile.get('address', 'N/A')}")
                print(f"Address area: {state.elder_profile.get('address_area', 'N/A')}")
            print(f"{'='*60}\n")

            # ── Get location from elder profile ───────────────────────────────
            address_area = None
            if state.elder_profile:
                address_area = state.elder_profile.get("address_area")

            if not address_area:
                error_msg = (
                    "I couldn't find your location information. "
                    "Please update your profile with your address."
                )
                print(f"❌ Weather Agent Error: {error_msg}")
                state.final_response = error_msg
                state.tts_response = state.final_response
                return state

            print(f"✅ Using address_area from profile: {address_area}")
            self.logger.info(f"Using address_area from profile: {address_area}")

            # ── Step 1: Geocode address → lat/lon ─────────────────────────────
            lat, lon, place_name = self._geocode_address(address_area)

            if not lat or not lon:
                state.final_response = (
                    f"I couldn't find the location '{address_area}' on the map. "
                    "Please check your address."
                )
                state.tts_response = state.final_response
                return state

            self.logger.info(f"Geocoded to: {place_name} ({lat}, {lon})")

            # ── Step 2: Determine target date from user query ─────────────────
            user_text = (state.english_text or state.user_input or "").lower()
            target_date = extract_date_from_text(user_text)
            today = datetime.utcnow().date()

            print(f"📅 Target date: {target_date}  (today: {today})")

            # ── Step 3: Fetch weather from Open-Meteo ─────────────────────────
            data = self._fetch_open_meteo(lat, lon)

            if not data:
                state.final_response = "Weather service is not responding. Please try again later."
                state.tts_response = state.final_response
                return state

            # ── Step 4: Build response ────────────────────────────────────────
            if target_date == today:
                response_html, response_tts = self._format_current(data, place_name)
            else:
                response_html, response_tts = self._format_forecast(
                    data, place_name, target_date
                )

            if response_html is None:
                state.final_response = (
                    f"Forecast data for {target_date} is not available yet. "
                    "Please try again later."
                )
                state.tts_response = state.final_response
                return state

            # ── Commit to state ───────────────────────────────────────────────
            state.gemma_response = response_html
            state.final_response = response_html
            state.tts_response = response_tts

            print(f"✅ Weather response set: {response_html[:120]}...")

            state.agent_outputs["weather_agent"] = {
                "target_date": str(target_date),
                "location": {
                    "lat": lat,
                    "lon": lon,
                    "place_name": place_name,
                    "address_area": address_area,
                },
            }

            self.logger.info(f"Weather fetched for {place_name} on {target_date}")

        except Exception as e:
            self.logger.error(f"Weather agent error: {e}")
            state.final_response = "I encountered an error fetching weather information."
            state.tts_response = state.final_response

        return state

    # ── Private helpers ──────────────────────────────────────────────────────

    def _geocode_address(
        self, address: str
    ) -> Tuple[Optional[float], Optional[float], Optional[str]]:
        """Convert address to lat/lon using Mapbox Geocoding API."""
        if not self.mapbox_api_key:
            self.logger.error("Mapbox API key not configured")
            return None, None, None

        try:
            url = (
                f"https://api.mapbox.com/geocoding/v5/mapbox.places/"
                f"{quote(address)}.json"
            )
            params = {"access_token": self.mapbox_api_key, "limit": 1}
            response = requests.get(url, params=params, timeout=8)
            response.raise_for_status()
            data = response.json()

            if not data.get("features"):
                self.logger.warning(f"No geocoding results for: {address}")
                return None, None, None

            # Mapbox returns [lon, lat]
            coordinates = data["features"][0]["center"]
            lon, lat = coordinates[0], coordinates[1]
            place_name = data["features"][0]["place_name"]
            return lat, lon, place_name

        except Exception as e:
            self.logger.error(f"Geocoding failed for '{address}': {e}")
            return None, None, None

    def _fetch_open_meteo(self, lat: float, lon: float) -> Optional[Dict[str, Any]]:
        """Fetch both current and daily forecast data from Open-Meteo."""
        try:
            url = (
                "https://api.open-meteo.com/v1/forecast"
                f"?latitude={lat}&longitude={lon}"
                "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
                "&hourly=precipitation"
                "&current_weather=true"
                "&timezone=auto"
            )
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            return response.json()

        except Exception as e:
            self.logger.error(f"Failed to fetch weather: {e}")
            return None

    def _format_current(
        self, data: Dict[str, Any], city: str
    ) -> Tuple[str, str]:
        """Format today's current weather response."""
        current = data["current_weather"]
        temp = current["temperature"]
        wind = current["windspeed"]
        rain_next = data["hourly"]["precipitation"][0]

        html = (
            f"🌤 <b>Current weather in {city}:</b><br>"
            f"🌡 Temperature: {temp}°C<br>"
            f"💨 Wind speed: {wind} km/h<br>"
            f"🌧 Rainfall (next hour): {rain_next} mm"
        )
        tts = (
            f"Current weather in {city}: "
            f"Temperature is {temp} degrees Celsius. "
            f"Wind speed is {wind} kilometers per hour. "
            f"Expected rainfall in the next hour is {rain_next} millimeters."
        )
        return html, tts

    def _format_forecast(
        self, data: Dict[str, Any], city: str, target_date
    ) -> Tuple[Optional[str], Optional[str]]:
        """Format a future-day forecast response."""
        dates = data["daily"]["time"]
        date_str = str(target_date)

        if date_str not in dates:
            return None, None

        idx = dates.index(date_str)
        max_temp = data["daily"]["temperature_2m_max"][idx]
        min_temp = data["daily"]["temperature_2m_min"][idx]
        rain = data["daily"]["precipitation_sum"][idx]

        html = (
            f"📅 <b>Weather forecast for {city} on {target_date}:</b><br>"
            f"🌡 Max temp: {max_temp}°C<br>"
            f"🌡 Min temp: {min_temp}°C<br>"
            f"🌧 Expected rainfall: {rain} mm"
        )
        tts = (
            f"Weather forecast for {city} on {target_date}: "
            f"Maximum temperature {max_temp} degrees, minimum {min_temp} degrees Celsius. "
            f"Expected rainfall is {rain} millimeters."
        )
        return html, tts

"""
Weather Agent — fetches current weather or forecast for the elder's location.
"""
import logging
import requests
import os
from datetime import datetime, timedelta
from typing import Dict, Any, Tuple, Optional
from urllib.parse import quote
from agents.state import ConversationState
from agents.base_agent import BaseAgent


def extract_date_from_text(text: str):
    today = datetime.utcnow().date()
    if "day after tomorrow" in text:
        return today + timedelta(days=2)
    if "tomorrow" in text:
        return today + timedelta(days=1)
    return today


class WeatherAgent(BaseAgent):
    def __init__(self):
        super().__init__("weather_agent")
        self.mapbox_api_key = os.getenv("MAPBOX_API_KEY")
        if not self.mapbox_api_key:
            self.log_info("MAPBOX_API_KEY not set — geocoding unavailable")

    def run(self, state: ConversationState) -> ConversationState:
        try:
            address_area = (state.elder_profile or {}).get("address_area")
            if not address_area:
                msg = "I couldn't find your location. Please update your profile with your address."
                state.final_response = msg
                state.tts_response = msg
                return state

            self.log_info(f"Fetching weather for: {address_area}")
            lat, lon, place_name = self._geocode_address(address_area)
            if not lat or not lon:
                msg = f"I couldn't find '{address_area}' on the map. Please check your address."
                state.final_response = msg
                state.tts_response = msg
                return state

            user_text = (state.english_text or state.user_input or "").lower()
            target_date = extract_date_from_text(user_text)
            today = datetime.utcnow().date()

            data = self._fetch_open_meteo(lat, lon)
            if not data:
                msg = "Weather service is not responding. Please try again later."
                state.final_response = msg
                state.tts_response = msg
                return state

            if target_date == today:
                html, tts = self._format_current(data, place_name)
            else:
                html, tts = self._format_forecast(data, place_name, target_date)

            if html is None:
                msg = f"Forecast for {target_date} is not available yet. Please try again later."
                state.final_response = msg
                state.tts_response = msg
                return state

            state.gemma_response = html
            state.final_response = html
            state.tts_response = tts
            state.agent_outputs["weather_agent"] = {
                "target_date": str(target_date),
                "location": {"lat": lat, "lon": lon, "place_name": place_name},
            }
            self.log_info(f"Weather fetched for {place_name} on {target_date}")

        except Exception as e:
            self.log_error("Weather agent error", e)
            state.final_response = "I encountered an error fetching weather information."
            state.tts_response = state.final_response

        return state

    def _geocode_address(self, address: str) -> Tuple[Optional[float], Optional[float], Optional[str]]:
        if not self.mapbox_api_key:
            return None, None, None
        try:
            url = f"https://api.mapbox.com/geocoding/v5/mapbox.places/{quote(address)}.json"
            r = requests.get(url, params={"access_token": self.mapbox_api_key, "limit": 1}, timeout=8)
            r.raise_for_status()
            features = r.json().get("features")
            if not features:
                return None, None, None
            lon, lat = features[0]["center"]
            return lat, lon, features[0]["place_name"]
        except Exception as e:
            self.log_error(f"Geocoding failed for '{address}'", e)
            return None, None, None

    def _fetch_open_meteo(self, lat: float, lon: float) -> Optional[Dict[str, Any]]:
        try:
            url = (
                f"https://api.open-meteo.com/v1/forecast"
                f"?latitude={lat}&longitude={lon}"
                "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
                "&hourly=precipitation&current_weather=true&timezone=auto"
            )
            r = requests.get(url, timeout=10)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            self.log_error("Open-Meteo fetch failed", e)
            return None

    def _format_current(self, data: Dict, city: str) -> Tuple[str, str]:
        c = data["current_weather"]
        temp, wind = c["temperature"], c["windspeed"]
        rain = data["hourly"]["precipitation"][0]
        html = (
            f"🌤 <b>Current weather in {city}:</b><br>"
            f"🌡 Temperature: {temp}°C<br>"
            f"💨 Wind speed: {wind} km/h<br>"
            f"🌧 Rainfall (next hour): {rain} mm"
        )
        tts = (
            f"Current weather in {city}: {temp} degrees Celsius, "
            f"wind {wind} km/h, rainfall {rain} mm expected next hour."
        )
        return html, tts

    def _format_forecast(self, data: Dict, city: str, target_date) -> Tuple[Optional[str], Optional[str]]:
        dates = data["daily"]["time"]
        date_str = str(target_date)
        if date_str not in dates:
            return None, None
        idx = dates.index(date_str)
        hi = data["daily"]["temperature_2m_max"][idx]
        lo = data["daily"]["temperature_2m_min"][idx]
        rain = data["daily"]["precipitation_sum"][idx]
        html = (
            f"📅 <b>Forecast for {city} on {target_date}:</b><br>"
            f"🌡 High: {hi}°C  Low: {lo}°C<br>"
            f"🌧 Expected rainfall: {rain} mm"
        )
        tts = f"Forecast for {city} on {target_date}: high {hi}, low {lo} degrees, rainfall {rain} mm."
        return html, tts

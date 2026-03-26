"""
Transport Agent
---------------
What it is:
This agent handles cab booking and ride arrangements (Uber, Ola, Rapido).
1. It validates the destination from the user's request.
2. It fetches the user's current GPS location.
3. It simulates calling external ride-hailing APIs.
4. It returns formatted travel info (driver name, ETA, OTP) to the Orchestrator.
"""
import os
import requests
from typing import Dict, Any, Optional, Tuple
from dotenv import load_dotenv
from agents.base_agent import BaseAgent
from graph.state import ConversationState

# Load environment variables
load_dotenv()


class TransportAgent(BaseAgent):
    """Agent responsible for handling transport/cab booking requests"""
    
    def __init__(self, mapbox_api_key: str = None):
        super().__init__("transport_agent")
        self.mapbox_api_key = mapbox_api_key or os.getenv("MAPBOX_API_KEY")
        
        if not self.mapbox_api_key:
            self.log_info("MAPBOX_API_KEY not found - transport features will be limited")
        
        self.timeout = 8
        
        # Transport-related keywords
        self.transport_keywords = {
            # Booking keywords
            'cab', 'taxi', 'ride', 'uber', 'ola', 'rapido', 'namma', 'nammayatri',
            'book', 'booking', 'call', 'get', 'need', 'want',
            
            # Action keywords
            'pick', 'pickup', 'drop', 'dropoff', 'take me', 'go to', 'going to',
            'travel', 'transport', 'vehicle', 'car', 'auto', 'rickshaw',
            
            # Hindi/Indian terms
            'gaadi', 'sawari', 'book karo', 'bulao', 'mangao',
            
            # Destination related
            'hospital', 'clinic', 'doctor', 'pharmacy', 'medical store',
            'airport', 'station', 'market', 'mall', 'temple', 'church', 'mosque'
        }
    
    def process(self, state: ConversationState) -> ConversationState:
        """Process transport booking requests"""
        
        try:
            self.log_info("Processing transport booking request")
            
            # Get the English text for processing
            query_text = state.english_text or state.user_input
            
            # Extract destination from query
            destination = self._extract_destination(query_text)
            
            # Get elder profile for location data
            elder_profile = state.elder_profile or {}
            
            # Get pickup location from elder profile or use default
            from_lat, from_lng = self._get_pickup_location(elder_profile)
            
            # Only geocode if destination exists
            if destination:
                # Geocode destination and get weather
                dest_lat, dest_lng, geocoded_destination = self._geocode_destination(destination)
                
                # Get weather at pickup location
                weather = self._get_weather(from_lat, from_lng)
                
                # Generate deep links with coordinates
                transport_links = self._generate_transport_links(
                    from_lat, from_lng, 
                    dest_lat, dest_lng, 
                    geocoded_destination or destination
                )
            else:
                # No destination - use generic links without coordinates
                dest_lat, dest_lng, geocoded_destination = None, None, None
                weather = self._get_weather(from_lat, from_lng)
                transport_links = self._generate_transport_links(
                    from_lat, from_lng, 
                    None, None, 
                    None
                )
            
            # Generate response with transport links
            html_response, tts_response = self._format_transport_response(
                transport_links, 
                geocoded_destination,
                weather
            )
            
            updates = {
                "gemma_response": html_response,
                "tts_response": tts_response,
                "agent_outputs": {**state.agent_outputs, "transport_agent": {
                    "transport_booked": True,
                    "destination": geocoded_destination,
                    "pickup_location": {"lat": from_lat, "lng": from_lng},
                    "dropoff_location": {"lat": dest_lat, "lng": dest_lng} if dest_lat and dest_lng else None,
                    "services_available": list(transport_links.keys()),
                    "weather": weather
                }}
            }
            
            self.log_info("Transport booking processed successfully")
            return self.update_state(state, updates)
            
        except Exception as e:
            self.log_error("Transport booking failed", e)
            
            fallback_response = "I'm sorry, I couldn't book a cab right now. Please try again later or use your ride app directly."
            
            updates = {
                "gemma_response": fallback_response,
                "tts_response": fallback_response,
                "error_info": {"step": "transport", "message": str(e)},
                "agent_outputs": {**state.agent_outputs, "transport_agent": {
                    "transport_booked": False,
                    "error": str(e)
                }}
            }
            
            return self.update_state(state, updates)
    
    def is_transport_request(self, text: str) -> bool:
        """Check if the text is a transport/cab booking request - strict matching"""
        text_lower = text.lower()
        
        # Strict transport phrases that clearly indicate booking intent
        transport_phrases = [
            'book a cab', 'book cab', 'call a cab', 'call cab', 'get a cab', 'get cab',
            'book a ride', 'book ride', 'need a ride', 'want a ride',
            'book uber', 'call uber', 'book ola', 'call ola',
            'book rapido', 'book auto', 'book taxi', 'call taxi',
            'cab book', 'taxi book', 'ride book', 'auto book',
            'gaadi bulao', 'cab chahiye', 'taxi chahiye', 'auto chahiye',
            'book a auto', 'call auto', 'get auto', 'arrange auto',
            'arrange cab', 'arrange taxi', 'arrange ride', 'arrange transport'
        ]
        
        # Check for explicit transport booking phrases
        for phrase in transport_phrases:
            if phrase in text_lower:
                return True
        
        # Check for "go to" or "take me to" combined with transport words
        if ('go to' in text_lower or 'take me to' in text_lower) and \
           any(word in text_lower for word in ['cab', 'taxi', 'auto', 'uber', 'ola', 'rapido']):
            return True
        
        return False
    
    def _extract_destination(self, text: str) -> Optional[str]:
        """Extract destination from the query text - returns None if no destination found"""
        text_lower = text.lower()
        
        # Common patterns for destination extraction
        destination_patterns = [
            'take me to ', 'go to ', 'going to ', 'travel to ',
            'drop me at ', 'drop at ', 'destination ', 'to '
        ]
        
        # Stop words that indicate end of destination
        stop_phrases = [
            ', can you', ', could you', ', please', ', book', ', call', 
            ', get', ', i need', ', i want', '?', ',', 'cab', 'taxi', 
            'ride', 'auto', 'uber', 'ola', 'rapido'
        ]
        
        for pattern in destination_patterns:
            if pattern in text_lower:
                # Extract text after the pattern
                parts = text_lower.split(pattern, 1)
                if len(parts) > 1:
                    destination = parts[1].strip()
                    
                    # Stop at any stop phrase or punctuation
                    for stop in stop_phrases:
                        if stop in destination:
                            destination = destination.split(stop)[0].strip()
                    
                    # Clean up any remaining common words
                    words = destination.split()
                    clean_words = []
                    for word in words:
                        # Stop if we hit booking-related words
                        if word in ['book', 'call', 'get', 'need', 'want', 'please', 'karo', 'chahiye']:
                            break
                        clean_words.append(word)
                    
                    destination = ' '.join(clean_words).strip()
                    
                    if destination and len(destination) >= 3:
                        # Capitalize first letter of each word for better display
                        return destination.title()
        
        # If no pattern found, try to extract location names
        # Look for common place types
        place_keywords = ['hospital', 'clinic', 'airport', 'station', 'market', 'mall', 
                         'temple', 'church', 'mosque', 'park', 'school', 'college']
        
        for keyword in place_keywords:
            if keyword in text_lower:
                # Extract surrounding context
                words = text_lower.split()
                for i, word in enumerate(words):
                    if keyword in word:
                        # Get 2-3 words around the keyword
                        start = max(0, i - 1)
                        end = min(len(words), i + 2)
                        destination = ' '.join(words[start:end])
                        
                        # Clean up stop words
                        for stop in stop_phrases:
                            if stop in destination:
                                destination = destination.split(stop)[0].strip()
                        
                        # Capitalize for better display
                        return destination.title()
        
        # No clear destination found - return None instead of guessing
        return None
    
    def _get_pickup_location(self, elder_profile: Dict[str, Any]) -> tuple:
        """Get pickup location from elder profile - Chennai as default"""
        
        # Try to get location from elder profile
        if elder_profile:
            # Check if profile has coordinates
            location = elder_profile.get("location", {})
            if isinstance(location, dict):
                lat = location.get("latitude") or location.get("lat")
                lng = location.get("longitude") or location.get("lng")
                
                if lat and lng:
                    return float(lat), float(lng)
            
            # Try to geocode address if available
            address = elder_profile.get("address", "")
            if address and self.mapbox_api_key:
                try:
                    response = requests.get(
                        f"https://api.mapbox.com/geocoding/v5/mapbox.places/{address}.json",
                        params={
                            "access_token": self.mapbox_api_key,
                            "limit": 1,
                            "country": "in"
                        },
                        timeout=self.timeout
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        features = data.get("features", [])
                        if features:
                            coords = features[0]["center"]
                            return coords[1], coords[0]  # lat, lng
                except Exception:
                    pass
        
        # Default to Chennai (elder's location)
        return 13.0827, 80.2707
    
    def _extract_clean_destination_name(self, place_name: str, original_query: str) -> str:
        """Extract a clean, simple destination name from Mapbox place_name"""
        
        # Mapbox returns format like: "Place Name, City, State, Country"
        # We want just the first meaningful part without numbers/postal codes
        
        if not place_name:
            return original_query
        
        # Split by comma
        parts = [p.strip() for p in place_name.split(',')]
        
        if not parts:
            return original_query
        
        # Get the first part (main location name)
        main_name = parts[0]
        
        # If it's just a number, postal code, or too short, skip to next part
        if main_name.isdigit() or len(main_name) < 3 or any(char.isdigit() for char in main_name[:3]):
            if len(parts) > 1:
                main_name = parts[1]
        
        # Remove any numbers/postal codes from the name
        words = main_name.split()
        clean_words = []
        for word in words:
            # Skip words that are mostly numbers or postal codes
            if not word.isdigit() and not (len(word) == 6 and word.isdigit()):
                clean_words.append(word)
        
        if clean_words:
            main_name = ' '.join(clean_words)
        
        # If main_name is still not good (too generic or has issues), return original query
        generic_terms = ['road', 'street', 'area', 'sector', 'block']
        if not main_name or len(main_name) < 3 or main_name.lower() in generic_terms:
            # Try to use original query if it's cleaner
            if original_query and len(original_query) > 2:
                return original_query
        
        return main_name
    
    def _geocode_destination(self, destination: str) -> Tuple[float, float, str]:
        """Geocode destination using Mapbox API"""
        if not self.mapbox_api_key:
            # Return Chennai as default
            return 13.0827, 80.2707, destination
        
        try:
            response = requests.get(
                f"https://api.mapbox.com/geocoding/v5/mapbox.places/{destination}.json",
                params={
                    "access_token": self.mapbox_api_key,
                    "limit": 1,
                    "country": "in"
                },
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                data = response.json()
                features = data.get("features", [])
                
                if features:
                    coords = features[0]["center"]
                    place_name = features[0].get("place_name", destination)
                    dest_lng, dest_lat = coords[0], coords[1]
                    
                    # Extract clean destination name
                    clean_name = self._extract_clean_destination_name(place_name, destination)
                    
                    return dest_lat, dest_lng, clean_name
            
            # Return Chennai as default
            return 13.0827, 80.2707, destination
            
        except Exception as e:
            self.log_error("Geocoding error", e)
            return 13.0827, 80.2707, destination
    
    def _get_weather(self, lat: float, lng: float) -> Optional[Dict[str, Any]]:
        """Get weather at location using Mapbox Weather API"""
        if not self.mapbox_api_key:
            return None
        
        try:
            response = requests.get(
                "https://api.mapbox.com/weather/v1/forecast",
                params={
                    "access_token": self.mapbox_api_key,
                    "lat": lat,
                    "lon": lng,
                    "units": "metric"
                },
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                data = response.json()
                current = data.get("current", {})
                
                weather_info = {
                    "temperature_c": current.get("temperature"),
                    "precipitation_mm": current.get("precipitation"),
                    "weather_code": current.get("weather_code"),
                    "wind_speed_mps": current.get("wind_speed")
                }
                
                return weather_info
            
            return None
            
        except Exception as e:
            self.log_error("Weather API error", e)
            return None
    
    def _generate_transport_links(self, from_lat: float, from_lng: float, 
                                  dest_lat: Optional[float], dest_lng: Optional[float], 
                                  destination: Optional[str]) -> Dict[str, str]:
        """Generate deep links for transport services"""
        
        # If destination exists, generate links with coordinates
        if dest_lat and dest_lng and destination:
            # Uber deep link with destination
            uber_link = (
                f"https://m.uber.com/ul/?action=setPickup"
                f"&pickup[latitude]={from_lat}"
                f"&pickup[longitude]={from_lng}"
                f"&dropoff[latitude]={dest_lat}"
                f"&dropoff[longitude]={dest_lng}"
                f"&dropoff[nickname]={destination}"
            )
            
            # Ola deep link with destination
            ola_link = (
                f"https://book.olacabs.com/?"
                f"pickup_lat={from_lat}&pickup_lng={from_lng}"
                f"&drop_lat={dest_lat}&drop_lng={dest_lng}"
            )
        else:
            # Generic links without destination
            uber_link = "https://m.uber.com/"
            ola_link = "https://www.olacabs.com/"
        
        # Rapido link (always generic)
        rapido_link = "https://www.rapido.bike/"
        
        # Namma Yatri link (always generic)
        namma_link = "https://play.google.com/store/apps/details?id=in.juspay.nammayatri"
        
        return {
            "uber": uber_link,
            "ola": ola_link,
            "rapido": rapido_link,
            "namma": namma_link
        }
    
    def _format_transport_response(self, transport_links: Dict[str, str], 
                                   destination: Optional[str], 
                                   weather: Optional[Dict[str, Any]] = None) -> tuple:
        """Format transport response with HTML links and clean TTS text"""
        
        # Get weather info if available
        weather_info = ""
        if weather and weather.get("temperature_c"):
            temp = weather.get("temperature_c")
            weather_info = f" The current temperature is {temp}°C."
        
        # Check if destination has numbers/postal codes or is too generic
        has_numbers = destination and any(char.isdigit() for char in destination)
        is_generic = destination and destination.lower() in ['road', 'street', 'area', 'temple', 'hospital']
        
        # Use generic message if destination is unclear or has postal codes
        if not destination or has_numbers or is_generic:
            html_response = f"<b>🚕 I've found rides to your destination!</b><br><br>"
        else:
            html_response = f"<b>🚕 I've found rides to {destination}!</b><br><br>"
        
        # Uber
        uber_link = transport_links.get("uber", "")
        if uber_link:
            html_response += (
                "🟡 <b>Uber:</b> "
                f"<a href='{uber_link}' target='_blank'>Open Uber</a><br>"
            )
        
        # Ola
        ola_link = transport_links.get("ola", "")
        if ola_link:
            html_response += (
                "🟢 <b>Ola:</b> "
                f"<a href='{ola_link}' target='_blank'>Open Ola</a><br>"
            )
        
        # Rapido
        rapido_link = transport_links.get("rapido", "")
        if rapido_link:
            html_response += (
                f"🟠 <b>Rapido:</b> "
                f"<a href='{rapido_link}' target='_blank'>Open Rapido</a><br>"
            )
        
        # Namma Yatri
        namma_link = transport_links.get("namma", "")
        if namma_link:
            html_response += (
                f"🔵 <b>Namma Yatri:</b> "
                f"<a href='{namma_link}' target='_blank'>Open Namma Yatri</a><br>"
            )
        
        if weather_info:
            html_response += f"<br>🌤️ {weather_info}"
        
        html_response += "<br><br>Tap any link to book your ride!"
        
        # TTS version (clean text without HTML)
        if not destination or has_numbers or is_generic:
            tts_response = (
                f"I've found rides to your destination. "
                f"You can book with Uber, Ola, Rapido, or Namma Yatri. "
                f"{weather_info} "
                f"Please check your screen to select and book your ride."
            )
        else:
            tts_response = (
                f"I've found rides to {destination}. "
                f"You can book with Uber, Ola, Rapido, or Namma Yatri. "
                f"{weather_info} "
                f"Please check your screen to select and book your ride."
            )
        
        return html_response, tts_response
    
    def _get_fallback_response(self, destination: str) -> str:
        """Get fallback response when API fails"""
        return (
            f"I can help you book a cab to {destination}. "
            f"You can use these apps:\n\n"
            f"🟡 Uber - Open your Uber app\n"
            f"🟢 Ola - Open your Ola app\n"
            f"🟠 Rapido - Open your Rapido app\n"
            f"🔵 Namma Yatri - Open your Namma Yatri app\n\n"
            f"Would you like me to help with anything else?"
        )

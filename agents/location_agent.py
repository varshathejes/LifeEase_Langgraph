"""
Location Agent
--------------
What it is:
This agent handles finding nearby places (hospitals, restaurants) or telling the user where they are.
1. It uses the user's live GPS coordinates from their browser session.
2. It extracts their intent to figure out what type of place they want.
3. It simultaneously queries MapMyIndia, Foursquare, Mapbox, and Google Maps (via SerpAPI).
4. It computes the Haversine distance and returns the nearest, highly-rated spots.
5. It handles reverse geocoding if the user asks "Where am I staying?".
"""
import math
import json
import os
import logging
import requests
from functools import lru_cache
from openai import OpenAI

from agents.base_agent import BaseAgent
from agents.state import ConversationState

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# ENV
# ---------------------------------------------------------------------------
MAPMYINDIA_API_KEY = os.getenv("MAPMYINDIA_API_KEY")
FOURSQUARE_API_KEY = os.getenv("FOURSQUARE_API_KEY")
MAPBOX_API_KEY = os.getenv("MAPBOX_API_KEY")

_openai_client: OpenAI | None = None



def _get_openai_client() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        key = os.getenv("OPENAI_API_KEY")
        if not key:
            raise ValueError("OPENAI_API_KEY not set")
        _openai_client = OpenAI(api_key=key)
    return _openai_client


MAX_RESULTS = 5

# ---------------------------------------------------------------------------
# UTILITIES
# ---------------------------------------------------------------------------

def haversine(lat1, lon1, lat2, lon2) -> float:
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return 2 * R * math.asin(math.sqrt(a))


@lru_cache(maxsize=200)
def reverse_geocode(lat, lon) -> str:
    try:
        r = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "json"},
            headers={"User-Agent": "elderly-assistant"},
            timeout=4,
        )
        data = r.json()
        addr = data.get("address", {})
        road = addr.get("road")
        suburb = addr.get("suburb") or addr.get("neighbourhood")
        city = addr.get("city") or addr.get("town")
        postcode = addr.get("postcode")
        result = ", ".join([p for p in [road, suburb, city, postcode] if p])
        return result if result else f"Lat: {lat}, Lon: {lon}"
    except Exception as e:
        logger.warning("[LocationAgent] reverse_geocode failed: %s", e)
        return f"Lat: {lat}, Lon: {lon}"


# ---------------------------------------------------------------------------
# SEARCH PROVIDERS
# ---------------------------------------------------------------------------

def _mapmyindia_search(lat, lon, query) -> list:
    if not MAPMYINDIA_API_KEY:
        return []
    try:
        r = requests.get(
            "https://atlas.mapmyindia.com/api/places/textsearch/json",
            headers={"Authorization": f"Bearer {MAPMYINDIA_API_KEY}"},
            params={"query": query, "location": f"{lat},{lon}"},
            timeout=8,
        )
        results = []
        for p in r.json().get("suggestedLocations", []):
            lat2 = float(p.get("latitude") or 0)
            lon2 = float(p.get("longitude") or 0)
            if not lat2 or not lon2:
                continue
            results.append({
                "name": p["placeName"],
                "lat": lat2,
                "lon": lon2,
                "distance": haversine(lat, lon, lat2, lon2),
                "rating": 4,
            })
        logger.debug("[LocationAgent] MapMyIndia results: %d", len(results))
        return results
    except Exception as e:
        logger.warning("[LocationAgent] MapMyIndia error: %s", e)
        return []


def _foursquare_search(lat, lon, query) -> list:
    if not FOURSQUARE_API_KEY:
        return []
    try:
        r = requests.get(
            "https://api.foursquare.com/v3/places/search",
            headers={"Authorization": FOURSQUARE_API_KEY},
            params={"ll": f"{lat},{lon}", "query": query, "limit": 5},
            timeout=8,
        )
        results = []
        for p in r.json().get("results", []):
            geo = p.get("geocodes", {}).get("main", {})
            lat2 = geo.get("latitude")
            lon2 = geo.get("longitude")
            if not lat2 or not lon2:
                continue
            results.append({
                "name": p["name"],
                "lat": lat2,
                "lon": lon2,
                "distance": haversine(lat, lon, lat2, lon2),
                "rating": 4.2,
            })
        logger.debug("[LocationAgent] Foursquare results: %d", len(results))
        return results
    except Exception as e:
        logger.warning("[LocationAgent] Foursquare error: %s", e)
        return []


def _google_scraper(query, lat, lon) -> list:
    SERPAPI_KEY = os.getenv("SERPAPI_KEY")
    if not SERPAPI_KEY:
        return []
    try:
        from serpapi import GoogleSearch  # type: ignore
        params = {
            "engine": "google_maps",
            "q": query,
            "ll": f"@{lat},{lon},15z",
            "api_key": SERPAPI_KEY,
        }
        data = GoogleSearch(params).get_dict()
        results = []
        for p in data.get("local_results", []):
            gps = p.get("gps_coordinates", {})
            if not gps:
                continue
            results.append({
                "name": p.get("title"),
                "lat": gps.get("latitude"),
                "lon": gps.get("longitude"),
                "distance": haversine(lat, lon, gps["latitude"], gps["longitude"]),
                "rating": p.get("rating", 4),
                "address": p.get("address"),
                "hours": p.get("hours"),
            })
        logger.debug("[LocationAgent] Google results: %d", len(results))
        return results
    except Exception as e:
        logger.warning("[LocationAgent] SerpAPI error: %s", e)
        return []


def _mapbox_search(lat, lon, query) -> list:
    if not MAPBOX_API_KEY:
        return []
    try:
        import urllib.parse
        encoded_query = urllib.parse.quote(query)
        r = requests.get(
            f"https://api.mapbox.com/geocoding/v5/mapbox.places/{encoded_query}.json",
            params={
                "access_token": MAPBOX_API_KEY,
                "proximity": f"{lon},{lat}",
                "limit": 5
            },
            timeout=8
        )
        results = []
        for feature in r.json().get("features", []):
            center = feature.get("center", [])
            if len(center) == 2:
                lon2, lat2 = center
                results.append({
                    "name": feature.get("text", "Unknown Place"),
                    "lat": lat2,
                    "lon": lon2,
                    "distance": haversine(lat, lon, lat2, lon2),
                    "rating": 4.0,
                    "address": feature.get("place_name", "")
                })
        return results
    except Exception as e:
        logger.warning("[LocationAgent] Mapbox search failed: %s", e)
        return []


def _nominatim_search(lat, lon, query) -> list:
    try:
        r = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": query,
                "format": "json",
                "limit": 5,
                "viewbox": f"{lon-0.05},{lat+0.05},{lon+0.05},{lat-0.05}",
                "bounded": 1,
            },
            headers={"User-Agent": "elderly-assistant"},
            timeout=8,
        )
        results = []
        for p in r.json():
            lat2 = float(p.get("lat") or 0)
            lon2 = float(p.get("lon") or 0)
            if not lat2 or not lon2:
                continue
            results.append({
                "name": p.get("display_name", "Unknown").split(",")[0],
                "lat": lat2,
                "lon": lon2,
                "distance": haversine(lat, lon, lat2, lon2),
                "rating": 4.0,
            })
        return results
    except Exception as e:
        logger.warning("[LocationAgent] Nominatim search failed: %s", e)
        return []



# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

def _merge(a, b) -> list:
    seen = set()
    merged = []
    for r in a + b:
        name = r["name"].lower()
        if name not in seen:
            seen.add(name)
            merged.append(r)
    return merged


def _extract_intent(text: str) -> dict:
    try:
        res = _get_openai_client().chat.completions.create(
            model="gpt-4o-mini",
            messages=[{
                "role": "user",
                "content": (
                    f'User query: {text}\n\n'
                    'Extract:\n'
                    '- place_type (like hospital, pub, gym, spa, temple, etc.)\n'
                    '- keyword (optional like biryani, veg, etc.)\n\n'
                    'Return STRICT JSON:\n{"place_type":"...", "keyword":"..."}'
                ),
            }],
            temperature=0,
        )
        content = res.choices[0].message.content
        if content:
            return json.loads(content)
    except Exception as e:
        logger.warning("[LocationAgent] intent extraction failed: %s", e)
    return {"place_type": text, "keyword": None}


_STRICT_KEYWORDS = {
    "hospital": ["hospital", "clinic", "medical"],
    "temple": ["temple", "mandir", "shrine"],
    "hotel": ["hotel", "lodge", "stay"],
    "restaurant": ["restaurant", "cafe", "food", "eat"],
    "dentist": ["dentist", "dental"],
    "spa": ["spa", "wellness"],
    "pub": ["pub", "bar"],
    "church": ["church"],
    "gym": ["gym", "fitness"],
}


def _strict_filter(results, place) -> list:
    place = (place or "").lower()
    kws = _STRICT_KEYWORDS.get(place)
    if not kws:
        return results
    filtered = [r for r in results if any(k in r["name"].lower() for k in kws)]
    return filtered if filtered else results


# ---------------------------------------------------------------------------
# AGENT CLASS
# ---------------------------------------------------------------------------

class LocationAgent(BaseAgent):
    """
    Wraps location_node logic as a class-based agent.
    `process(state)` is inherited from BaseAgent and delegates to `run`.
    """

    def __init__(self):
        super().__init__("location_agent")

    def run(self, state: ConversationState) -> ConversationState:
        """
        Read/write `state.agent_outputs`, `state.gemma_response`, `state.final_response`, `state.tts_response`.
        """
        query = (state.english_text or state.user_input or "").lower().strip()
        profile = state.elder_profile or {}

        # GPS coordinates – prefer profile, fall back gracefully
        lat = profile.get("user_lat") or profile.get("lat")
        lon = profile.get("user_lng") or profile.get("lng") or profile.get("lon")

        if lat is None or lon is None:
            state.gemma_response = (
                "📍 I need your location to find nearby places. "
                "Please allow location access."
            )
            state.final_response = state.gemma_response
            state.agent_outputs["location_agent"] = {"error": "no_gps"}
            return state

        lat = float(lat)
        lon = float(lon)

        # --- runtime memory for follow-up handling ---
        agent_memory = state.agent_outputs.get("location_memory", {})
        prev_results = agent_memory.get("last_results", [])

        response, tts_text, new_results = _run_location_logic(
            query, lat, lon, prev_results
        )

        # store results for next turn
        state.agent_outputs["location_memory"] = {"last_results": new_results}
        state.agent_outputs["location_agent"] = {
            "response": response,
            "results": new_results,
        }
        state.gemma_response = response
        state.final_response = response
        state.tts_response = tts_text

        return state


# ---------------------------------------------------------------------------
# CORE LOGIC  (kept separate so it is easily testable)
# ---------------------------------------------------------------------------

def _run_location_logic(text: str, lat: float, lon: float, prev_results: list):
    """
    Returns (html_response, tts_text, updated_results_list)
    """

    # ── 1. "Where am I / my location" ────────────────────────────────────
    curr_location_synonyms = [
        "where am i", "my location", "current location", 
        "where i am", "where am i staying", "where i am staying", "am i lost"
    ]
    if any(s in text for s in curr_location_synonyms) or "location" in text:
        addr = reverse_geocode(lat, lon)
        link = f"https://www.google.com/maps?q={lat},{lon}"
        html = (
            f"📍 Your current location:<br>"
            f"{addr}<br><br>"
            f'<a href="{link}" target="_blank">Open in Google Maps</a>'
        )
        tts = f"Your current location is {addr}."
        return html, tts, prev_results

    # ── 2. Follow-up on a previously returned list ────────────────────────
    if prev_results:
        selected = None
        if "first" in text:
            selected = prev_results[0]
        elif "second" in text and len(prev_results) > 1:
            selected = prev_results[1]
        elif "third" in text and len(prev_results) > 2:
            selected = prev_results[2]

        if "this place" in text or "here" in text:
            addr = reverse_geocode(lat, lon)
            link = f"https://www.google.com/maps?q={lat},{lon}"
            html = (
                f"📍 You are here:<br>{addr}<br><br>"
                f'<a href="{link}" target="_blank">Open in Google Maps</a>'
            )
            tts = f"You are at {addr}."
            return html, tts, prev_results

        if selected and any(x in text for x in ["open", "close", "time", "famous", "food"]):
            if selected.get("hours"):
                link = f"https://www.google.com/maps/search/?api=1&query={selected['lat']},{selected['lon']}"
                html = (
                    f"{selected['name']} timing: {selected['hours']}<br><br>"
                    f'<a href="{link}" target="_blank">View on Google Maps</a>'
                )
                tts = f"{selected['name']} is open: {selected['hours']}."
                return html, tts, prev_results

            try:
                res = _get_openai_client().chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{
                        "role": "user",
                        "content": (
                            f"Place: {selected['name']}\n"
                            f"User question: {text}\n\n"
                            "Give helpful answer (timings, food, details). Keep short."
                        ),
                    }],
                    temperature=0.3,
                )
                answer = res.choices[0].message.content or ""
                link = f"https://www.google.com/maps/search/?api=1&query={selected['lat']},{selected['lon']}"
                html = f"{answer}<br><br><a href='{link}' target='_blank'>View on Google Maps</a>"
                tts = answer
                return html, tts, prev_results
            except Exception as e:
                logger.warning("[LocationAgent] follow-up LLM error: %s", e)

        if selected:
            link = f"https://www.google.com/maps/search/?api=1&query={selected['lat']},{selected['lon']}"
            html = (
                f"{selected['name']} — {round(selected['distance'], 2)} km<br>"
                f"⭐ {selected.get('rating', 4)}<br>"
                f'<a href="{link}" target="_blank">Open in Google Maps</a>'
            )
            tts = f"{selected['name']} is about {round(selected['distance'], 2)} kilometres away with a rating of {selected.get('rating', 4)}."
            return html, tts, prev_results

    # ── 3. New place search ───────────────────────────────────────────────
    intent = _extract_intent(text)
    place = intent.get("place_type")

    if not place:
        resp = "I couldn't understand the place type. Please try again more clearly."
        return resp, resp, []

    keyword = intent.get("keyword")

    query_map = {
        "hospital": "hospital near me emergency clinic",
        "dentist": "dentist dental clinic",
        "temple": "temple hindu temple",
        "hotel": "hotel stay lodge",
    }
    if place in query_map:
        query = query_map[place]
    elif keyword:
        query = f"{keyword} {place}"
    else:
        query = f"{place} near me"

    logger.info("[LocationAgent] searching for: %s", query)

    map_results = _mapmyindia_search(lat, lon, query)
    fs_results = [] if len(map_results) >= 3 else _foursquare_search(lat, lon, query)
    
    # Use Mapbox if the others are empty
    mapbox_results = (
        [] if len(map_results) + len(fs_results) >= 3
        else _mapbox_search(lat, lon, query)
    )

    google_results = (
        [] if len(map_results) + len(fs_results) + len(mapbox_results) >= 3
        else _google_scraper(query, lat, lon)
    )
    
    nom_results = (
        [] if len(map_results) + len(fs_results) + len(mapbox_results) + len(google_results) >= 3
        else _nominatim_search(lat, lon, query)
    )

    all_results = _merge(map_results, fs_results) + mapbox_results + google_results + nom_results

    results = _strict_filter(
        sorted(all_results, key=lambda x: x["distance"])[:MAX_RESULTS],
        place,
    )

    if not results:
        link = f"https://www.google.com/maps/search/{query}/@{lat},{lon},15z"
        html = f"No results found.<br><a href='{link}' target='_blank'>Search on Google Maps</a>"
        tts = f"Sorry, I couldn't find any {place} nearby. Please check Google Maps."
        return html, tts, []

    # Build HTML list
    html = f"Top {place}s near you:<br><br>"
    tts_parts = [f"Here are the nearest {place}s I found."]

    for r in results:
        link = f"https://www.google.com/maps/search/?api=1&query={r['lat']},{r['lon']}"
        rating = r.get("rating", 4)
        html += f"• <a href='{link}' target='_blank'>{r['name']}</a> — {round(r['distance'], 2)} km ⭐ {rating}<br>"
        tts_parts.append(f"{r['name']}, {round(r['distance'], 2)} kilometres away.")

    html += (
        "<br><br>You can also ask:<br>"
        "• opening time<br>• best food<br>• directions<br>• reviews<br><br>"
        "Do you need help with any of these?"
    )
    tts = " ".join(tts_parts)

    return html, tts, results

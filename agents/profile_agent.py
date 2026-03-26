"""
Profile Agent - Handles elder identification and profile loading
"""
import re
from agents.base_agent import BaseAgent
from graph.state import ConversationState
from data.elder_profiles import elder_profile_manager


class ProfileAgent(BaseAgent):
    """Agent responsible for identifying elders and loading their profiles"""
    
    def __init__(self):
        super().__init__("profile_agent")
    
    def process(self, state: ConversationState) -> ConversationState:
        """Identify elder and load profile if not already loaded"""
        
        try:
            # Skip if profile already loaded and elder identified
            if state.elder_context_loaded and state.elder_identified:
                self.log_info("Elder profile already loaded, skipping identification")
                return state
            
            self.log_info("Processing elder identification")
            
            # Use English text for identification (after translation)
            identification_text = state.english_text or state.user_input
            
            # Attempt to identify elder
            elder_profile = elder_profile_manager.identify_elder(
                identification_text, 
                state.session_id
            )
            
            # Debug: Log what we got
            if elder_profile:
                print(f"🔍 Profile Agent Debug:")
                print(f"   Elder identified: {elder_profile.get('name', 'Unknown')}")
                print(f"   Music preferences: '{elder_profile.get('music_preferences', 'NOT FOUND')}'")
            
            if elder_profile:
                self.log_info(f"Elder identified: {elder_profile.get('name', 'Unknown')}")
                
                # Update state with profile
                updates = {
                    "elder_profile": elder_profile,
                    "elder_context_loaded": True,
                    "elder_identified": True,
                    "agent_outputs": {**state.agent_outputs, "profile_agent": {
                        "elder_identified": True,
                        "elder_name": elder_profile.get("name"),
                        "elder_id": elder_profile.get("elder_id"),
                        "profile_loaded": True
                    }}
                }
                
                self.log_info("Elder profile loaded successfully")
                return self.update_state(state, updates)
            
            else:
                # Elder not identified, but mark as processed
                self.log_info("Elder not identified from input")
                
                updates = {
                    "elder_context_loaded": True,
                    "elder_identified": False,
                    "agent_outputs": {**state.agent_outputs, "profile_agent": {
                        "elder_identified": False,
                        "profile_loaded": False,
                        "identification_attempted": True
                    }}
                }
                
                return self.update_state(state, updates)
                
        except Exception as e:
            self.log_error("Profile processing failed", e)
            
            # Continue without profile on error
            updates = {
                "elder_context_loaded": True,
                "elder_identified": False,
                "error_info": {"step": "profile_identification", "message": str(e)},
                "agent_outputs": {**state.agent_outputs, "profile_agent": {
                    "elder_identified": False,
                    "profile_loaded": False,
                    "error": str(e)
                }}
            }
            
            return self.update_state(state, updates)
    
    def _extract_identification_clues(self, text: str) -> dict:
        """Extract potential identification clues from text"""
        clues = {
            "names": [],
            "phone_numbers": [],
            "elder_ids": []
        }
        
        # Extract potential names (Mr./Mrs. followed by name)
        name_patterns = [
            r'\b(?:mr\.?|mrs\.?|miss\.?)\s+([a-zA-Z]+)\b',
            r'\bi\s+am\s+([a-zA-Z]+)\b',
            r'\bmy\s+name\s+is\s+([a-zA-Z]+)\b',
            r'\bthis\s+is\s+([a-zA-Z]+)\b'
        ]
        
        for pattern in name_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            clues["names"].extend(matches)
        
        # Extract phone numbers
        phone_pattern = r'\+?[\d\s\-\(\)]{10,15}'
        phone_matches = re.findall(phone_pattern, text)
        clues["phone_numbers"].extend(phone_matches)
        
        # Extract elder IDs (E followed by numbers)
        elder_id_pattern = r'\bE\d+\b'
        elder_id_matches = re.findall(elder_id_pattern, text, re.IGNORECASE)
        clues["elder_ids"].extend(elder_id_matches)
        
        return clues
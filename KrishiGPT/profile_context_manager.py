"""
Farmer Profile Context Manager
Loads and manages farmer profile information including location, active crops, and preferences.
"""

import sqlite3
from datetime import datetime, date
from typing import Optional, Dict, List
import logging

logger = logging.getLogger(__name__)


class FarmerProfileManager:
    """Manages farmer profile context for location-aware AI responses."""
    
    def __init__(self, db_path: str = "checkpoints.db"):
        self.db_path = db_path
    
    def get_farmer_profile(self, user_id: str) -> Optional[Dict]:
        """
        Load complete farmer profile with location, preferences, and active crops.
        
        Args:
            user_id: Phone number or user identifier
            
        Returns:
            Dictionary with farmer profile or None if not found
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Get user basic info
            cursor.execute(
                """
                SELECT phone_number, state, district, user_language, 
                       latitude, longitude, created_at
                FROM users
                WHERE phone_number = ?
                """,
                (user_id,)
            )
            
            user_row = cursor.fetchone()
            if not user_row:
                logger.warning(f"No user found for {user_id}")
                return None
            
            phone, state, district, language, lat, lon, created_at = user_row
            
            # Get active crops
            active_crops = self._get_active_crops(cursor, user_id)
            
            # Get notification preferences
            cursor.execute(
                """
                SELECT enabled, reminder_days_before, send_on_activity_day,
                       notification_time, language
                FROM user_notification_preferences
                WHERE user_id = ?
                """,
                (user_id,)
            )
            
            pref_row = cursor.fetchone()
            notification_prefs = None
            if pref_row:
                notification_prefs = {
                    "enabled": bool(pref_row[0]),
                    "reminder_days_before": pref_row[1],
                    "send_on_activity_day": bool(pref_row[2]),
                    "notification_time": pref_row[3],
                    "language": pref_row[4]
                }
            
            # Build profile
            profile = {
                "user_id": phone,
                "location": {
                    "state": state,
                    "district": district,
                    "coordinates": {
                        "latitude": lat,
                        "longitude": lon
                    }
                },
                "language": language or "en",
                "active_crops": active_crops,
                "notification_preferences": notification_prefs,
                "profile_created_at": created_at
            }
            
            conn.close()
            return profile
            
        except Exception as e:
            logger.error(f"Error loading farmer profile: {e}", exc_info=True)
            return None
    
    def _get_active_crops(self, cursor, user_id: str) -> List[Dict]:
        """Get all active crops with their current plans."""
        cursor.execute(
            """
            SELECT uc.crop_id, uc.crop_name, uc.variety, uc.area_value, uc.area_unit,
                   uc.planting_date, uc.current_stage, uc.soil_type, uc.irrigation_type,
                   cp.plan_id, cp.expected_harvest_date
            FROM user_crops uc
            LEFT JOIN crop_plans cp ON uc.crop_id = cp.crop_id_ref
            WHERE uc.user_id = ? AND uc.status = 'active'
            AND (cp.plan_status = 'active' OR cp.plan_status IS NULL)
            ORDER BY uc.planting_date DESC
            """,
            (user_id,)
        )
        
        crops = []
        for row in cursor.fetchall():
            crop_id, crop_name, variety, area_val, area_unit, planting_date, \
            current_stage, soil_type, irrigation_type, plan_id, harvest_date = row
            
            # Calculate days since planting
            days_since_planting = None
            days_to_harvest = None
            
            if planting_date:
                plant_dt = datetime.strptime(planting_date, "%Y-%m-%d").date()
                days_since_planting = (date.today() - plant_dt).days
                
                if harvest_date:
                    harvest_dt = datetime.strptime(harvest_date, "%Y-%m-%d").date()
                    days_to_harvest = (harvest_dt - date.today()).days
            
            # Get current activity if plan exists
            current_activity = None
            next_activity = None
            
            if plan_id:
                cursor.execute(
                    """
                    SELECT activity_id, activity_name, planned_date, adjusted_date, status
                    FROM planned_activities
                    WHERE plan_id = ? AND status = 'in_progress'
                    ORDER BY sequence_order
                    LIMIT 1
                    """,
                    (plan_id,)
                )
                
                curr_act = cursor.fetchone()
                if curr_act:
                    current_activity = {
                        "activity_id": curr_act[0],
                        "activity_name": curr_act[1],
                        "planned_date": curr_act[3] or curr_act[2],
                        "status": curr_act[4]
                    }
                
                # Get next pending activity
                cursor.execute(
                    """
                    SELECT activity_id, activity_name, planned_date, adjusted_date
                    FROM planned_activities
                    WHERE plan_id = ? AND status = 'pending'
                    ORDER BY sequence_order
                    LIMIT 1
                    """,
                    (plan_id,)
                )
                
                next_act = cursor.fetchone()
                if next_act:
                    next_activity = {
                        "activity_id": next_act[0],
                        "activity_name": next_act[1],
                        "planned_date": next_act[3] or next_act[2]
                    }
            
            crop_info = {
                "crop_id": crop_id,
                "crop_name": crop_name,
                "variety": variety,
                "area": {
                    "value": area_val,
                    "unit": area_unit
                },
                "planting_date": planting_date,
                "current_stage": current_stage,
                "days_since_planting": days_since_planting,
                "expected_harvest_date": harvest_date,
                "days_to_harvest": days_to_harvest,
                "soil_type": soil_type,
                "irrigation_type": irrigation_type,
                "plan_id": plan_id,
                "current_activity": current_activity,
                "next_activity": next_activity
            }
            
            crops.append(crop_info)
        
        return crops
    
    def get_primary_crop(self, user_id: str) -> Optional[Dict]:
        """
        Get the most relevant active crop (most recent or in critical stage).
        
        Args:
            user_id: User identifier
            
        Returns:
            Primary crop info or None
        """
        profile = self.get_farmer_profile(user_id)
        if not profile or not profile.get("active_crops"):
            return None
        
        # Return most recent crop (first in list)
        return profile["active_crops"][0]
    
    def update_user_language(self, user_id: str, language: str) -> bool:
        """Update user's preferred language."""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute(
                "UPDATE users SET user_language = ? WHERE phone_number = ?",
                (language, user_id)
            )
            
            conn.commit()
            conn.close()
            return True
            
        except Exception as e:
            logger.error(f"Error updating language: {e}")
            return False
    
    def get_location_context(self, user_id: str) -> Optional[Dict]:
        """
        Get location-specific context for RAG filtering.
        
        Returns:
            Dictionary with location metadata for document filtering
        """
        profile = self.get_farmer_profile(user_id)
        if not profile:
            return None
        
        location = profile.get("location", {})
        primary_crop = self.get_primary_crop(user_id)
        
        return {
            "state": location.get("state"),
            "district": location.get("district"),
            "coordinates": location.get("coordinates"),
            "primary_crop": primary_crop.get("crop_name") if primary_crop else None,
            "crop_stage": primary_crop.get("current_stage") if primary_crop else None,
            "language": profile.get("language", "en")
        }


# Singleton instance
_profile_manager = None

def get_profile_manager(db_path: str = "checkpoints.db") -> FarmerProfileManager:
    """Get singleton instance of FarmerProfileManager."""
    global _profile_manager
    if _profile_manager is None:
        _profile_manager = FarmerProfileManager(db_path)
    return _profile_manager


if __name__ == "__main__":
    # Test profile loading
    manager = FarmerProfileManager()
    
    # Test with a sample user
    profile = manager.get_farmer_profile("+911234567890")
    if profile:
        print("=== Farmer Profile ===")
        print(f"Location: {profile['location']['state']}, {profile['location']['district']}")
        print(f"Language: {profile['language']}")
        print(f"\nActive Crops ({len(profile['active_crops'])}):")
        for crop in profile['active_crops']:
            print(f"  - {crop['crop_name']} ({crop['current_stage']})")
            print(f"    Days since planting: {crop['days_since_planting']}")
            if crop['current_activity']:
                print(f"    Current activity: {crop['current_activity']['activity_name']}")
    else:
        print("Profile not found")

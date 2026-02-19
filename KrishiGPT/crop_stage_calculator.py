"""
Crop Stage Calculator
Calculates current crop stage based on planting date and crop calendar.
"""

from datetime import datetime, date, timedelta
from typing import Optional, Dict, List
import logging
from crop_calendar_loader import load_crop_calendar, get_all_activities

logger = logging.getLogger(__name__)


class CropStageCalculator:
    """Calculates and tracks crop growth stages."""
    
    def __init__(self):
        pass
    
    def calculate_current_stage(
        self,
        crop_name: str,
        planting_date: str,
        current_date: Optional[str] = None
    ) -> Optional[Dict]:
        """
        Calculate the current stage of a crop based on days since planting.
        
        Args:
            crop_name: Name of the crop
            planting_date: Date when crop was planted (YYYY-MM-DD)
            current_date: Optional current date (defaults to today)
            
        Returns:
            Dictionary with current stage info or None
        """
        try:
            # Load crop calendar
            calendar = load_crop_calendar(crop_name)
            if not calendar:
                logger.error(f"No calendar found for {crop_name}")
                return None
            
            # Parse dates
            plant_dt = datetime.strptime(planting_date, "%Y-%m-%d").date()
            curr_dt = date.today()
            if current_date:
                curr_dt = datetime.strptime(current_date, "%Y-%m-%d").date()
            
            # Calculate days since planting
            days_since_planting = (curr_dt - plant_dt).days
            
            if days_since_planting < 0:
                logger.warning(f"Planting date is in the future: {planting_date}")
                return {
                    "stage_name": "Not Started",
                    "stage_id": None,
                    "days_since_planting": days_since_planting,
                    "days_in_stage": 0,
                    "stage_progress_percent": 0,
                    "is_future": True
                }
            
            # Get all activities
            activities = calendar.get("activities", [])
            if not activities:
                return None
            
            # Find current stage
            current_stage = None
            next_stage = None
            
            for i, activity in enumerate(activities):
                start_day = activity.get("start_day", 0)
                duration = activity.get("duration_days", 0)
                end_day = start_day + duration
                
                # Check if we're in this stage
                if start_day <= days_since_planting < end_day:
                    current_stage = activity
                    current_stage_index = i
                    
                    # Get next stage
                    if i + 1 < len(activities):
                        next_stage = activities[i + 1]
                    
                    break
            
            # If past all stages (crop completed)
            if current_stage is None:
                total_duration = calendar.get("total_duration_days", 0)
                if days_since_planting >= total_duration:
                    return {
                        "stage_name": "Harvesting/Completed",
                        "stage_id": activities[-1].get("activity_id"),
                        "days_since_planting": days_since_planting,
                        "days_in_stage": days_since_planting - activities[-1].get("start_day", 0),
                        "stage_progress_percent": 100,
                        "is_completed": True,
                        "expected_harvest_date": (plant_dt + timedelta(days=total_duration)).strftime("%Y-%m-%d")
                    }
            
            # Build stage info
            if current_stage:
                days_in_stage = days_since_planting - current_stage.get("start_day", 0)
                stage_duration = current_stage.get("duration_days", 1)
                stage_progress = min((days_in_stage / stage_duration) * 100, 100)
                
                stage_info = {
                    "stage_name": current_stage.get("stage_name"),
                    "stage_id": current_stage.get("activity_id"),
                    "description": current_stage.get("description", ""),
                    "days_since_planting": days_since_planting,
                    "days_in_stage": days_in_stage,
                    "stage_duration_days": stage_duration,
                    "stage_progress_percent": round(stage_progress, 2),
                    "sequence_order": current_stage.get("sequence_order"),
                    "is_critical": current_stage.get("critical", False),
                    "weather_requirements": current_stage.get("weather_requirements"),
                    "inputs_required": current_stage.get("inputs_required"),
                    "instructions": current_stage.get("instructions", []),
                    "cost_estimate_per_hectare": current_stage.get("cost_estimate_per_hectare", 0),
                    "labor_hours": current_stage.get("labor_hours", 0)
                }
                
                # Add next stage info
                if next_stage:
                    days_to_next = next_stage.get("start_day", 0) - days_since_planting
                    stage_info["next_stage"] = {
                        "stage_name": next_stage.get("stage_name"),
                        "days_until": days_to_next,
                        "expected_date": (curr_dt + timedelta(days=days_to_next)).strftime("%Y-%m-%d")
                    }
                
                # Calculate overall crop progress
                total_duration = calendar.get("total_duration_days", 1)
                stage_info["overall_crop_progress_percent"] = round(
                    (days_since_planting / total_duration) * 100, 2
                )
                
                # Expected harvest date
                harvest_date = plant_dt + timedelta(days=total_duration)
                stage_info["expected_harvest_date"] = harvest_date.strftime("%Y-%m-%d")
                stage_info["days_to_harvest"] = (harvest_date - curr_dt).days
                
                logger.info(f"Current stage for {crop_name}: {stage_info['stage_name']} "
                           f"({stage_info['stage_progress_percent']}% complete)")
                
                return stage_info
            
            return None
            
        except Exception as e:
            logger.error(f"Error calculating crop stage: {e}", exc_info=True)
            return None
    
    def get_stage_recommendations(
        self,
        crop_name: str,
        planting_date: str,
        location: Dict = None
    ) -> Dict:
        """
        Get recommendations for current stage including activities, warnings, and tips.
        
        Args:
            crop_name: Name of the crop
            planting_date: Planting date
            location: Location context (state, district)
            
        Returns:
            Dictionary with recommendations
        """
        stage_info = self.calculate_current_stage(crop_name, planting_date)
        
        if not stage_info:
            return {"recommendations": [], "warnings": []}
        
        recommendations = []
        warnings = []
        
        # Extract instructions from stage
        instructions = stage_info.get("instructions", [])
        recommendations.extend(instructions)
        
        # Check if critical stage
        if stage_info.get("is_critical"):
            warnings.append(
                f"⚠️ This is a CRITICAL stage. Pay close attention to {stage_info['stage_name']}."
            )
        
        # Weather warnings
        weather_req = stage_info.get("weather_requirements", {})
        if weather_req:
            temp_range = weather_req.get("optimal_temperature")
            if temp_range:
                recommendations.append(
                    f"🌡️ Optimal temperature: {temp_range.get('min', 'N/A')}-{temp_range.get('max', 'N/A')}°C"
                )
            
            rainfall = weather_req.get("rainfall_suitability")
            if rainfall == "avoid_heavy_rain":
                warnings.append("☔ Avoid heavy rainfall during this stage")
            elif rainfall == "requires_irrigation":
                recommendations.append("💧 Ensure adequate irrigation")
        
        # Input requirements
        inputs = stage_info.get("inputs_required", {})
        if inputs:
            if inputs.get("seeds"):
                recommendations.append(f"🌱 Seeds required: {inputs['seeds']}")
            if inputs.get("fertilizers"):
                fert = inputs['fertilizers']
                recommendations.append(
                    f"🧪 Fertilizer: NPK {fert.get('N', 0)}:{fert.get('P', 0)}:{fert.get('K', 0)}"
                )
        
        # Days until next stage
        next_stage = stage_info.get("next_stage")
        if next_stage:
            recommendations.append(
                f"📅 Next stage '{next_stage['stage_name']}' starts in {next_stage['days_until']} days "
                f"(around {next_stage['expected_date']})"
            )
        
        return {
            "stage_info": stage_info,
            "recommendations": recommendations,
            "warnings": warnings,
            "location_context": location
        }
    
    def get_upcoming_activities(
        self,
        crop_name: str,
        planting_date: str,
        days_ahead: int = 7
    ) -> List[Dict]:
        """
        Get activities coming up in next N days.
        
        Args:
            crop_name: Crop name
            planting_date: Planting date
            days_ahead: Number of days to look ahead
            
        Returns:
            List of upcoming activities
        """
        try:
            calendar = load_crop_calendar(crop_name)
            if not calendar:
                return []
            
            plant_dt = datetime.strptime(planting_date, "%Y-%m-%d").date()
            today = date.today()
            days_since_planting = (today - plant_dt).days
            
            upcoming = []
            
            for activity in calendar.get("activities", []):
                start_day = activity.get("start_day", 0)
                
                # Check if activity starts within the next N days
                if start_day > days_since_planting and start_day <= days_since_planting + days_ahead:
                    days_until = start_day - days_since_planting
                    activity_date = today + timedelta(days=days_until)
                    
                    upcoming.append({
                        "activity_name": activity.get("stage_name"),
                        "activity_id": activity.get("activity_id"),
                        "days_until": days_until,
                        "date": activity_date.strftime("%Y-%m-%d"),
                        "is_critical": activity.get("critical", False),
                        "description": activity.get("description", "")
                    })
            
            return sorted(upcoming, key=lambda x: x["days_until"])
            
        except Exception as e:
            logger.error(f"Error getting upcoming activities: {e}")
            return []


# Singleton instance
_stage_calculator = None

def get_stage_calculator() -> CropStageCalculator:
    """Get singleton instance of CropStageCalculator."""
    global _stage_calculator
    if _stage_calculator is None:
        _stage_calculator = CropStageCalculator()
    return _stage_calculator


if __name__ == "__main__":
    # Test stage calculation
    calculator = CropStageCalculator()
    
    # Test with paddy planted 30 days ago
    from datetime import date, timedelta
    planting_date = (date.today() - timedelta(days=30)).strftime("%Y-%m-%d")
    
    print("=== Crop Stage Calculator Test ===\n")
    print(f"Crop: Paddy-I (Kharif)")
    print(f"Planting Date: {planting_date}")
    print(f"Days Since Planting: 30\n")
    
    stage_info = calculator.calculate_current_stage("Paddy-I (Kharif)", planting_date)
    
    if stage_info:
        print(f"Current Stage: {stage_info['stage_name']}")
        print(f"Days in Stage: {stage_info['days_in_stage']}")
        print(f"Stage Progress: {stage_info['stage_progress_percent']}%")
        print(f"Overall Crop Progress: {stage_info['overall_crop_progress_percent']}%")
        print(f"Days to Harvest: {stage_info['days_to_harvest']}")
        
        if stage_info.get('next_stage'):
            print(f"\nNext Stage: {stage_info['next_stage']['stage_name']}")
            print(f"Starts in: {stage_info['next_stage']['days_until']} days")
        
        print("\n--- Recommendations ---")
        recs = calculator.get_stage_recommendations("Paddy-I (Kharif)", planting_date)
        for rec in recs.get('recommendations', []):
            print(f"  • {rec}")
        
        for warn in recs.get('warnings', []):
            print(f"  {warn}")
    else:
        print("Could not calculate stage")

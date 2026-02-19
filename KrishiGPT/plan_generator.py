"""
Plan Generation Service
Generates personalized crop activity plans based on user inputs and crop calendars
"""

import uuid
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from crop_calendar_loader import (
    load_crop_calendar,
    get_all_activities,
    get_crop_duration,
    get_activity_by_sequence
)

logger = logging.getLogger(__name__)


def calculate_activity_date(
    planting_date: datetime,
    start_day: int
) -> datetime:
    """
    Calculate the actual date for an activity based on planting date.
    
    Args:
        planting_date: Date when crop was planted
        start_day: Days from planting when activity should start
        
    Returns:
        Calculated date for the activity
    """
    return planting_date + timedelta(days=start_day)


def determine_activity_status(
    activity_date: datetime,
    current_stage_sequence: int,
    activity_sequence: int,
    last_activity_date: Optional[datetime] = None
) -> str:
    """
    Determine the status of an activity based on timing and current progress.
    
    Args:
        activity_date: Planned date for the activity
        current_stage_sequence: Sequence number of current stage
        activity_sequence: Sequence number of this activity
        last_activity_date: Date when last activity was completed
        
    Returns:
        Status string: 'completed', 'in_progress', 'pending', 'delayed', 'skipped'
    """
    today = datetime.now().date()
    activity_date_only = activity_date.date()
    
    # Activities before current stage are completed or delayed
    if activity_sequence < current_stage_sequence:
        if last_activity_date and activity_date_only <= last_activity_date.date():
            return "completed"
        else:
            return "delayed"
    
    # Current stage activity
    elif activity_sequence == current_stage_sequence:
        if activity_date_only <= today:
            return "in_progress"
        else:
            return "pending"
    
    # Future activities
    else:
        if activity_date_only < today:
            # This shouldn't happen if current_stage is accurate
            return "delayed"
        return "pending"


def generate_crop_plan(
    user_id: str,
    crop_name: str,
    area_value: float,
    area_unit: str,
    planting_date: str,  # ISO format: YYYY-MM-DD
    current_stage: str,
    last_activity_date: Optional[str] = None,  # ISO format: YYYY-MM-DD
    variety: Optional[str] = None,
    soil_type: Optional[str] = None,
    irrigation_type: Optional[str] = None
) -> Optional[Dict]:
    """
    Generate a complete crop activity plan for a user.
    
    Args:
        user_id: Unique identifier for the user
        crop_name: Name of the crop (must match crop calendar)
        area_value: Area of land
        area_unit: Unit of area (hectares, acres, square_meters)
        planting_date: Date when crop was/will be planted (YYYY-MM-DD)
        current_stage: Name of current stage/activity
        last_activity_date: Date when last activity was completed (optional)
        variety: Crop variety (optional)
        soil_type: Type of soil (optional)
        irrigation_type: Type of irrigation (optional)
        
    Returns:
        Dictionary containing complete plan, or None if generation fails
    """
    try:
        # Load crop calendar
        calendar = load_crop_calendar(crop_name)
        if not calendar:
            logger.error(f"Failed to load calendar for {crop_name}")
            return None
        
        # Parse dates
        planting_dt = datetime.strptime(planting_date, "%Y-%m-%d")
        last_activity_dt = None
        if last_activity_date:
            last_activity_dt = datetime.strptime(last_activity_date, "%Y-%m-%d")
        
        # Get all activities
        activities = get_all_activities(crop_name)
        if not activities:
            logger.error(f"No activities found for {crop_name}")
            return None
        
        # Find current stage sequence
        current_stage_sequence = 1
        for activity in activities:
            if activity["stage_name"].lower() == current_stage.lower():
                current_stage_sequence = activity["sequence_order"]
                break
        
        # Generate unique IDs
        plan_id = str(uuid.uuid4())
        crop_id = f"{user_id}_{crop_name.replace(' ', '_')}_{planting_date}"
        
        # Calculate expected harvest date
        crop_duration = get_crop_duration(crop_name)
        expected_harvest_date = planting_dt + timedelta(days=crop_duration)
        
        # Generate planned activities
        planned_activities = []
        for activity in activities:
            activity_date = calculate_activity_date(
                planting_dt,
                activity["start_day"]
            )
            
            # Determine status
            status = determine_activity_status(
                activity_date,
                current_stage_sequence,
                activity["sequence_order"],
                last_activity_dt
            )
            
            # Mark completed activities
            completed_date = None
            if status == "completed" and last_activity_dt:
                completed_date = last_activity_dt.strftime("%Y-%m-%d")
            
            planned_activity = {
                "activity_id": activity["activity_id"],
                "activity_name": activity["stage_name"],
                "description": activity["description"],
                "sequence_order": activity["sequence_order"],
                "planned_date": activity_date.strftime("%Y-%m-%d"),
                "adjusted_date": None,
                "adjustment_reason": None,
                "status": status,
                "completed_date": completed_date,
                "completion_notes": None,
                "duration_days": activity["duration_days"],
                "critical": activity["critical"],
                "weather_requirements": activity["weather_requirements"],
                "inputs_required": activity["inputs_required"],
                "instructions": activity["instructions"],
                "cost_estimate_per_hectare": activity.get("cost_estimate_per_hectare", 0),
                "labor_hours": activity.get("labor_hours", 0),
                "weather_snapshot": None
            }
            
            planned_activities.append(planned_activity)
        
        # Find next pending activity
        next_activity = None
        days_remaining = None
        for activity in planned_activities:
            if activity["status"] in ["pending", "in_progress"]:
                next_activity = {
                    "activity_name": activity["activity_name"],
                    "planned_date": activity["planned_date"],
                    "sequence_order": activity["sequence_order"]
                }
                activity_date = datetime.strptime(activity["planned_date"], "%Y-%m-%d")
                days_remaining = (activity_date.date() - datetime.now().date()).days
                break
        
        # Calculate yield prediction (simple heuristic based on completion rate)
        total_activities = len(activities)
        completed_activities = sum(1 for a in planned_activities if a["status"] == "completed")
        on_time_rate = completed_activities / current_stage_sequence if current_stage_sequence > 0 else 1.0
        
        # Estimate area in hectares for cost calculation
        if area_unit == "hectares":
            area_ha = area_value
        elif area_unit == "acres":
            area_ha = area_value * 0.4047
        else:  # square_meters
            area_ha = area_value / 10000
        
        # Build complete plan
        plan = {
            "plan_id": plan_id,
            "user_id": user_id,
            "crop_id": crop_id,
            "crop_name": crop_name,
            "variety": variety,
            "area": {
                "value": area_value,
                "unit": area_unit,
                "hectares": area_ha
            },
            "planting_date": planting_date,
            "current_stage": current_stage,
            "current_stage_sequence": current_stage_sequence,
            "plan_created_at": datetime.now().isoformat(),
            "plan_status": "active",
            "planned_activities": planned_activities,
            "expected_harvest_date": expected_harvest_date.strftime("%Y-%m-%d"),
            "crop_duration_days": crop_duration,
            "next_activity": next_activity,
            "days_to_next_activity": days_remaining,
            "progress": {
                "total_activities": total_activities,
                "completed_activities": completed_activities,
                "pending_activities": total_activities - completed_activities,
                "completion_percentage": round((completed_activities / total_activities) * 100, 2),
                "on_time_rate": round(on_time_rate * 100, 2)
            },
            "yield_prediction": {
                "expected_yield": None,  # Can be calculated based on varieties
                "confidence": round(on_time_rate, 2)
            },
            "metadata": {
                "soil_type": soil_type,
                "irrigation_type": irrigation_type,
                "region": calendar.get("region", "Unknown"),
                "season": calendar.get("season", "Unknown")
            }
        }
        
        logger.info(f"Generated plan {plan_id} for {crop_name} - {total_activities} activities")
        return plan
    
    except Exception as e:
        logger.error(f"Error generating crop plan: {e}", exc_info=True)
        return None


def update_activity_status(
    plan: Dict,
    activity_id: str,
    new_status: str,
    completed_date: Optional[str] = None,
    completion_notes: Optional[str] = None
) -> Dict:
    """
    Update the status of a specific activity in the plan.
    
    Args:
        plan: The crop plan dictionary
        activity_id: ID of the activity to update
        new_status: New status (completed, in_progress, skipped, etc.)
        completed_date: Date when activity was completed (YYYY-MM-DD)
        completion_notes: Optional notes about completion
        
    Returns:
        Updated plan dictionary
    """
    for activity in plan["planned_activities"]:
        if activity["activity_id"] == activity_id:
            activity["status"] = new_status
            if completed_date:
                activity["completed_date"] = completed_date
            if completion_notes:
                activity["completion_notes"] = completion_notes
            
            logger.info(f"Updated activity {activity_id} status to {new_status}")
            break
    
    # Recalculate progress
    total_activities = len(plan["planned_activities"])
    completed_activities = sum(
        1 for a in plan["planned_activities"] if a["status"] == "completed"
    )
    
    plan["progress"]["completed_activities"] = completed_activities
    plan["progress"]["pending_activities"] = total_activities - completed_activities
    plan["progress"]["completion_percentage"] = round(
        (completed_activities / total_activities) * 100, 2
    )
    
    # Update next activity
    next_activity = None
    days_remaining = None
    for activity in plan["planned_activities"]:
        if activity["status"] in ["pending", "in_progress"]:
            next_activity = {
                "activity_name": activity["activity_name"],
                "planned_date": activity["planned_date"],
                "sequence_order": activity["sequence_order"]
            }
            activity_date = datetime.strptime(activity["planned_date"], "%Y-%m-%d")
            days_remaining = (activity_date.date() - datetime.now().date()).days
            break
    
    plan["next_activity"] = next_activity
    plan["days_to_next_activity"] = days_remaining
    
    return plan


def reschedule_activity(
    plan: Dict,
    activity_id: str,
    new_date: str,
    reason: str
) -> Dict:
    """
    Reschedule an activity to a new date.
    
    Args:
        plan: The crop plan dictionary
        activity_id: ID of the activity to reschedule
        new_date: New date for the activity (YYYY-MM-DD)
        reason: Reason for rescheduling
        
    Returns:
        Updated plan dictionary
    """
    for activity in plan["planned_activities"]:
        if activity["activity_id"] == activity_id:
            activity["adjusted_date"] = new_date
            activity["adjustment_reason"] = reason
            
            logger.info(f"Rescheduled activity {activity_id} to {new_date}. Reason: {reason}")
            break
    
    return plan


def get_upcoming_activities(plan: Dict, days_ahead: int = 7) -> List[Dict]:
    """
    Get activities scheduled within the next N days.
    
    Args:
        plan: The crop plan dictionary
        days_ahead: Number of days to look ahead (default: 7)
        
    Returns:
        List of upcoming activities
    """
    today = datetime.now().date()
    future_date = today + timedelta(days=days_ahead)
    
    upcoming = []
    for activity in plan["planned_activities"]:
        if activity["status"] not in ["completed", "skipped"]:
            # Use adjusted date if available, otherwise planned date
            activity_date_str = activity.get("adjusted_date") or activity["planned_date"]
            activity_date = datetime.strptime(activity_date_str, "%Y-%m-%d").date()
            
            if today <= activity_date <= future_date:
                upcoming.append(activity)
    
    return upcoming


def calculate_total_cost(plan: Dict) -> Dict[str, float]:
    """
    Calculate total estimated cost for the crop plan.
    
    Args:
        plan: The crop plan dictionary
        
    Returns:
        Dictionary with cost breakdown
    """
    area_ha = plan["area"]["hectares"]
    
    total_cost = 0
    completed_cost = 0
    pending_cost = 0
    
    for activity in plan["planned_activities"]:
        activity_cost = activity.get("cost_estimate_per_hectare", 0) * area_ha
        total_cost += activity_cost
        
        if activity["status"] == "completed":
            completed_cost += activity_cost
        else:
            pending_cost += activity_cost
    
    return {
        "total_estimated_cost": round(total_cost, 2),
        "completed_cost": round(completed_cost, 2),
        "pending_cost": round(pending_cost, 2),
        "currency": "INR"
    }


# Test function
if __name__ == "__main__":
    # Test plan generation
    print("=== Testing Plan Generation ===\n")
    
    test_plan = generate_crop_plan(
        user_id="test_user_001",
        crop_name="Paddy-I (Kharif)",
        area_value=2.5,
        area_unit="hectares",
        planting_date="2026-02-01",
        current_stage="Transplanting",
        last_activity_date="2026-02-15",
        variety="Jaya",
        soil_type="Laterite",
        irrigation_type="Basin"
    )
    
    if test_plan:
        print(f"Plan ID: {test_plan['plan_id']}")
        print(f"Crop: {test_plan['crop_name']}")
        print(f"Planting Date: {test_plan['planting_date']}")
        print(f"Expected Harvest: {test_plan['expected_harvest_date']}")
        print(f"Total Activities: {test_plan['progress']['total_activities']}")
        print(f"Completed: {test_plan['progress']['completed_activities']}")
        print(f"Progress: {test_plan['progress']['completion_percentage']}%")
        
        if test_plan['next_activity']:
            print(f"\nNext Activity: {test_plan['next_activity']['activity_name']}")
            print(f"Scheduled for: {test_plan['next_activity']['planned_date']}")
            print(f"Days remaining: {test_plan['days_to_next_activity']}")
        
        cost_breakdown = calculate_total_cost(test_plan)
        print(f"\nTotal Estimated Cost: ₹{cost_breakdown['total_estimated_cost']}")
    else:
        print("Failed to generate plan")

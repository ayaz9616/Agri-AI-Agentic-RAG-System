"""
Crop Calendar Loader Module
Handles loading crop calendar data from JSON files
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# Cache for loaded crop calendars
_crop_calendar_cache: Dict[str, dict] = {}

# Define the path to crop calendars
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CROP_CALENDARS_DIR = os.path.join(SCRIPT_DIR, "documents", "crop_calendars")

# Supported crops by state/region
SUPPORTED_CROPS = {
    "Kerala": [
        "Paddy-I (Kharif)",
        "Paddy-II (Rabi)",
        "Coconut",
        "Black Pepper",
        "Banana"
    ],
    "Tamil Nadu": [
        "Paddy-I (Kharif)",
        "Paddy-II (Rabi)",
        "Coconut",
        "Banana"
    ],
    "Karnataka": [
        "Paddy-I (Kharif)",
        "Paddy-II (Rabi)",
        "Coconut",
        "Black Pepper",
        "Banana"
    ]
}

# Map crop names to JSON file names
CROP_FILE_MAPPING = {
    "Paddy-I (Kharif)": "paddy_kharif.json",
    "Paddy-II (Rabi)": "paddy_rabi.json",
    "Coconut": "coconut.json",
    "Black Pepper": "pepper.json",
    "Banana": "banana.json"
}


def load_crop_calendar(crop_name: str) -> Optional[dict]:
    """
    Load crop calendar data from JSON file.
    Results are cached for performance.
    
    Args:
        crop_name: Name of the crop (e.g., "Paddy-I (Kharif)")
        
    Returns:
        Dictionary containing crop calendar data, or None if not found
    """
    # Check cache first
    if crop_name in _crop_calendar_cache:
        logger.debug(f"Loaded {crop_name} calendar from cache")
        return _crop_calendar_cache[crop_name]
    
    # Get the file name
    file_name = CROP_FILE_MAPPING.get(crop_name)
    if not file_name:
        logger.warning(f"Crop '{crop_name}' not found in mapping")
        return None
    
    # Construct full path
    file_path = os.path.join(CROP_CALENDARS_DIR, file_name)
    
    # Check if file exists
    if not os.path.exists(file_path):
        logger.error(f"Crop calendar file not found: {file_path}")
        return None
    
    # Load JSON file
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            calendar_data = json.load(f)
        
        # Cache the data
        _crop_calendar_cache[crop_name] = calendar_data
        logger.info(f"Loaded crop calendar for {crop_name}")
        
        return calendar_data
    
    except json.JSONDecodeError as e:
        logger.error(f"Error parsing JSON for {crop_name}: {e}")
        return None
    except Exception as e:
        logger.error(f"Error loading crop calendar for {crop_name}: {e}")
        return None


def list_available_crops(state: str = "Kerala") -> List[str]:
    """
    List available crops for a given state/region.
    
    Args:
        state: State name (default: Kerala)
        
    Returns:
        List of crop names available for the state
    """
    crops = SUPPORTED_CROPS.get(state, SUPPORTED_CROPS["Kerala"])
    logger.debug(f"Available crops for {state}: {len(crops)}")
    return crops


def get_activity_by_id(crop_name: str, activity_id: str) -> Optional[dict]:
    """
    Get specific activity details from crop calendar.
    
    Args:
        crop_name: Name of the crop
        activity_id: Activity ID to retrieve
        
    Returns:
        Dictionary containing activity details, or None if not found
    """
    calendar = load_crop_calendar(crop_name)
    if not calendar:
        return None
    
    activities = calendar.get("activities", [])
    for activity in activities:
        if activity.get("activity_id") == activity_id:
            return activity
    
    logger.warning(f"Activity {activity_id} not found in {crop_name} calendar")
    return None


def get_activity_by_sequence(crop_name: str, sequence_order: int) -> Optional[dict]:
    """
    Get activity by sequence order.
    
    Args:
        crop_name: Name of the crop
        sequence_order: Sequence order number (1, 2, 3, etc.)
        
    Returns:
        Dictionary containing activity details, or None if not found
    """
    calendar = load_crop_calendar(crop_name)
    if not calendar:
        return None
    
    activities = calendar.get("activities", [])
    for activity in activities:
        if activity.get("sequence_order") == sequence_order:
            return activity
    
    logger.warning(f"Activity with sequence {sequence_order} not found in {crop_name} calendar")
    return None


def get_crop_duration(crop_name: str) -> int:
    """
    Get total crop duration in days.
    
    Args:
        crop_name: Name of the crop
        
    Returns:
        Total duration in days, or 0 if not found
    """
    calendar = load_crop_calendar(crop_name)
    if not calendar:
        return 0
    return calendar.get("total_duration_days", 0)


def get_all_activities(crop_name: str) -> List[dict]:
    """
    Get all activities for a crop.
    
    Args:
        crop_name: Name of the crop
        
    Returns:
        List of activity dictionaries
    """
    calendar = load_crop_calendar(crop_name)
    if not calendar:
        return []
    return calendar.get("activities", [])


def get_crop_season(crop_name: str) -> str:
    """
    Get the season for a crop.
    
    Args:
        crop_name: Name of the crop
        
    Returns:
        Season name (e.g., "Kharif", "Rabi", "Perennial", "Year-round")
    """
    calendar = load_crop_calendar(crop_name)
    if not calendar:
        return "Unknown"
    return calendar.get("season", "Unknown")


def validate_crop_calendar_files() -> Dict[str, bool]:
    """
    Validate that all crop calendar files exist and are parseable.
    
    Returns:
        Dictionary mapping crop names to validation status (True/False)
    """
    results = {}
    
    for crop_name, file_name in CROP_FILE_MAPPING.items():
        file_path = os.path.join(CROP_CALENDARS_DIR, file_name)
        
        if not os.path.exists(file_path):
            results[crop_name] = False
            logger.error(f"Crop calendar file missing: {file_path}")
            continue
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                json.load(f)
            results[crop_name] = True
            logger.info(f"Crop calendar validated: {crop_name}")
        except Exception as e:
            results[crop_name] = False
            logger.error(f"Crop calendar validation failed for {crop_name}: {e}")
    
    return results


def clear_cache():
    """Clear the crop calendar cache. Useful for reloading updated files."""
    global _crop_calendar_cache
    _crop_calendar_cache = {}
    logger.info("Crop calendar cache cleared")


# Validate calendars on module import
if __name__ == "__main__":
    # Run validation when module is executed directly
    print("Validating crop calendar files...")
    validation_results = validate_crop_calendar_files()
    
    print("\n=== Validation Results ===")
    for crop, status in validation_results.items():
        status_str = "✓ OK" if status else "✗ FAILED"
        print(f"{crop}: {status_str}")
    
    # Test loading
    print("\n=== Test Loading ===")
    test_crop = "Paddy-I (Kharif)"
    calendar = load_crop_calendar(test_crop)
    if calendar:
        print(f"\nLoaded: {calendar['crop_name']}")
        print(f"Region: {calendar['region']}")
        print(f"Season: {calendar['season']}")
        print(f"Duration: {calendar['total_duration_days']} days")
        print(f"Activities: {len(calendar['activities'])}")
    else:
        print(f"Failed to load {test_crop}")

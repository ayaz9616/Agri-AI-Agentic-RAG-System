"""
Weather-based Schedule Adjuster
Checks weather conditions and suggests activity rescheduling
"""

import os
import logging
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dotenv import load_dotenv
from config import KERALA_DISTRICTS

load_dotenv()
logger = logging.getLogger(__name__)

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")


def get_weather_forecast(lat: float, lon: float, days_ahead: int = 7) -> Optional[Dict]:
    """
    Fetch weather forecast from Open Weather Map API.
    
    Args:
        lat: Latitude
        lon: Longitude
        days_ahead: Number of days to forecast (default: 7)
        
    Returns:
        Dictionary containing forecast data, or None if API call fails
    """
    if not OPENWEATHER_API_KEY:
        logger.warning("OpenWeather API key not configured")
        return None
    
    url = f"https://api.openweathermap.org/data/2.5/forecast?lat={lat}&lon={lon}&appid={OPENWEATHER_API_KEY}&units=metric"
    
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        # Parse forecast into daily summaries
        daily_forecast = {}
        for forecast in data['list']:
            forecast_dt = datetime.fromtimestamp(forecast['dt'])
            date_key = forecast_dt.date()
            
            if date_key not in daily_forecast:
                daily_forecast[date_key] = {
                    "temp_max": -999,
                    "temp_min": 999,
                    "humidity_avg": [],
                    "rainfall_mm": 0,
                    "conditions": []
                }
            
            temp = forecast['main']['temp']
            daily_forecast[date_key]["temp_max"] = max(
                daily_forecast[date_key]["temp_max"], temp
            )
            daily_forecast[date_key]["temp_min"] = min(
                daily_forecast[date_key]["temp_min"], temp
            )
            daily_forecast[date_key]["humidity_avg"].append(forecast['main']['humidity'])
            
            # Calculate rainfall
            if 'rain' in forecast and '3h' in forecast['rain']:
                daily_forecast[date_key]["rainfall_mm"] += forecast['rain']['3h']
            
            # Collect weather conditions
            condition = forecast['weather'][0]['main']
            if condition not in daily_forecast[date_key]["conditions"]:
                daily_forecast[date_key]["conditions"].append(condition)
        
        # Average humidity
        for date_key in daily_forecast:
            humidity_list = daily_forecast[date_key]["humidity_avg"]
            daily_forecast[date_key]["humidity_avg"] = sum(humidity_list) / len(humidity_list)
        
        logger.info(f"Fetched {len(daily_forecast)} days of weather forecast")
        return daily_forecast
    
    except requests.RequestException as e:
        logger.error(f"Error fetching weather forecast: {e}")
        return None
    except Exception as e:
        logger.error(f"Error parsing weather data: {e}")
        return None


def get_district_coordinates(district: str) -> Optional[Tuple[float, float]]:
    """
    Get coordinates for a district.
    
    Args:
        district: District name
        
    Returns:
        Tuple of (latitude, longitude), or None if not found
    """
    coords = KERALA_DISTRICTS.get(district)
    if coords:
        return (coords["lat"], coords["lon"])
    
    logger.warning(f"Coordinates not found for district: {district}")
    return None


def check_weather_suitability(
    activity: Dict,
    forecast_date: datetime,
    district: str
) -> Dict:
    """
    Check if weather conditions are suitable for a specific activity.
    
    Args:
        activity: Activity dictionary with weather_requirements
        forecast_date: Date when activity is scheduled
        district: District name for weather lookup
        
    Returns:
        Dictionary with suitability assessment
    """
    # Get coordinates
    coords = get_district_coordinates(district)
    if not coords:
        return {
            "suitable": True,  # Default to suitable if we can't check
            "confidence": 0.0,
            "reason": "Weather data unavailable",
            "suggested_action": None
        }
    
    # Get weather forecast
    lat, lon = coords
    forecast = get_weather_forecast(lat, lon)
    if not forecast:
        return {
            "suitable": True,
            "confidence": 0.0,
            "reason": "Weather data unavailable",
            "suggested_action": None
        }
    
    # Check if forecast date is available
    date_key = forecast_date.date()
    if date_key not in forecast:
        return {
            "suitable": True,
            "confidence": 0.5,
            "reason": "Forecast not available for this date",
            "suggested_action": None
        }
    
    weather_on_date = forecast[date_key]
    weather_reqs = activity.get("weather_requirements", {})
    
    # Extract requirements
    temp_range = weather_reqs.get("temperature_range", {})
    min_temp = temp_range.get("min", -999)
    max_temp = temp_range.get("max", 999)
    rainfall_suitable = weather_reqs.get("rainfall_suitable", True)
    avoid_conditions = weather_reqs.get("avoid_conditions", [])
    
    # Check conditions
    issues = []
    
    # Temperature check
    if weather_on_date["temp_max"] > max_temp:
        issues.append(f"Temperature too high ({weather_on_date['temp_max']:.1f}°C > {max_temp}°C)")
    if weather_on_date["temp_min"] < min_temp:
        issues.append(f"Temperature too low ({weather_on_date['temp_min']:.1f}°C < {min_temp}°C)")
    
    # Rainfall check
    if not rainfall_suitable and weather_on_date["rainfall_mm"] > 0:
        issues.append(f"Rain expected ({weather_on_date['rainfall_mm']:.1f}mm), activity requires no rain")
    
    # Heavy rain check
    if "heavy_rain" in avoid_conditions and weather_on_date["rainfall_mm"] > 20:
        issues.append(f"Heavy rain expected ({weather_on_date['rainfall_mm']:.1f}mm)")
    
    # Condition checks
    for condition in weather_on_date["conditions"]:
        condition_lower = condition.lower()
        
        if "rain" in avoid_conditions and condition_lower == "rain":
            issues.append("Rain in forecast, activity should avoid rain")
        
        if "extreme_heat" in avoid_conditions and weather_on_date["temp_max"] > 38:
            issues.append(f"Extreme heat expected ({weather_on_date['temp_max']:.1f}°C)")
        
        if "waterlogging" in avoid_conditions and weather_on_date["rainfall_mm"] > 50:
            issues.append("Risk of waterlogging due to heavy rainfall")
        
        if "strong_wind" in avoid_conditions and condition_lower in ["thunderstorm", "squall"]:
            issues.append("Strong wind/storm conditions expected")
        
        if "frost" in avoid_conditions and weather_on_date["temp_min"] < 5:
            issues.append(f"Frost risk (temperature {weather_on_date['temp_min']:.1f}°C)")
        
        if "fog" in avoid_conditions and weather_on_date["humidity_avg"] > 90:
            issues.append("High humidity, fog possible")
    
    # Determine suitability
    suitable = len(issues) == 0
    confidence = 0.8 if suitable else 0.2
    
    # Find alternative date if unsuitable
    suggested_date = None
    suggested_reason = None
    
    if not suitable:
        # Look for better date in next 7 days
        for i in range(1, 8):
            alt_date = forecast_date + timedelta(days=i)
            alt_result = check_weather_suitability(
                activity,
                alt_date,
                district
            )
            if alt_result["suitable"]:
                suggested_date = alt_date.strftime("%Y-%m-%d")
                suggested_reason = f"Weather more suitable on {suggested_date}"
                break
    
    return {
        "suitable": suitable,
        "confidence": confidence,
        "reason": "; ".join(issues) if issues else "Weather conditions suitable",
        "suggested_action": "reschedule" if not suitable else None,
        "suggested_date": suggested_date,
        "suggested_reason": suggested_reason,
        "weather_forecast": {
            "date": date_key.strftime("%Y-%m-%d"),
            "temp_max": round(weather_on_date["temp_max"], 1),
            "temp_min": round(weather_on_date["temp_min"], 1),
            "humidity": round(weather_on_date["humidity_avg"], 1),
            "rainfall_mm": round(weather_on_date["rainfall_mm"], 1),
            "conditions": weather_on_date["conditions"]
        }
    }


def check_all_upcoming_activities(
    activities: List[Dict],
    district: str,
    days_ahead: int = 7
) -> List[Dict]:
    """
    Check weather suitability for all upcoming activities.
    
    Args:
        activities: List of activity dictionaries
        district: District name
        days_ahead: Number of days to check ahead
        
    Returns:
        List of activities with suitability assessments
    """
    today = datetime.now().date()
    future_date = today + timedelta(days=days_ahead)
    
    results = []
    
    for activity in activities:
        # Get activity date (use adjusted_date if available)
        activity_date_str = activity.get("adjusted_date") or activity.get("planned_date")
        if not activity_date_str:
            continue
        
        activity_date = datetime.strptime(activity_date_str, "%Y-%m-%d")
        
        # Only check activities within the lookahead window
        if today <= activity_date.date() <= future_date:
            suitability = check_weather_suitability(
                activity,
                activity_date,
                district
            )
            
            result = {
                "activity_id": activity.get("activity_id"),
                "activity_name": activity.get("activity_name"),
                "planned_date": activity_date_str,
                "suitability": suitability
            }
            
            results.append(result)
            
            if not suitability["suitable"]:
                logger.warning(
                    f"Activity '{activity['activity_name']}' on {activity_date_str} "
                    f"may be unsuitable: {suitability['reason']}"
                )
    
    return results


def generate_weather_alert_message(
    activity_name: str,
    scheduled_date: str,
    suitability: Dict,
    language: str = "en"
) -> str:
    """
    Generate a user-friendly alert message about weather concerns.
    
    Args:
        activity_name: Name of the activity
        scheduled_date: Original scheduled date
        suitability: Suitability assessment dictionary
        language: Language for message (en, ml, hi)
        
    Returns:
        Formatted alert message
    """
    if language == "ml":  # Malayalam
        if suitability["suitable"]:
            return f"കാലാവസ്ഥ അറിയിപ്പ്: '{activity_name}' ({scheduled_date}) - കാലാവസ്ഥ അനുകൂലമാണ്."
        else:
            msg = f"⚠️ കാലാവസ്ഥ മുന്നറിയിപ്പ്: '{activity_name}' ({scheduled_date})\n"
            msg += f"കാരണം: {suitability['reason']}\n"
            if suitability["suggested_date"]:
                msg += f"നിര്‍ദ്ദേശിത തീയതി: {suitability['suggested_date']}"
            return msg
    
    elif language == "hi":  # Hindi
        if suitability["suitable"]:
            return f"मौसम सूचना: '{activity_name}' ({scheduled_date}) - मौसम अनुकूल है।"
        else:
            msg = f"⚠️ मौसम चेतावनी: '{activity_name}' ({scheduled_date})\n"
            msg += f"कारण: {suitability['reason']}\n"
            if suitability["suggested_date"]:
                msg += f"सुझाई गई तारीख: {suitability['suggested_date']}"
            return msg
    
    else:  # English (default)
        if suitability["suitable"]:
            return f"Weather Advisory: '{activity_name}' ({scheduled_date}) - Weather conditions suitable."
        else:
            msg = f"⚠️ Weather Alert: '{activity_name}' ({scheduled_date})\n"
            msg += f"Reason: {suitability['reason']}\n"
            if suitability["suggested_date"]:
                msg += f"Suggested Date: {suitability['suggested_date']}"
            return msg


# Test function
if __name__ == "__main__":
    print("=== Testing Weather-based Schedule Adjuster ===\n")
    
    # Test activity
    test_activity = {
        "activity_id": "test_01",
        "activity_name": "Transplanting",
        "planned_date": "2026-02-23",
        "weather_requirements": {
            "temperature_range": {"min": 22, "max": 35, "unit": "celsius"},
            "rainfall_suitable": True,
            "avoid_conditions": ["heavy_rain", "extreme_heat", "strong_wind"]
        }
    }
    
    # Test for a district
    test_district = "Thrissur"
    test_date = datetime.strptime(test_activity["planned_date"], "%Y-%m-%d")
    
    print(f"Checking weather suitability for '{test_activity['activity_name']}'")
    print(f"District: {test_district}")
    print(f"Date: {test_activity['planned_date']}\n")
    
    result = check_weather_suitability(test_activity, test_date, test_district)
    
    print(f"Suitable: {result['suitable']}")
    print(f"Confidence: {result['confidence']}")
    print(f"Reason: {result['reason']}")
    
    if result['suggested_date']:
        print(f"Suggested Date: {result['suggested_date']}")
        print(f"Suggested Reason: {result['suggested_reason']}")
    
    if result.get('weather_forecast'):
        forecast = result['weather_forecast']
        print(f"\nWeather Forecast for {forecast['date']}:")
        print(f"  Temperature: {forecast['temp_min']}°C - {forecast['temp_max']}°C")
        print(f"  Humidity: {forecast['humidity']}%")
        print(f"  Rainfall: {forecast['rainfall_mm']}mm")
        print(f"  Conditions: {', '.join(forecast['conditions'])}")
    
    # Test message generation
    print("\n=== Alert Messages ===")
    for lang in ["en", "ml", "hi"]:
        msg = generate_weather_alert_message(
            test_activity['activity_name'],
            test_activity['planned_date'],
            result,
            language=lang
        )
        print(f"\n{lang.upper()}:\n{msg}")

"""
Multi-stage Notification Scheduler
Handles scheduling and sending of activity reminders via SMS
"""

import os
import uuid
import logging
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from twilio.rest import Client
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
DB_PATH = "chatbot.db"

# Initialize Twilio client (lazy loaded)
_twilio_client = None


def get_twilio_client():
    """Lazy load Twilio client."""
    global _twilio_client
    if _twilio_client is None:
        if TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN:
            _twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
            logger.info("Twilio client initialized")
        else:
            logger.warning("Twilio credentials not configured")
    return _twilio_client


def send_sms(phone_number: str, message: str) -> bool:
    """
    Send SMS notification via Twilio.
    
    Args:
        phone_number: Recipient phone number (with country code)
        message: Message text to send
        
    Returns:
        True if sent successfully, False otherwise
    """
    client = get_twilio_client()
    if not client:
        logger.error("Cannot send SMS - Twilio not configured")
        return False
    
    try:
        message_obj = client.messages.create(
            body=message,
            from_=TWILIO_PHONE_NUMBER,
            to=phone_number
        )
        logger.info(f"SMS sent to {phone_number}: {message_obj.sid}")
        return True
    except Exception as e:
        logger.error(f"Failed to send SMS to {phone_number}: {e}")
        return False


def get_user_phone_number(user_id: str) -> Optional[str]:
    """
    Get user's phone number from database.
    
    Args:
        user_id: User identifier
        
    Returns:
        Phone number string, or None if not found
    """
    try:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        cursor = conn.cursor()
        
        cursor.execute("SELECT phone_number FROM users WHERE phone_number = ?", (user_id,))
        result = cursor.fetchone()
        
        conn.close()
        
        if result:
            return result[0]
        
        logger.warning(f"Phone number not found for user {user_id}")
        return None
    
    except Exception as e:
        logger.error(f"Error fetching phone number: {e}")
        return None


def get_notification_preferences(user_id: str) -> Dict:
    """
    Get user's notification preferences from database.
    
    Args:
        user_id: User identifier
        
    Returns:
        Dictionary with notification preferences
    """
    default_prefs = {
        "enabled": True,
        "reminder_days_before": [3, 1],
        "send_on_activity_day": True,
        "notification_time": "08:00",
        "language": "en"
    }
    
    try:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT enabled, reminder_days_before_json, send_on_activity_day, notification_time, language "
            "FROM user_notification_preferences WHERE user_id = ?",
            (user_id,)
        )
        result = cursor.fetchone()
        
        conn.close()
        
        if result:
            import json
            return {
                "enabled": bool(result[0]),
                "reminder_days_before": json.loads(result[1]) if result[1] else [3, 1],
                "send_on_activity_day": bool(result[2]),
                "notification_time": result[3] or "08:00",
                "language": result[4] or "en"
            }
        
        return default_prefs
    
    except Exception as e:
        logger.error(f"Error fetching notification preferences: {e}")
        return default_prefs


def save_notification_to_db(
    notification_id: str,
    user_id: str,
    plan_id: str,
    activity_id: str,
    notification_type: str,
    scheduled_for: str,
    message_body: str,
    priority: str = "medium"
) -> bool:
    """
    Save notification record to database.
    
    Args:
        notification_id: Unique notification ID
        user_id: User identifier
        plan_id: Plan ID
        activity_id: Activity ID
        notification_type: Type (reminder_3_day, reminder_1_day, activity_day)
        scheduled_for: Scheduled date/time (ISO format)
        message_body: Message text
        priority: Priority level (high, medium, low)
        
    Returns:
        True if saved successfully
    """
    try:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        cursor = conn.cursor()
        
        cursor.execute(
            """
            INSERT INTO notifications 
            (notification_id, user_id, plan_id, activity_id, notification_type, 
             scheduled_for, status, message_body, priority)
            VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (notification_id, user_id, plan_id, activity_id, notification_type,
             scheduled_for, message_body, priority)
        )
        
        conn.commit()
        conn.close()
        
        logger.info(f"Notification {notification_id} saved to database")
        return True
    
    except Exception as e:
        logger.error(f"Error saving notification: {e}")
        return False


def update_notification_status(
    notification_id: str,
    status: str,
    sent_at: Optional[str] = None
) -> bool:
    """
    Update notification status in database.
    
    Args:
        notification_id: Notification ID
        status: New status (sent, failed, cancelled)
        sent_at: Timestamp when sent (ISO format)
        
    Returns:
        True if updated successfully
    """
    try:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        cursor = conn.cursor()
        
        if sent_at:
            cursor.execute(
                "UPDATE notifications SET status = ?, sent_at = ? WHERE notification_id = ?",
                (status, sent_at, notification_id)
            )
        else:
            cursor.execute(
                "UPDATE notifications SET status = ? WHERE notification_id = ?",
                (status, notification_id)
            )
        
        conn.commit()
        conn.close()
        
        logger.info(f"Notification {notification_id} status updated to {status}")
        return True
    
    except Exception as e:
        logger.error(f"Error updating notification status: {e}")
        return False


def generate_notification_message(
    activity_name: str,
    activity_date: str,
    notification_type: str,
    crop_name: str,
    language: str = "en",
    instructions: Optional[List[str]] = None
) -> str:
    """
    Generate notification message text in specified language.
    
    Args:
        activity_name: Name of the activity
        activity_date: Date of activity (YYYY-MM-DD)
        notification_type: Type of notification
        crop_name: Name of the crop
        language: Language code (en, ml, hi)
        instructions: Optional list of instructions
        
    Returns:
        Formatted message string
    """
    # Parse date for formatting
    date_obj = datetime.strptime(activity_date, "%Y-%m-%d")
    
    if language == "ml":  # Malayalam
        if notification_type == "reminder_3_day":
            msg = f"🌾 ക്രോപ്പ് പ്ലാനർ: 3 ദിവസം കഴിഞ്ഞ് ({date_obj.strftime('%d/%m/%Y')})\n"
            msg += f"വിള: {crop_name}\n"
            msg += f"പ്രവർത്തനം: {activity_name}\n"
            if instructions:
                msg += f"തയ്യാറെടുപ്പ് ആരംഭിക്കുക."
        elif notification_type == "reminder_1_day":
            msg = f"⏰ ക്രോപ്പ് പ്ലാനർ: നാളെ ({date_obj.strftime('%d/%m/%Y')})\n"
            msg += f"വിള: {crop_name}\n"
            msg += f"പ്രവർത്തനം: {activity_name}\n"
            msg += f"എല്ലാം തയ്യാറാക്കുക!"
        else:  # activity_day
            msg = f"✅ ക്രോപ്പ് പ്ലാനർ: ഇന്ന് ({date_obj.strftime('%d/%m/%Y')})\n"
            msg += f"വിള: {crop_name}\n"
            msg += f"പ്രവർത്തനം: {activity_name}\n"
            if instructions and len(instructions) > 0:
                msg += f"\n📋 നിർദ്ദേശങ്ങൾ:\n• {instructions[0]}"
    
    elif language == "hi":  # Hindi
        if notification_type == "reminder_3_day":
            msg = f"🌾 क्रॉप प्लानर: 3 दिन में ({date_obj.strftime('%d/%m/%Y')})\n"
            msg += f"फसल: {crop_name}\n"
            msg += f"गतिविधि: {activity_name}\n"
            if instructions:
                msg += f"तैयारी शुरू करें।"
        elif notification_type == "reminder_1_day":
            msg = f"⏰ क्रॉप प्लानर: कल ({date_obj.strftime('%d/%m/%Y')})\n"
            msg += f"फसल: {crop_name}\n"
            msg += f"गतिविधि: {activity_name}\n"
            msg += f"सब तैयार रखें!"
        else:  # activity_day
            msg = f"✅ क्रॉप प्लानर: आज ({date_obj.strftime('%d/%m/%Y')})\n"
            msg += f"फसल: {crop_name}\n"
            msg += f"गतिविधि: {activity_name}\n"
            if instructions and len(instructions) > 0:
                msg += f"\n📋 निर्देश:\n• {instructions[0]}"
    
    else:  # English (default)
        if notification_type == "reminder_3_day":
            msg = f"🌾 Crop Planner: In 3 days ({date_obj.strftime('%d/%m/%Y')})\n"
            msg += f"Crop: {crop_name}\n"
            msg += f"Activity: {activity_name}\n"
            if instructions:
                msg += f"Start preparing."
        elif notification_type == "reminder_1_day":
            msg = f"⏰ Crop Planner: Tomorrow ({date_obj.strftime('%d/%m/%Y')})\n"
            msg += f"Crop: {crop_name}\n"
            msg += f"Activity: {activity_name}\n"
            msg += f"Get everything ready!"
        else:  # activity_day
            msg = f"✅ Crop Planner: Today ({date_obj.strftime('%d/%m/%Y')})\n"
            msg += f"Crop: {crop_name}\n"
            msg += f"Activity: {activity_name}\n"
            if instructions and len(instructions) > 0:
                msg += f"\n📋 Instructions:\n• {instructions[0]}"
    
    return msg


def schedule_activity_notifications(
    scheduler,
    plan_id: str,
    user_id: str,
    crop_name: str,
    activity: Dict,
    preferences: Optional[Dict] = None
) -> List[str]:
    """
    Schedule all notification reminders for an activity.
    
    Args:
        scheduler: APScheduler BackgroundScheduler instance
        plan_id: Plan ID
        user_id: User identifier
        crop_name: Name of the crop
        activity: Activity dictionary with details
        preferences: User notification preferences (optional)
        
    Returns:
        List of notification IDs that were scheduled
    """
    if preferences is None:
        preferences = get_notification_preferences(user_id)
    
    if not preferences["enabled"]:
        logger.info(f"Notifications disabled for user {user_id}")
        return []
    
    # Get activity details
    activity_id = activity["activity_id"]
    activity_name = activity["activity_name"]
    activity_date_str = activity.get("adjusted_date") or activity["planned_date"]
    activity_date = datetime.strptime(activity_date_str, "%Y-%m-%d")
    instructions = activity.get("instructions", [])
    
    # Get notification time preference
    notif_time = preferences.get("notification_time", "08:00")
    hour, minute = map(int, notif_time.split(":"))
    
    # Get language preference
    language = preferences.get("language", "en")
    
    notification_ids = []
    
    # Schedule reminders before activity
    for days_before in preferences.get("reminder_days_before", [3, 1]):
        reminder_date = activity_date - timedelta(days=days_before)
        reminder_datetime = reminder_date.replace(hour=hour, minute=minute)
        
        # Only schedule if in the future
        if reminder_datetime > datetime.now():
            notification_id = str(uuid.uuid4())
            notification_type = f"reminder_{days_before}_day"
            
            # Generate message
            message = generate_notification_message(
                activity_name,
                activity_date_str,
                notification_type,
                crop_name,
                language,
                instructions
            )
            
            # Save to database
            save_notification_to_db(
                notification_id,
                user_id,
                plan_id,
                activity_id,
                notification_type,
                reminder_datetime.isoformat(),
                message,
                priority="medium"
            )
            
            # Schedule with APScheduler
            scheduler.add_job(
                func=send_notification_callback,
                trigger='date',
                run_date=reminder_datetime,
                args=[notification_id, user_id, message],
                id=notification_id,
                replace_existing=True
            )
            
            notification_ids.append(notification_id)
            logger.info(
                f"Scheduled {notification_type} for activity '{activity_name}' "
                f"at {reminder_datetime.isoformat()}"
            )
    
    # Schedule on activity day
    if preferences.get("send_on_activity_day", True):
        activity_datetime = activity_date.replace(hour=hour, minute=minute)
        
        if activity_datetime > datetime.now():
            notification_id = str(uuid.uuid4())
            notification_type = "activity_day"
            
            # Generate message
            message = generate_notification_message(
                activity_name,
                activity_date_str,
                notification_type,
                crop_name,
                language,
                instructions
            )
            
            # Save to database
            save_notification_to_db(
                notification_id,
                user_id,
                plan_id,
                activity_id,
                notification_type,
                activity_datetime.isoformat(),
                message,
                priority="high"
            )
            
            # Schedule with APScheduler
            scheduler.add_job(
                func=send_notification_callback,
                trigger='date',
                run_date=activity_datetime,
                args=[notification_id, user_id, message],
                id=notification_id,
                replace_existing=True
            )
            
            notification_ids.append(notification_id)
            logger.info(
                f"Scheduled activity_day notification for '{activity_name}' "
                f"at {activity_datetime.isoformat()}"
            )
    
    return notification_ids


def send_notification_callback(notification_id: str, user_id: str, message: str):
    """
    Callback function executed by APScheduler to send notification.
    
    Args:
        notification_id: Notification ID
        user_id: User identifier
        message: Message to send
    """
    logger.info(f"Executing notification {notification_id} for user {user_id}")
    
    # Get phone number
    phone_number = get_user_phone_number(user_id)
    if not phone_number:
        logger.error(f"Cannot send notification - phone number not found for {user_id}")
        update_notification_status(notification_id, "failed")
        return
    
    # Send SMS
    success = send_sms(phone_number, message)
    
    # Update status
    if success:
        update_notification_status(notification_id, "sent", datetime.now().isoformat())
    else:
        update_notification_status(notification_id, "failed")


def cancel_activity_notifications(scheduler, plan_id: str, activity_id: str) -> int:
    """
    Cancel all pending notifications for a specific activity.
    
    Args:
        scheduler: APScheduler instance
        plan_id: Plan ID
        activity_id: Activity ID
        
    Returns:
        Number of notifications cancelled
    """
    try:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        cursor = conn.cursor()
        
        # Get pending notifications for this activity
        cursor.execute(
            "SELECT notification_id FROM notifications "
            "WHERE plan_id = ? AND activity_id = ? AND status = 'pending'",
            (plan_id, activity_id)
        )
        
        notifications = cursor.fetchall()
        count = 0
        
        for (notification_id,) in notifications:
            # Remove from scheduler
            try:
                scheduler.remove_job(notification_id)
                logger.info(f"Removed job {notification_id} from scheduler")
            except:
                pass  # Job might not exist
            
            # Update status in database
            cursor.execute(
                "UPDATE notifications SET status = 'cancelled' WHERE notification_id = ?",
                (notification_id,)
            )
            count += 1
        
        conn.commit()
        conn.close()
        
        logger.info(f"Cancelled {count} notifications for activity {activity_id}")
        return count
    
    except Exception as e:
        logger.error(f"Error cancelling notifications: {e}")
        return 0


# Test function
if __name__ == "__main__":
    print("=== Testing Notification Scheduler ===\n")
    
    # Test message generation
    test_activity_name = "Transplanting"
    test_date = "2026-02-25"
    test_crop = "Paddy-I (Kharif)"
    test_instructions = ["Transplant 2-3 seedlings per hill", "Maintain 20cm x 15cm spacing"]
    
    for lang in ["en", "ml", "hi"]:
        print(f"\n--- {lang.upper()} Messages ---")
        for notif_type in ["reminder_3_day", "reminder_1_day", "activity_day"]:
            msg = generate_notification_message(
                test_activity_name,
                test_date,
                notif_type,
                test_crop,
                lang,
                test_instructions
            )
            print(f"\n{notif_type}:\n{msg}\n")

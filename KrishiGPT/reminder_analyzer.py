"""
Reminder Scheduling Logic
Analyzes conversation and determines if reminders should be scheduled.
"""

from typing import Dict, List, Optional
import logging
import re
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class ReminderAnalyzer:
    """Analyzes conversations to determine if reminders should be scheduled."""
    
    # Patterns that suggest user wants to be reminded
    REMINDER_PATTERNS = [
        r'\bremind me\b',
        r'\bset.*reminder\b',
        r'\balert me\b',
        r'\bnotify me\b',
        r'\blet me know\b',
        r'\bwhen.*should.*i\b',
        r'\bdon\'t forget\b',
        r'\bi need to remember\b'
    ]
    
    # Action keywords that might need reminders
    ACTION_KEYWORDS = [
        'apply', 'spray', 'fertilize', 'irrigate', 'harvest', 'plant',
        'sow', 'transplant', 'weed', 'prune', 'treat', 'check'
    ]
    
    def __init__(self):
        self.reminder_patterns = [
            re.compile(pattern, re.IGNORECASE) 
            for pattern in self.REMINDER_PATTERNS
        ]
    
    def should_schedule_reminder(self, query: str, response: str) -> bool:
        """
        Determine if a reminder should be scheduled based on conversation.
        
        Args:
            query: User's query
            response: AI's response
            
        Returns:
            True if reminder should be scheduled
        """
        # Check for explicit reminder requests
        query_lower = query.lower()
        response_lower = response.lower()
        
        for pattern in self.reminder_patterns:
            if pattern.search(query_lower):
                return True
        
        # Check if response mentions time-sensitive actions
        if self._contains_time_sensitive_action(response_lower):
            return True
        
        return False
    
    def _contains_time_sensitive_action(self, text: str) -> bool:
        """Check if text contains time-sensitive farming actions."""
        # Look for action keywords combined with time indicators
        time_indicators = ['day', 'week', 'days', 'weeks', 'tomorrow', 'next', 'soon', 'after']
        
        has_action = any(keyword in text for keyword in self.ACTION_KEYWORDS)
        has_time = any(indicator in text for indicator in time_indicators)
        
        return has_action and has_time
    
    def extract_reminder_info(self, query: str, response: str, stage_info: Optional[Dict] = None) -> Optional[Dict]:
        """
        Extract information for creating a reminder.
        
        Args:
            query: User's query
            response: AI's response
            stage_info: Optional current crop stage information
            
        Returns:
            Dictionary with reminder details or None
        """
        if not self.should_schedule_reminder(query, response):
            return None
        
        # Try to extract action
        action = self._extract_action(response)
        
        # Try to extract timeframe
        timeframe_days = self._extract_timeframe(response)
        
        # Build reminder info
        reminder_info = {
            "action": action or "Check crop status",
            "timeframe_days": timeframe_days or 3,  # Default to 3 days
            "reminder_date": (datetime.now() + timedelta(days=timeframe_days or 3)).strftime("%Y-%m-%d"),
            "context": response[:200],  # First 200 chars for context
            "source": "conversation"
        }
        
        # Add stage context if available
        if stage_info:
            reminder_info["crop_stage"] = stage_info.get("stage_name")
            reminder_info["related_activity"] = stage_info.get("stage_id")
        
        return reminder_info
    
    def _extract_action(self, text: str) -> Optional[str]:
        """Extract the action that needs to be reminded."""
        text_lower = text.lower()
        
        # Look for action verbs
        for keyword in self.ACTION_KEYWORDS:
            if keyword in text_lower:
                # Try to extract sentence containing this keyword
                sentences = text.split('.')
                for sentence in sentences:
                    if keyword in sentence.lower():
                        return sentence.strip()[:100]  # Max 100 chars
        
        return None
    
    def _extract_timeframe(self, text: str) -> Optional[int]:
        """Extract number of days until action should be performed."""
        text_lower = text.lower()
        
        # Look for explicit day counts
        day_patterns = [
            r'(\d+)\s*days?',
            r'in\s*(\d+)\s*days?',
            r'after\s*(\d+)\s*days?',
            r'within\s*(\d+)\s*days?'
        ]
        
        for pattern in day_patterns:
            match = re.search(pattern, text_lower)
            if match:
                return int(match.group(1))
        
        # Look for relative terms
        if 'tomorrow' in text_lower:
            return 1
        elif 'next week' in text_lower or 'week' in text_lower:
            return 7
        elif 'soon' in text_lower or 'shortly' in text_lower:
            return 2
        elif 'month' in text_lower:
            return 30
        
        return None
    
    def generate_reminder_suggestions(
        self,
        query: str,
        response: str,
        upcoming_activities: List[Dict]
    ) -> List[Dict]:
        """
        Generate reminder suggestions based on conversation and upcoming activities.
        
        Args:
            query: User's query
            response: AI's response
            upcoming_activities: List of upcoming planned activities
            
        Returns:
            List of reminder suggestions
        """
        suggestions = []
        
        # Add conversational reminder if applicable
        conv_reminder = self.extract_reminder_info(query, response)
        if conv_reminder:
            suggestions.append({
                "type": "conversational",
                **conv_reminder
            })
        
        # Add activity-based reminders
        for activity in upcoming_activities[:3]:  # Top 3 upcoming activities
            days_until = activity.get('days_until', 0)
            
            if 0 < days_until <= 7:  # Activities in next week
                suggestions.append({
                    "type": "activity",
                    "action": activity['activity_name'],
                    "timeframe_days": days_until,
                    "reminder_date": activity['date'],
                    "is_critical": activity.get('is_critical', False),
                    "description": activity.get('description', '')
                })
        
        return suggestions


# Singleton instance
_reminder_analyzer = None

def get_reminder_analyzer() -> ReminderAnalyzer:
    """Get singleton instance of ReminderAnalyzer."""
    global _reminder_analyzer
    if _reminder_analyzer is None:
        _reminder_analyzer = ReminderAnalyzer()
    return _reminder_analyzer


if __name__ == "__main__":
    # Test reminder analysis
    analyzer = ReminderAnalyzer()
    
    test_cases = [
        {
            "query": "When should I apply fertilizer to my paddy?",
            "response": "You should apply the first dose of fertilizer 15 days after transplanting. Apply NPK 90:45:45 kg/ha in split doses."
        },
        {
            "query": "Remind me to spray pesticide next week",
            "response": "I'll help you with that. You should spray pesticide for pest control in about 7 days."
        },
        {
            "query": "What's the weather today?",
            "response": "The weather is sunny with 28°C temperature."
        }
    ]
    
    print("=== Reminder Analysis Tests ===\n")
    for i, test in enumerate(test_cases, 1):
        print(f"Test {i}:")
        print(f"Query: {test['query']}")
        print(f"Response: {test['response']}")
        
        should_remind = analyzer.should_schedule_reminder(test['query'], test['response'])
        print(f"Should schedule reminder: {should_remind}")
        
        if should_remind:
            reminder_info = analyzer.extract_reminder_info(test['query'], test['response'])
            print(f"Reminder details: {reminder_info}")
        
        print()

"""
Intent Classification Module
Detects the intent/category of farmer queries for context-aware routing.
"""

import re
from typing import Dict, List, Tuple
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class QueryIntent(Enum):
    """Query intent categories."""
    CROP_CARE = "crop_care"
    DISEASE_PEST = "disease_pest"
    MARKET_PRICE = "market_price"
    WEATHER = "weather"
    GOVERNMENT_SCHEME = "government_scheme"
    FERTILIZER_NUTRITION = "fertilizer_nutrition"
    IRRIGATION = "irrigation"
    HARVESTING = "harvesting"
    CROP_PLANNING = "crop_planning"
    GENERAL_ADVICE = "general_advice"
    SOIL_HEALTH = "soil_health"
    EQUIPMENT = "equipment"
    STORAGE = "storage"
    UNKNOWN = "unknown"


class IntentClassifier:
    """Classifies farmer queries into intent categories."""
    
    def __init__(self):
        # Intent keyword patterns (supports English, Malayalam transliterated, Hindi transliterated)
        self.intent_patterns = {
            QueryIntent.CROP_CARE: [
                r'\b(crop care|care|maintenance|managing|growing|cultivation|വസ്തുക്കൾ|ക്ഷേത്രം|खेती|देखभाल)\b',
                r'\b(how to grow|how to manage|best practices|tips|നടീൽ|കൃഷി|कैसे उगाएं)\b',
                r'\b(stage|phases|growth|വളർച്ച|बढ़ना)\b'
            ],
            
            QueryIntent.DISEASE_PEST: [
                r'\b(disease|pest|insect|bug|fungus|रोग|कीट|രോഗം|പുഴു)\b',
                r'\b(attack|infestation|infection|spots|yellowing|wilting|പരന്ന|हमला)\b',
                r'\b(treatment|control|spray|pesticide|remedy|നിയന്ത്രണം|उपचार)\b',
                r'\b(leaf|stem|root|fruit).{0,20}(damage|problem|issue)\b'
            ],
            
            QueryIntent.MARKET_PRICE: [
                r'\b(price|rate|cost|market|mandi|വില|मूल्य|बाजार)\b',
                r'\b(sell|selling|sale|വില്പന|बेचना)\b',
                r'\b(msp|minimum support price|ഏറ്റവും കുറഞ്ഞ വില)\b',
                r'\b(profit|income|revenue|ലാഭം|आय)\b'
            ],
            
            QueryIntent.WEATHER: [
                r'\b(weather|rain|rainfall|temperature|മഴ|मौसम|बारिश)\b',
                r'\b(forecast|climate|season|കാലാവസ്ഥ|पूर्वानुमान)\b',
                r'\b(monsoon|summer|winter|കാറ്റ്|मानसून)\b',
                r'\b(drought|flood|cyclone|വെള്ളപ്പൊക്കം|सूखा)\b'
            ],
            
            QueryIntent.GOVERNMENT_SCHEME: [
                r'\b(scheme|subsidy|government|സബ്സിഡി|योजना|सरकार)\b',
                r'\b(loan|credit|kcc|kisan credit|വായ്പ|ऋण)\b',
                r'\b(pm.?kisan|pmfby|insurance|ഇൻഷുറൻസ്|बीमा)\b',
                r'\b(benefit|support|assistance|സഹായം|लाभ)\b'
            ],
            
            QueryIntent.FERTILIZER_NUTRITION: [
                r'\b(fertilizer|manure|nutrient|npk|urea|വളം|खाद)\b',
                r'\b(nitrogen|phosphorus|potassium|micronutrient)\b',
                r'\b(organic|compost|vermicompost|ജൈവ|जैविक)\b',
                r'\b(deficiency|yellowing|stunted|പോഷക|कमी)\b'
            ],
            
            QueryIntent.IRRIGATION: [
                r'\b(irrigation|water|watering|drip|sprinkler|വെള്ളം|सिंचाई)\b',
                r'\b(how much water|frequency|വെള്ളത്തുള്ള|कितना पानी)\b',
                r'\b(flood|basin|പുഴചാൽ)\b'
            ],
            
            QueryIntent.HARVESTING: [
                r'\b(harvest|harvesting|reaping|കൊയ്ത്ത്|कटाई)\b',
                r'\b(when to harvest|maturity|ready|എപ്പോൾ വെക്കണം|कब काटें)\b',
                r'\b(yield|production|output|വിളവ്|उपज)\b'
            ],
            
            QueryIntent.CROP_PLANNING: [
                r'\b(planning|schedule|calendar|planting|sowing|പദ്ധതി|योजना)\b',
                r'\b(which crop|what crop|best crop|വിള തിരഞ്ഞെടുക്കൽ|कौन सी फसल)\b',
                r'\b(rotation|intercropping|mixed|ചുറ്റും വിള)\b',
                r'\b(season|kharif|rabi|സീസൺ|मौसम)\b'
            ],
            
            QueryIntent.SOIL_HEALTH: [
                r'\b(soil|land|സോയിൽ|मिट्टी)\b',
                r'\b(soil test|ph|texture|fertility|മണ്ണ് പരിശോധന|मृदा परीक्षण)\b',
                r'\b(laterite|alluvial|clay|sandy|loamy)\b'
            ],
            
            QueryIntent.EQUIPMENT: [
                r'\b(equipment|machine|tool|tractor|യന്ത്രം|उपकरण)\b',
                r'\b(plough|harrow|transplanter|harvester)\b',
                r'\b(custom hiring|rental|വാടകയ്ക്ക്)\b'
            ],
            
            QueryIntent.STORAGE: [
                r'\b(storage|storing|godown|warehouse|സംഭരണം|भंडारण)\b',
                r'\b(preserve|preservation|drying|സൂക്ഷിക്കൽ)\b',
                r'\b(post.?harvest|after harvest|കൊയ്തതിനുശേഷം)\b'
            ]
        }
        
        # Compile regex patterns
        self.compiled_patterns = {}
        for intent, patterns in self.intent_patterns.items():
            self.compiled_patterns[intent] = [
                re.compile(pattern, re.IGNORECASE) for pattern in patterns
            ]
    
    def classify(self, query: str, context: Dict = None) -> Tuple[QueryIntent, float]:
        """
        Classify query intent with confidence score.
        
        Args:
            query: User query text
            context: Optional context (crop, location, etc.)
            
        Returns:
            Tuple of (QueryIntent, confidence_score)
        """
        if not query or not query.strip():
            return QueryIntent.UNKNOWN, 0.0
        
        query_lower = query.lower()
        
        # Score each intent
        intent_scores = {}
        
        for intent, patterns in self.compiled_patterns.items():
            score = 0
            for pattern in patterns:
                matches = pattern.findall(query_lower)
                score += len(matches)
            
            if score > 0:
                intent_scores[intent] = score
        
        # No matches found
        if not intent_scores:
            return QueryIntent.GENERAL_ADVICE, 0.3
        
        # Get top intent
        top_intent = max(intent_scores, key=intent_scores.get)
        max_score = intent_scores[top_intent]
        
        # Normalize confidence (max 1.0)
        confidence = min(max_score / 3.0, 1.0)
        
        logger.info(f"Classified query as {top_intent.value} with confidence {confidence:.2f}")
        
        return top_intent, confidence
    
    def get_multi_intents(self, query: str, threshold: float = 0.3) -> List[Tuple[QueryIntent, float]]:
        """
        Get multiple potential intents above threshold.
        
        Args:
            query: User query
            threshold: Minimum confidence threshold
            
        Returns:
            List of (intent, confidence) tuples sorted by confidence
        """
        query_lower = query.lower()
        
        intent_scores = {}
        
        for intent, patterns in self.compiled_patterns.items():
            score = 0
            for pattern in patterns:
                matches = pattern.findall(query_lower)
                score += len(matches)
            
            if score > 0:
                confidence = min(score / 3.0, 1.0)
                if confidence >= threshold:
                    intent_scores[intent] = confidence
        
        # Sort by confidence descending
        sorted_intents = sorted(intent_scores.items(), key=lambda x: x[1], reverse=True)
        
        return sorted_intents if sorted_intents else [(QueryIntent.GENERAL_ADVICE, 0.3)]
    
    def should_use_rag(self, intent: QueryIntent) -> bool:
        """
        Determine if RAG retrieval should be used for this intent.
        
        Some intents (like weather, market price) may use APIs instead of RAG.
        """
        api_based_intents = {
            QueryIntent.MARKET_PRICE,
            QueryIntent.WEATHER
        }
        
        return intent not in api_based_intents
    
    def get_retrieval_filters(self, intent: QueryIntent, context: Dict) -> Dict:
        """
        Get metadata filters for RAG retrieval based on intent and context.
        
        Args:
            intent: Classified intent
            context: User context (location, crop, stage)
            
        Returns:
            Dictionary of metadata filters for vector search
        """
        filters = {}
        
        # Location filters
        if context.get("state"):
            filters["state"] = context["state"]
        
        if context.get("district"):
            filters["district"] = context["district"]
        
        # Crop filters
        if context.get("primary_crop"):
            filters["crop"] = context["primary_crop"]
        
        # Intent-specific filters
        if intent == QueryIntent.DISEASE_PEST:
            filters["category"] = "pest_management"
        elif intent == QueryIntent.FERTILIZER_NUTRITION:
            filters["category"] = "fertilizer"
        elif intent == QueryIntent.IRRIGATION:
            filters["category"] = "irrigation"
        elif intent == QueryIntent.GOVERNMENT_SCHEME:
            filters["category"] = "schemes"
        elif intent == QueryIntent.SOIL_HEALTH:
            filters["category"] = "soil"
        elif intent == QueryIntent.CROP_PLANNING:
            filters["category"] = "crop_calendar"
        
        # Stage-specific for crop care queries
        if intent == QueryIntent.CROP_CARE and context.get("crop_stage"):
            filters["stage"] = context["crop_stage"]
        
        logger.info(f"Generated filters for {intent.value}: {filters}")
        
        return filters


# Singleton instance
_intent_classifier = None

def get_intent_classifier() -> IntentClassifier:
    """Get singleton instance of IntentClassifier."""
    global _intent_classifier
    if _intent_classifier is None:
        _intent_classifier = IntentClassifier()
    return _intent_classifier


if __name__ == "__main__":
    # Test intent classification
    classifier = IntentClassifier()
    
    test_queries = [
        "What is the market price of paddy today?",
        "My crop has yellow spots on leaves, what to do?",
        "When should I apply fertilizer?",
        "Will it rain tomorrow?",
        "What government schemes are available for farmers?",
        "How to grow coconut?",
        "Best time to harvest banana",
        "Soil testing near me"
    ]
    
    print("=== Intent Classification Tests ===\n")
    for query in test_queries:
        intent, confidence = classifier.classify(query)
        print(f"Query: {query}")
        print(f"Intent: {intent.value} (confidence: {confidence:.2f})")
        print(f"Use RAG: {classifier.should_use_rag(intent)}")
        print()

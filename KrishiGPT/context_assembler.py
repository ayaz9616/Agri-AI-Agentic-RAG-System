"""
Context Assembly Module
Orchestrates all components to build complete context for AI responses.
"""

from typing import Dict, Optional, List
import logging
from datetime import datetime

from profile_context_manager import get_profile_manager
from intent_classifier import get_intent_classifier, QueryIntent
from crop_stage_calculator import get_stage_calculator
from location_aware_retrieval import LocationAwareRetriever, create_enhanced_prompt

logger = logging.getLogger(__name__)


class ContextAssembler:
    """Assembles complete context for location-aware AI responses."""
    
    def __init__(
        self,
        pinecone_api_key: str,
        pinecone_index: str,
        db_path: str = "checkpoints.db"
    ):
        """
        Initialize context assembler.
        
        Args:
            pinecone_api_key: Pinecone API key
            pinecone_index: Pinecone index name
            db_path: Path to SQLite database
        """
        self.profile_manager = get_profile_manager(db_path)
        self.intent_classifier = get_intent_classifier()
        self.stage_calculator = get_stage_calculator()
        self.retriever = LocationAwareRetriever(pinecone_api_key, pinecone_index)
        
        logger.info("Initialized ContextAssembler with all components")
    
    def assemble_context(
        self,
        user_id: str,
        query: str,
        conversation_history: Optional[List[Dict]] = None
    ) -> Dict:
        """
        Assemble complete context for AI response.
        
        Args:
            user_id: User identifier (phone number)
            query: User's query
            conversation_history: Optional chat history
            
        Returns:
            Dictionary with all assembled context
        """
        try:
            start_time = datetime.now()
            
            # Step 1: Load farmer profile
            logger.info(f"[1/6] Loading farmer profile for {user_id}")
            farmer_profile = self.profile_manager.get_farmer_profile(user_id)
            
            if not farmer_profile:
                logger.warning(f"No profile found for {user_id}, using minimal context")
                farmer_profile = {
                    "user_id": user_id,
                    "location": {"state": None, "district": None},
                    "language": "en",
                    "active_crops": []
                }
            
            # Step 2: Classify query intent
            logger.info(f"[2/6] Classifying query intent")
            intent, confidence = self.intent_classifier.classify(query)
            
            # Get multiple intents if confidence is low
            multi_intents = []
            if confidence < 0.7:
                multi_intents = self.intent_classifier.get_multi_intents(query, threshold=0.3)
            
            # Step 3: Calculate crop stage (if user has active crops)
            logger.info(f"[3/6] Calculating crop stage")
            stage_info = None
            primary_crop = None
            
            if farmer_profile.get('active_crops'):
                primary_crop = farmer_profile['active_crops'][0]  # Most recent
                
                crop_name = primary_crop.get('crop_name')
                planting_date = primary_crop.get('planting_date')
                
                if crop_name and planting_date:
                    stage_info = self.stage_calculator.calculate_current_stage(
                        crop_name,
                        planting_date
                    )
                    
                    if stage_info:
                        logger.info(
                            f"Current stage: {stage_info['stage_name']} "
                            f"({stage_info['stage_progress_percent']}% complete)"
                        )
            
            # Step 4: Build location context for retrieval
            logger.info(f"[4/6] Building location context")
            location_context = self.profile_manager.get_location_context(user_id)
            
            if not location_context:
                location_context = {
                    "state": None,
                    "district": None,
                    "primary_crop": None,
                    "crop_stage": None,
                    "language": "en"
                }
            
            # Override with calculated stage if available
            if stage_info:
                location_context['crop_stage'] = stage_info.get('stage_name')
            
            # Step 5: Retrieve relevant documents (RAG)
            logger.info(f"[5/6] Retrieving relevant documents")
            retrieved_docs = []
            context_text = ""
            
            # Only use RAG for certain intents
            if self.intent_classifier.should_use_rag(intent):
                retrieved_docs = self.retriever.retrieve_with_context(
                    query,
                    location_context,
                    top_k=5
                )
                
                context_text = self.retriever.get_context_summary(
                    retrieved_docs,
                    max_length=2000
                )
                
                logger.info(f"Retrieved {len(retrieved_docs)} relevant documents")
            else:
                logger.info(f"Intent {intent.value} doesn't require RAG, skipping retrieval")
            
            # Step 6: Create enhanced prompt
            logger.info(f"[6/6] Assembling final context")
            enhanced_prompt = create_enhanced_prompt(
                query,
                farmer_profile,
                stage_info,
                context_text,
                intent.value
            )
            
            # Calculate time taken
            time_taken = (datetime.now() - start_time).total_seconds()
            
            # Build complete context object
            complete_context = {
                "timestamp": datetime.now().isoformat(),
                "user_id": user_id,
                "query": query,
                "intent": {
                    "primary": intent.value,
                    "confidence": confidence,
                    "alternatives": [(i.value, conf) for i, conf in multi_intents]
                },
                "farmer_profile": farmer_profile,
                "location_context": location_context,
                "crop_stage": stage_info,
                "retrieved_documents": [
                    {
                        "text": doc.get('text', '')[:200],  # Truncate for logging
                        "score": doc.get('score'),
                        "metadata": doc.get('metadata', {})
                    }
                    for doc in retrieved_docs
                ],
                "enhanced_prompt": enhanced_prompt,
                "context_quality": {
                    "has_profile": bool(farmer_profile.get('active_crops')),
                    "has_stage_info": bool(stage_info),
                    "has_location": bool(location_context.get('state')),
                    "documents_retrieved": len(retrieved_docs),
                    "intent_confidence": confidence
                },
                "processing_time_seconds": round(time_taken, 3)
            }
            
            logger.info(
                f"Context assembly complete in {time_taken:.3f}s - "
                f"Intent: {intent.value} ({confidence:.2f}), "
                f"Docs: {len(retrieved_docs)}, "
                f"Stage: {stage_info['stage_name'] if stage_info else 'N/A'}"
            )
            
            return complete_context
            
        except Exception as e:
            logger.error(f"Error assembling context: {e}", exc_info=True)
            
            # Return minimal context on error
            return {
                "timestamp": datetime.now().isoformat(),
                "user_id": user_id,
                "query": query,
                "intent": {"primary": "unknown", "confidence": 0.0},
                "error": str(e),
                "enhanced_prompt": f"User question: {query}\n\nPlease provide a helpful answer.",
                "context_quality": {
                    "has_profile": False,
                    "has_stage_info": False,
                    "has_location": False,
                    "documents_retrieved": 0,
                    "intent_confidence": 0.0
                }
            }
    
    def get_quick_context(self, user_id: str) -> Dict:
        """
        Get quick context summary without RAG retrieval (for fast responses).
        
        Args:
            user_id: User identifier
            
        Returns:
            Quick context dictionary
        """
        profile = self.profile_manager.get_farmer_profile(user_id)
        
        if not profile or not profile.get('active_crops'):
            return {"has_context": False}
        
        primary_crop = profile['active_crops'][0]
        
        stage_info = None
        if primary_crop.get('planting_date'):
            stage_info = self.stage_calculator.calculate_current_stage(
                primary_crop['crop_name'],
                primary_crop['planting_date']
            )
        
        return {
            "has_context": True,
            "location": f"{profile['location']['district']}, {profile['location']['state']}",
            "crop": primary_crop['crop_name'],
            "stage": stage_info['stage_name'] if stage_info else primary_crop.get('current_stage'),
            "days_since_planting": primary_crop.get('days_since_planting'),
            "language": profile.get('language', 'en')
        }
    
    def should_send_reminder(self, user_id: str) -> Optional[Dict]:
        """
        Check if user needs a reminder for upcoming activities.
        
        Args:
            user_id: User identifier
            
        Returns:
            Reminder information if applicable, None otherwise
        """
        profile = self.profile_manager.get_farmer_profile(user_id)
        
        if not profile or not profile.get('active_crops'):
            return None
        
        reminders = []
        
        for crop in profile['active_crops']:
            if crop.get('next_activity'):
                next_act = crop['next_activity']
                
                # Check if activity is coming up
                if crop.get('days_to_harvest', 999) > 0:  # Crop not harvested yet
                    reminders.append({
                        "crop": crop['crop_name'],
                        "activity": next_act['activity_name'],
                        "date": next_act['planned_date'],
                        "crop_id": crop['crop_id']
                    })
        
        return {"reminders": reminders} if reminders else None


# Singleton instance
_context_assembler = None

def get_context_assembler(
    pinecone_api_key: str = None,
    pinecone_index: str = None,
    db_path: str = "checkpoints.db"
) -> ContextAssembler:
    """Get singleton instance of ContextAssembler."""
    global _context_assembler
    if _context_assembler is None:
        if not pinecone_api_key or not pinecone_index:
            raise ValueError("Pinecone API key and index name required for initialization")
        _context_assembler = ContextAssembler(pinecone_api_key, pinecone_index, db_path)
    return _context_assembler


if __name__ == "__main__":
    # Test context assembly
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    pinecone_key = os.getenv("PINECONE_API_KEY")
    index_name = os.getenv("PINECONE_INDEX_NAME", "farmer-support")
    
    if pinecone_key:
        assembler = ContextAssembler(pinecone_key, index_name)
        
        # Test with a sample query
        test_query = "How should I fertilize my paddy crop?"
        test_user = "+911234567890"  # Sample user
        
        print("=== Context Assembly Test ===\n")
        print(f"User: {test_user}")
        print(f"Query: {test_query}\n")
        
        context = assembler.assemble_context(test_user, test_query)
        
        print(f"Processing Time: {context['processing_time_seconds']}s")
        print(f"Intent: {context['intent']['primary']} ({context['intent']['confidence']:.2f})")
        print(f"Documents Retrieved: {context['context_quality']['documents_retrieved']}")
        
        if context.get('crop_stage'):
            print(f"Current Stage: {context['crop_stage']['stage_name']}")
        
        print(f"\n--- Enhanced Prompt Preview ---")
        print(context['enhanced_prompt'][:500] + "...")
    else:
        print("Pinecone API key not found")

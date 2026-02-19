"""
Location-Aware RAG Retrieval
Enhanced retrieval system with location, crop, and stage-based filtering.
"""

from typing import Dict, List, Optional
import logging
from pinecone import Pinecone
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


class LocationAwareRetriever:
    """Enhanced RAG retriever with location and context awareness."""
    
    def __init__(self, pinecone_api_key: str, index_name: str, embedding_model: str = "all-MiniLM-L6-v2"):
        """
        Initialize location-aware retriever.
        
        Args:
            pinecone_api_key: Pinecone API key
            index_name: Name of Pinecone index
            embedding_model: Sentence transformer model name
        """
        self.pc = Pinecone(api_key=pinecone_api_key)
        self.index = self.pc.Index(index_name)
        self.embedder = SentenceTransformer(embedding_model)
        logger.info(f"Initialized LocationAwareRetriever with index: {index_name}")
    
    def retrieve_with_context(
        self,
        query: str,
        location_context: Dict,
        top_k: int = 5,
        use_filters: bool = True
    ) -> List[Dict]:
        """
        Retrieve relevant documents with location and context filtering.
        
        Args:
            query: User query
            location_context: Dictionary with state, district, crop, stage
            top_k: Number of results to return
            use_filters: Whether to apply metadata filters
            
        Returns:
            List of retrieved documents with metadata
        """
        try:
            # Generate query embedding
            query_embedding = self.embedder.encode(query).tolist()
            
            # Build metadata filters
            filters = self._build_filters(location_context) if use_filters else {}
            
            # Query Pinecone
            if filters:
                logger.info(f"Querying with filters: {filters}")
                results = self.index.query(
                    vector=query_embedding,
                    top_k=top_k,
                    include_metadata=True,
                    filter=filters
                )
            else:
                results = self.index.query(
                    vector=query_embedding,
                    top_k=top_k,
                    include_metadata=True
                )
            
            # Extract matches
            documents = []
            for match in results.get('matches', []):
                doc = {
                    "id": match.get('id'),
                    "score": match.get('score', 0),
                    "text": match.get('metadata', {}).get('text', ''),
                    "metadata": match.get('metadata', {})
                }
                documents.append(doc)
            
            logger.info(f"Retrieved {len(documents)} documents for query: {query[:50]}...")
            
            # If no results with filters, retry without filters
            if not documents and use_filters and filters:
                logger.warning("No results with filters, retrying without filters")
                return self.retrieve_with_context(
                    query, location_context, top_k, use_filters=False
                )
            
            return documents
            
        except Exception as e:
            logger.error(f"Error in location-aware retrieval: {e}", exc_info=True)
            return []
    
    def _build_filters(self, context: Dict) -> Dict:
        """
        Build Pinecone metadata filters from context.
        
        Args:
            context: Location and crop context
            
        Returns:
            Dictionary of Pinecone filters
        """
        filters = {}
        
        # Location filters - use $or for flexibility
        location_filters = []
        
        if context.get("state"):
            location_filters.append({"state": {"$eq": context["state"]}})
        
        if context.get("district"):
            location_filters.append({"district": {"$eq": context["district"]}})
        
        # Crop filter
        if context.get("primary_crop"):
            crop_filter = {"crop": {"$eq": context["primary_crop"]}}
            if location_filters:
                filters = {
                    "$and": [
                        {"$or": location_filters},
                        crop_filter
                    ]
                }
            else:
                filters = crop_filter
        elif location_filters:
            if len(location_filters) > 1:
                filters = {"$or": location_filters}
            else:
                filters = location_filters[0]
        
        return filters
    
    def retrieve_regional_documents(
        self,
        state: str,
        district: Optional[str] = None,
        crop: Optional[str] = None,
        category: Optional[str] = None,
        top_k: int = 10
    ) -> List[Dict]:
        """
        Retrieve all relevant documents for a specific region.
        
        Args:
            state: State name
            district: Optional district name
            crop: Optional crop name
            category: Optional category filter
            top_k: Number of results
            
        Returns:
            List of regional documents
        """
        # Build context
        context = {
            "state": state,
            "district": district,
            "primary_crop": crop
        }
        
        if category:
            context["category"] = category
        
        # Use a generic query to get regional content
        generic_query = f"agricultural information for {state}"
        if crop:
            generic_query += f" {crop} cultivation"
        
        return self.retrieve_with_context(generic_query, context, top_k=top_k)
    
    def retrieve_crop_calendar_info(
        self,
        crop_name: str,
        stage: Optional[str] = None,
        state: Optional[str] = None
    ) -> List[Dict]:
        """
        Retrieve crop calendar and best practices for specific crop and stage.
        
        Args:
            crop_name: Name of the crop
            stage: Optional current stage
            state: Optional state for regional practices
            
        Returns:
            List of relevant crop calendar documents
        """
        query = f"{crop_name} cultivation practices"
        if stage:
            query += f" {stage} stage"
        
        context = {
            "primary_crop": crop_name,
            "crop_stage": stage,
            "state": state
        }
        
        return self.retrieve_with_context(query, context, top_k=5)
    
    def hybrid_search(
        self,
        query: str,
        location_context: Dict,
        keywords: List[str] = None,
        top_k: int = 5
    ) -> List[Dict]:
        """
        Perform hybrid search combining vector similarity and keyword matching.
        
        Args:
            query: User query
            location_context: Location and crop context
            keywords: Optional keywords for boosting
            top_k: Number of results
            
        Returns:
            Hybrid search results
        """
        # Get vector search results
        vector_results = self.retrieve_with_context(query, location_context, top_k=top_k)
        
        # If keywords provided, boost documents containing them
        if keywords:
            for doc in vector_results:
                text_lower = doc.get('text', '').lower()
                keyword_boost = sum(1 for kw in keywords if kw.lower() in text_lower)
                doc['score'] = doc.get('score', 0) + (keyword_boost * 0.1)
            
            # Re-sort by boosted scores
            vector_results = sorted(vector_results, key=lambda x: x['score'], reverse=True)
        
        return vector_results[:top_k]
    
    def get_context_summary(self, documents: List[Dict], max_length: int = 2000) -> str:
        """
        Create a context summary from retrieved documents.
        
        Args:
            documents: List of retrieved documents
            max_length: Maximum character length
            
        Returns:
            Combined context string
        """
        if not documents:
            return ""
        
        context_parts = []
        current_length = 0
        
        for i, doc in enumerate(documents, 1):
            text = doc.get('text', '')
            metadata = doc.get('metadata', {})
            
            # Add source information
            source = metadata.get('source', 'Unknown')
            doc_context = f"[Document {i} - {source}]\n{text}\n"
            
            if current_length + len(doc_context) > max_length:
                break
            
            context_parts.append(doc_context)
            current_length += len(doc_context)
        
        return "\n".join(context_parts)


def create_enhanced_prompt(
    query: str,
    farmer_profile: Dict,
    stage_info: Optional[Dict],
    retrieved_context: str,
    intent: str
) -> str:
    """
    Create enhanced prompt with all contextual information.
    
    Args:
        query: Original user query
        farmer_profile: Farmer profile dictionary
        stage_info: Current crop stage information
        retrieved_context: Retrieved RAG context
        intent: Detected query intent
        
    Returns:
        Complete prompt for LLM
    """
    location = farmer_profile.get('location', {})
    primary_crop = None
    if farmer_profile.get('active_crops'):
        primary_crop = farmer_profile['active_crops'][0]
    
    # Build context sections
    prompt_parts = [
        "You are an agricultural advisor helping a farmer. Use the following context to provide accurate, practical advice.\n",
        f"=== FARMER PROFILE ===",
        f"Location: {location.get('state')}, {location.get('district')}",
        f"Language: {farmer_profile.get('language', 'en')}"
    ]
    
    if primary_crop:
        prompt_parts.append(f"\n=== CURRENT CROP ===")
        prompt_parts.append(f"Crop: {primary_crop.get('crop_name')}")
        prompt_parts.append(f"Variety: {primary_crop.get('variety', 'N/A')}")
        prompt_parts.append(f"Planted on: {primary_crop.get('planting_date')}")
        prompt_parts.append(f"Days since planting: {primary_crop.get('days_since_planting')}")
        prompt_parts.append(f"Area: {primary_crop['area']['value']} {primary_crop['area']['unit']}")
    
    if stage_info:
        prompt_parts.append(f"\n=== CURRENT CROP STAGE ===")
        prompt_parts.append(f"Stage: {stage_info.get('stage_name')}")
        prompt_parts.append(f"Days in stage: {stage_info.get('days_in_stage')}")
        prompt_parts.append(f"Stage progress: {stage_info.get('stage_progress_percent')}%")
        prompt_parts.append(f"Critical stage: {'Yes' if stage_info.get('is_critical') else 'No'}")
        
        if stage_info.get('next_stage'):
            next_stage = stage_info['next_stage']
            prompt_parts.append(f"Next stage: {next_stage['stage_name']} in {next_stage['days_until']} days")
    
    if retrieved_context:
        prompt_parts.append(f"\n=== RELEVANT INFORMATION ===")
        prompt_parts.append(retrieved_context)
    
    prompt_parts.append(f"\n=== QUERY TYPE ===")
    prompt_parts.append(f"Intent: {intent}")
    
    prompt_parts.append(f"\n=== FARMER'S QUESTION ===")
    prompt_parts.append(query)
    
    prompt_parts.append(
        "\n=== INSTRUCTIONS ===\n"
        "Provide a clear, actionable answer addressing the farmer's question. Include:\n"
        "1. Direct answer based on the context provided\n"
        "2. Step-by-step actions if applicable\n"
        "3. Warnings or risks to be aware of\n"
        "4. Timeline or next steps\n"
        "5. Regional/location-specific considerations\n\n"
        "Keep the response farmer-friendly, practical, and specific to their location and crop stage."
    )
    
    return "\n".join(prompt_parts)


if __name__ == "__main__":
    # Test location-aware retrieval
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    pinecone_key = os.getenv("PINECONE_API_KEY")
    index_name = os.getenv("PINECONE_INDEX_NAME", "farmer-support")
    
    if pinecone_key:
        retriever = LocationAwareRetriever(pinecone_key, index_name)
        
        # Test context
        test_context = {
            "state": "Kerala",
            "district": "Palakkad",
            "primary_crop": "Paddy-I (Kharif)",
            "crop_stage": "Transplanting"
        }
        
        test_query = "How to apply fertilizer for paddy?"
        
        print("=== Location-Aware Retrieval Test ===\n")
        print(f"Query: {test_query}")
        print(f"Context: {test_context}\n")
        
        results = retriever.retrieve_with_context(test_query, test_context, top_k=3)
        
        print(f"Retrieved {len(results)} documents:\n")
        for i, doc in enumerate(results, 1):
            print(f"{i}. Score: {doc['score']:.3f}")
            print(f"   Text: {doc['text'][:100]}...")
            print(f"   Metadata: {doc['metadata']}")
            print()
    else:
        print("Pinecone API key not found in environment")

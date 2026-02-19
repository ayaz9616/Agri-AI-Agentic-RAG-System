from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, TypedDict, Annotated
import uuid, sqlite3, shutil, os
import tempfile
import json
import traceback
import requests
from datetime import date, datetime
import speech_recognition as sr
import base64
from PIL import Image
import io
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, BaseMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_pinecone import PineconeVectorStore
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from apscheduler.schedulers.background import BackgroundScheduler
from contextlib import asynccontextmanager
from advisory_engine import run_advisory_check # Import your main function
from pinecone import Pinecone
from models.prediction import PredictionPipeline
import logging
from twilio.rest import Client

# Import crop planner modules
from crop_calendar_loader import list_available_crops, load_crop_calendar
from plan_generator import (
    generate_crop_plan, 
    update_activity_status, 
    reschedule_activity,
    get_upcoming_activities,
    calculate_total_cost
)
from notification_scheduler import (
    schedule_activity_notifications,
    cancel_activity_notifications,
    get_notification_preferences
)
from weather_adjuster import check_weather_suitability, check_all_upcoming_activities

# Import location-aware RAG pipeline
from context_assembler import get_context_assembler
from intent_classifier import QueryIntent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
load_dotenv()

# -------------------- Global Model Cache --------------------
_disease_model_cache = None

def get_disease_model():
    """Lazy load and cache the disease prediction model"""
    global _disease_model_cache
    if _disease_model_cache is None:
        logger.info("Loading disease prediction model (first time)...")
        _disease_model_cache = PredictionPipeline(None)
        logger.info("Disease prediction model loaded and cached")
    return _disease_model_cache


def send_sms_notification(phone_number: str, message: str):
    """Sends an SMS using Twilio."""
    try:
        account_sid = os.getenv("TWILIO_ACCOUNT_SID")
        auth_token = os.getenv("TWILIO_AUTH_TOKEN")
        twilio_phone_number = os.getenv("TWILIO_PHONE_NUMBER")

        if not all([account_sid, auth_token, twilio_phone_number]):
            logger.error("Twilio credentials are not fully configured in .env file.")
            return

        client = Client(account_sid, auth_token)

        # Ensure the recipient number is in E.164 format (e.g., +919151429036)
        # The number in your DB is already in this format, which is great.
        formatted_phone_number = phone_number

        message = client.messages.create(
            body=message,
            from_=twilio_phone_number,
            to=formatted_phone_number
        )
        logger.info(f"SMS notification sent successfully to {formatted_phone_number}, SID: {message.sid}")
    except Exception as e:
        logger.error(f"Failed to send SMS notification to {phone_number}: {e}")
        
        

# -------------------- RAG Setup (Lazy Loading) --------------------
_embeddings_cache = None
_retriever_cache = None

def get_embeddings():
    """Lazy load embeddings model only when needed"""
    global _embeddings_cache
    if _embeddings_cache is None:
        logger.info("Loading HuggingFace embeddings model (first time)...")
        model_name = os.getenv("HUGGINGFACE_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
        _embeddings_cache = HuggingFaceEmbeddings(
            model_name=model_name,
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
        logger.info(f"Embeddings model loaded: {model_name}")
    return _embeddings_cache

def get_retriever():
    """Lazy load retriever only when needed"""
    global _retriever_cache
    if _retriever_cache is None:
        try:
            logger.info("Initializing Pinecone retriever (first time)...")
            pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
            index_name = os.getenv("PINECONE_INDEX_NAME", "medical-chatbot")
            
            embeddings = get_embeddings()
            
            if index_name in pc.list_indexes().names():
                index = pc.Index(index_name)
                vector_store = PineconeVectorStore(
                    index=index,
                    embedding=embeddings,
                    text_key="text"
                )
                _retriever_cache = vector_store.as_retriever(search_kwargs={"k": 3})
                logger.info("Pinecone retriever initialized successfully")
            else:
                logger.warning(f"Pinecone index '{index_name}' not found. RAG features disabled.")
                _retriever_cache = None
        except Exception as e:
            logger.error(f"Could not initialize Pinecone: {e}. RAG features disabled.")
            _retriever_cache = None
    return _retriever_cache

# Don't initialize at startup - will be lazy loaded
retriever = None

# -------------------- Location-Aware Context Assembler --------------------
# Initialize context assembler for personalized, location-aware responses
_context_assembler_cache = None

def get_context_assembler_instance():
    """Lazy load context assembler"""
    global _context_assembler_cache
    if _context_assembler_cache is None:
        try:
            logger.info("Initializing Location-Aware Context Assembler...")
            pinecone_api_key = os.getenv("PINECONE_API_KEY")
            pinecone_index = os.getenv("PINECONE_INDEX_NAME", "medical-chatbot")
            
            if pinecone_api_key:
                _context_assembler_cache = get_context_assembler(
                    pinecone_api_key=pinecone_api_key,
                    pinecone_index=pinecone_index,
                    db_path="checkpoints.db"
                )
                logger.info("Context Assembler initialized successfully")
            else:
                logger.warning("Pinecone API key not found. Context assembly disabled.")
                _context_assembler_cache = None
        except Exception as e:
            logger.error(f"Could not initialize Context Assembler: {e}")
            _context_assembler_cache = None
    return _context_assembler_cache

context_assembler = None  # Will be lazy loaded

# -------------------- LLM Setup --------------------
from langchain_groq import ChatGroq

llm = ChatGroq(
    api_key=os.getenv("GROQ_API_KEY"),
    model="llama-3.3-70b-versatile",  # Faster model
    temperature=0.7,
)

# -------------------- LangGraph Setup --------------------
class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    # Keep track of language per-thread
    language: str
    # Track user ID for personalized context
    user_id: Optional[str] 

def retrieve_context(query: str) -> str:
    """Retrieve context using lazy-loaded retriever"""
    retriever = get_retriever()
    if retriever is None: 
        return ""
    try:
        docs = retriever.get_relevant_documents(query)
        return "\n\n".join([doc.page_content for doc in docs])
    except Exception as e:
        logger.error(f"Error retrieving context: {e}")
        return ""

def generate_follow_up_questions(user_query: str, ai_response: str, language: str) -> List[str]:
    """Generate 4 relevant follow-up questions based on the conversation"""
    try:
        prompt = f"""Based on this agricultural query and response, generate exactly 4 relevant follow-up questions that a farmer might ask.
The questions should be practical, specific, and help the farmer learn more about the topic.

User Query: {user_query}
AI Response: {ai_response}

Generate 4 follow-up questions in {language}. Format them as a numbered list (1., 2., 3., 4.). Keep each question concise (under 15 words)."""
        
        follow_up_response = llm.invoke([HumanMessage(content=prompt)])
        questions_text = follow_up_response.content.strip()
        
        # Parse the numbered list
        questions = []
        for line in questions_text.split('\n'):
            line = line.strip()
            if line and (line[0].isdigit() or line.startswith('-') or line.startswith('•')):
                # Remove numbering and clean up
                question = line.split('.', 1)[-1].strip() if '.' in line else line[1:].strip()
                if question and question not in questions:
                    questions.append(question)
        
        # Ensure we have exactly 4 questions
        return questions[:4] if len(questions) >= 4 else questions
    except Exception as e:
        logger.error(f"Error generating follow-up questions: {e}")
        return []

def chat_node(state: ChatState):
    messages = state['messages']
    language = state.get('language', 'English') # Default to English
    user_id = state.get('user_id')  # Get user ID for personalized context
    
    # Get the last human message for context retrieval
    last_human_msg_content = ""
    if messages and isinstance(messages[-1], HumanMessage):
        last_human_msg_content = messages[-1].content
    
    if not last_human_msg_content:
        return {"messages": [AIMessage(content="I didn't receive a message to respond to.")]}

    # Prepare messages for the LLM
    llm_messages = list(messages)

    # Check if a system message is already present
    has_system_message = any(isinstance(m, SystemMessage) for m in llm_messages)

    # If it's the start of the chat (no system message), add one with context
    if not has_system_message:
        # <<< LOCATION-AWARE AI PIPELINE >>>
        # Use enhanced context assembly if user_id is available
        if user_id:
            try:
                # Initialize context assembler if not already done
                global context_assembler
                if context_assembler is None:
                    context_assembler = get_context_assembler_instance()
                
                # Assemble complete context with profile, stage, location, RAG
                if context_assembler:
                    logger.info(f"Using location-aware pipeline for user {user_id}")
                    context_data = context_assembler.assemble_context(user_id, last_human_msg_content)
                    
                    # Use the enhanced prompt and add strict boundaries
                    base_prompt = context_data['enhanced_prompt']
                    
                    # Add strict topic enforcement to location-aware prompt
                    system_content = f"""{base_prompt}

**CRITICAL INSTRUCTIONS - TOPIC BOUNDARIES:**
You are EXCLUSIVELY an agricultural assistant. You MUST reject any non-agriculture questions.

If asked about entertainment, celebrities, sports, general knowledge, or other non-farming topics, respond:

"I apologize, but I can only assist with agriculture and farming-related queries for Kerala farmers. This question is outside my expertise area.

I'm here to help you with:
🌾 Crop cultivation and management
🐛 Disease and pest control
💧 Irrigation and water management
📊 Market prices and recommendations
🌦️ Weather advisory for farming
💰 Government agricultural schemes

Please ask me anything related to farming!"

Stay focused on agricultural assistance only."""
                    
                    # Log context quality for monitoring
                    quality = context_data['context_quality']
                    logger.info(
                        f"Context quality - Profile: {quality['has_profile']}, "
                        f"Stage: {quality['has_stage_info']}, "
                        f"Location: {quality['has_location']}, "
                        f"Docs: {quality['documents_retrieved']}, "
                        f"Intent: {context_data['intent']['primary']} ({quality['intent_confidence']:.2f})"
                    )
                else:
                    # Context assembler not available, fallback
                    raise Exception("Context assembler not initialized")
                
            except Exception as e:
                logger.error(f"Error in location-aware pipeline: {e}", exc_info=True)
                # Fallback to basic retrieval
                context = retrieve_context(last_human_msg_content)
                system_content = f"""You are an agricultural advisory assistant EXCLUSIVELY for farmers in Kerala.

**STRICT TOPIC BOUNDARIES:**
You MUST ONLY answer questions about agriculture and farming.

If asked about ANY non-agriculture topic (celebrities, movies, sports, etc.), respond:

"I apologize, but I can only assist with agriculture and farming-related queries for Kerala farmers. This question is outside my expertise area.

I'm here to help you with:
🌾 Crop cultivation and management
🐛 Disease and pest control
💧 Irrigation and water management
📊 Market prices and recommendations
🌦️ Weather advisory for farming
💰 Government agricultural schemes

Please ask me anything related to farming!"

Use the following context to provide accurate answers:

{context}

Be accurate, helpful, and provide practical, actionable advice."""
        else:
            # No user ID - use basic RAG retrieval
            logger.info("Using basic RAG retrieval (no user_id provided)")
            context = retrieve_context(last_human_msg_content)
            
            language_prompt = f"Your primary language for responding is {language}. Provide answers in {language} unless the user explicitly asks for another."

            if context:
                # We have relevant context from the knowledge base
                system_content = f"""You are an agricultural advisory assistant EXCLUSIVELY for farmers in Kerala. {language_prompt}

**STRICT TOPIC BOUNDARIES:**
You MUST ONLY answer questions about:
- Agriculture, farming, crops (cultivation, harvesting, seasons)
- Plant diseases, pests, insects, weeds
- Soil management, fertilizers, organic farming
- Weather impact on farming
- Irrigation, water management
- Mandi prices, crop recommendations
- Government agricultural schemes
- Farm equipment, machinery
- Kerala-specific farming practices

**REJECTION PROTOCOL:**
If the user asks about ANY topic outside agriculture (celebrities, movies, sports, general knowledge, politics unrelated to farming, technology not related to agriculture, etc.), respond EXACTLY as follows:

"I apologize, but I can only assist with agriculture and farming-related queries for Kerala farmers. This question is outside my expertise area.

I'm here to help you with:
🌾 Crop cultivation and management
🐛 Disease and pest control
💧 Irrigation and water management
📊 Market prices and recommendations
🌦️ Weather advisory for farming
💰 Government agricultural schemes

Please ask me anything related to farming!"

Use the following agricultural context to provide accurate answers:

{context}

Be accurate, helpful, and provide practical, actionable advice. Consider local Kerala conditions."""
            else:
                # No relevant context found - check if agriculture-related
                system_content = f"""You are an agricultural advisory assistant EXCLUSIVELY for farmers in Kerala. {language_prompt}

**STRICT TOPIC BOUNDARIES:**
You MUST ONLY answer questions about:
- Agriculture, farming, crops (cultivation, harvesting, seasons)
- Plant diseases, pests, insects, weeds
- Soil management, fertilizers, organic farming
- Weather impact on farming
- Irrigation, water management
- Mandi prices, crop recommendations
- Government agricultural schemes
- Farm equipment, machinery
- Kerala-specific farming practices

**REJECTION PROTOCOL:**
If the user asks about ANY topic outside agriculture (celebrities, movies, sports, general knowledge, politics unrelated to farming, technology not related to agriculture, etc.), respond EXACTLY as follows:

"I apologize, but I can only assist with agriculture and farming-related queries for Kerala farmers. This question is outside my expertise area.

I'm here to help you with:
🌾 Crop cultivation and management
🐛 Disease and pest control
💧 Irrigation and water management
📊 Market prices and recommendations
🌦️ Weather advisory for farming
💰 Government agricultural schemes

Please ask me anything related to farming!"

**IF AGRICULTURE-RELATED BUT NO SPECIFIC DATA:**
Provide general agricultural knowledge and best practices for Kerala farmers.

**IMPORTANT:** 
- DO NOT answer questions about entertainment, celebrities, sports, general trivia, or any non-farming topics
- Always redirect users back to agricultural assistance
- Be polite but firm about your specialized role"""
        
        system_msg = SystemMessage(content=system_content.strip())
        llm_messages.insert(0, system_msg)

    try:
        response = llm.invoke(llm_messages)
        return {"messages": [response]}
    except Exception as e:
        logger.error(f"LLM invoke error: {e}")
        return {"messages": [AIMessage(content=f"Sorry, I encountered an error: {str(e)}")]}

# -------------------- SQLite & Graph Compilation --------------------
script_dir = os.path.dirname(os.path.abspath(__file__))
# Join that directory path with the database filename
db_path = os.path.join(script_dir, "chatbot.db")
print(f"--- Connecting to database at: {db_path} ---") # For debugging

conn = sqlite3.connect(database=db_path, check_same_thread=False)
checkpointer = SqliteSaver(conn=conn)
def create_db_and_tables():
    print("--- Initializing Database ---")
    # Use a temporary connection for setup to avoid conflicts
    setup_conn = sqlite3.connect(db_path)
    cursor = setup_conn.cursor()

    # Create users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phone_number TEXT NOT NULL UNIQUE,
        district TEXT NOT NULL,
        primary_crop TEXT,
        state TEXT DEFAULT 'Kerala',
        latitude REAL,
        longitude REAL
    );
    """)
    print("Table 'users' created or already exists.")
    
    # Create escalations table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS escalations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        thread_id TEXT NOT NULL,
        chat_history TEXT,
        status TEXT DEFAULT 'open',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    print("Table 'escalations' created or already exists.")
    
    # Create feedback table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        thread_id TEXT NOT NULL,
        message_index INTEGER NOT NULL,
        rating INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    print("Table 'feedback' created or already exists.")

    # Create user_crops table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_crops (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        crop_id TEXT NOT NULL UNIQUE,
        crop_name TEXT NOT NULL,
        variety TEXT,
        area_value REAL NOT NULL,
        area_unit TEXT NOT NULL,
        planting_date TEXT NOT NULL,
        current_stage TEXT,
        soil_type TEXT,
        irrigation_type TEXT,
        status TEXT DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    print("Table 'user_crops' created or already exists.")

    # Create crop_plans table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS crop_plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        plan_id TEXT NOT NULL UNIQUE,
        user_id TEXT NOT NULL,
        crop_id_ref TEXT NOT NULL,
        plan_status TEXT DEFAULT 'active',
        plan_created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        expected_harvest_date TEXT,
        yield_prediction REAL,
        FOREIGN KEY (crop_id_ref) REFERENCES user_crops(crop_id)
    );
    """)
    print("Table 'crop_plans' created or already exists.")

    # Create planned_activities table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS planned_activities (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        plan_id TEXT NOT NULL,
        activity_id TEXT NOT NULL,
        activity_name TEXT NOT NULL,
        sequence_order INTEGER NOT NULL,
        planned_date TEXT NOT NULL,
        adjusted_date TEXT,
        adjustment_reason TEXT,
        status TEXT DEFAULT 'pending',
        completed_date TEXT,
        completion_notes TEXT,
        weather_snapshot TEXT,
        FOREIGN KEY (plan_id) REFERENCES crop_plans(plan_id)
    );
    """)
    print("Table 'planned_activities' created or already exists.")

    # Create notifications table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        notification_id TEXT NOT NULL UNIQUE,
        user_id TEXT NOT NULL,
        plan_id TEXT NOT NULL,
        activity_id TEXT NOT NULL,
        notification_type TEXT NOT NULL,
        scheduled_for TEXT NOT NULL,
        sent_at TEXT,
        status TEXT DEFAULT 'pending',
        message_body TEXT,
        priority TEXT DEFAULT 'medium',
        FOREIGN KEY (plan_id) REFERENCES crop_plans(plan_id)
    );
    """)
    print("Table 'notifications' created or already exists.")

    # Create user_notification_preferences table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_notification_preferences (
        user_id TEXT PRIMARY KEY,
        enabled INTEGER DEFAULT 1,
        reminder_days_before_json TEXT DEFAULT '[3, 1]',
        send_on_activity_day INTEGER DEFAULT 1,
        notification_time TEXT DEFAULT '08:00',
        language TEXT DEFAULT 'en'
    );
    """)
    print("Table 'user_notification_preferences' created or already exists.")

    setup_conn.commit()
    setup_conn.close()
create_db_and_tables()    
    
graph = StateGraph(ChatState)
graph.add_node("chat_node", chat_node)
graph.add_edge(START, "chat_node")
graph.add_edge("chat_node", END)
chatbot = graph.compile(checkpointer=checkpointer)


# -------------------- Proactive Weather Monitoring --------------------
def daily_weather_check_for_plans():
    """
    Background job that runs daily to check weather conditions for upcoming activities
    and adjust schedules if necessary.
    """
    logger.info("Starting daily weather check for crop plans...")
    
    try:
        with conn:
            cursor = conn.cursor()
            
            # Get all active plans with upcoming activities (next 7 days)
            from datetime import date, timedelta
            
            today = date.today()
            next_week = today + timedelta(days=7)
            
            cursor.execute(
                """
                SELECT DISTINCT pa.plan_id, cp.user_id, u.district, uc.crop_name
                FROM planned_activities pa
                JOIN crop_plans cp ON pa.plan_id = cp.plan_id
                JOIN users u ON cp.user_id = u.phone_number
                JOIN user_crops uc ON cp.crop_id_ref = uc.crop_id
                WHERE cp.plan_status = 'active'
                AND pa.status IN ('pending', 'in_progress')
                AND date(COALESCE(pa.adjusted_date, pa.planned_date)) BETWEEN ? AND ?
                """,
                (today.isoformat(), next_week.isoformat())
            )
            
            plans_to_check = cursor.fetchall()
            logger.info(f"Found {len(plans_to_check)} plans with upcoming activities")
            
            adjustments_made = 0
            notifications_sent = 0
            
            for plan_id, user_id, district, crop_name in plans_to_check:
                # Get upcoming activities for this plan
                cursor.execute(
                    """
                    SELECT activity_id, activity_name, planned_date, adjusted_date, status
                    FROM planned_activities
                    WHERE plan_id = ? AND status IN ('pending', 'in_progress')
                    AND date(COALESCE(adjusted_date, planned_date)) BETWEEN ? AND ?
                    ORDER BY sequence_order
                    """,
                    (plan_id, today.isoformat(), next_week.isoformat())
                )
                
                activities = []
                for row in cursor.fetchall():
                    # Load full activity details from crop calendar
                    calendar = load_crop_calendar(crop_name)
                    if calendar:
                        for act in calendar['activities']:
                            if act['activity_id'] == row[0]:
                                activities.append({
                                    "activity_id": row[0],
                                    "activity_name": row[1],
                                    "planned_date": row[2],
                                    "adjusted_date": row[3],
                                    "status": row[4],
                                    "weather_requirements": act.get('weather_requirements', {})
                                })
                                break
                
                # Check weather suitability
                from weather_adjuster import check_all_upcoming_activities, generate_weather_alert_message
                
                results = check_all_upcoming_activities(activities, district, days_ahead=7)
                
                for result in results:
                    suitability = result['suitability']
                    
                    if not suitability['suitable'] and suitability.get('suggested_date'):
                        # Reschedule activity
                        activity_id = result['activity_id']
                        suggested_date = suitability['suggested_date']
                        reason = suitability['reason']
                        
                        cursor.execute(
                            """
                            UPDATE planned_activities
                            SET adjusted_date = ?, adjustment_reason = ?
                            WHERE plan_id = ? AND activity_id = ?
                            """,
                            (suggested_date, reason, plan_id, activity_id)
                        )
                        
                        adjustments_made += 1
                        logger.info(f"Rescheduled activity {activity_id} to {suggested_date} due to: {reason}")
                        
                        # Cancel old notifications and reschedule
                        cancel_activity_notifications(scheduler, plan_id, activity_id)
                        
                        # Get updated activity details
                        for activity in activities:
                            if activity['activity_id'] == activity_id:
                                activity['adjusted_date'] = suggested_date
                                
                                # Get notification preferences
                                preferences = get_notification_preferences(user_id)
                                
                                # Reschedule notifications
                                schedule_activity_notifications(
                                    scheduler,
                                    plan_id,
                                    user_id,
                                    crop_name,
                                    activity,
                                    preferences
                                )
                                
                                # Send immediate alert about rescheduling
                                from notification_scheduler import send_sms, get_user_phone_number
                                
                                phone = get_user_phone_number(user_id)
                                if phone:
                                    alert_msg = generate_weather_alert_message(
                                        result['activity_name'],
                                        result['planned_date'],
                                        suitability,
                                        preferences.get('language', 'en')
                                    )
                                    send_sms(phone, alert_msg)
                                    notifications_sent += 1
                                
                                break
            
            conn.commit()
            
            logger.info(
                f"Weather check complete: {adjustments_made} adjustments made, "
                f"{notifications_sent} alert notifications sent"
            )
    
    except Exception as e:
        logger.error(f"Error in daily weather check: {e}", exc_info=True)


scheduler = BackgroundScheduler()
@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Code to run on startup ---
    print("--- Initializing application ---")
    create_db_and_tables()
    
    # Schedule the job to run every day at 7:00 AM Kerala time (IST)
    # scheduler.add_job(run_advisory_check, 'cron', hour=19, minute=44, timezone='Asia/Kolkata')
    
    # Schedule daily weather check for crop plans at 6:00 AM IST
    scheduler.add_job(
        daily_weather_check_for_plans,
        'cron',
        hour=6,
        minute=0,
        timezone='Asia/Kolkata',
        id='daily_weather_check'
    )
    logger.info("Scheduled daily weather check for crop plans at 6:00 AM IST")
    
    scheduler.start()
    print("APScheduler started...")
    
    yield # The application is now ready to run and accept requests
    
    # --- Code to run on shutdown ---
    print("--- Shutting down application ---")
    scheduler.shutdown()
    print("APScheduler shut down.")


# -------------------- FastAPI Setup --------------------
app = FastAPI(title="RAG LangGraph Chatbot API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

# -------------------- Pydantic Models --------------------
class MandiPrice(BaseModel):
    market: str
    commodity: str
    min_price: float
    max_price: float
    modal_price: float

class MandiPriceResponse(BaseModel):
    data: List[MandiPrice]
    message: str

class NotificationRequest(BaseModel):
    activity_name: str
    notify_date: str # Expecting "YYYY-MM-DD" format
    
class Message(BaseModel):
    role: str
    content: str
    follow_up_questions: Optional[List[str]] = None

class ChatRequest(BaseModel):
    thread_id: str  # Made thread_id mandatory for clarity
    messages: List[Message]
    language: str = "English"
    user_id: Optional[str] = None

class FileUploadResponse(BaseModel):
    filename: str
    file_type: str
    extracted_text: str
    preview: Optional[str] = None
    user_id: Optional[str] = None  # Optional user ID for personalized responses

class NewThreadResponse(BaseModel):
    thread_id: str
    
# ... (other Pydantic models are fine) ...
class ThreadListResponse(BaseModel):
    threads: List[str]

class DocumentListResponse(BaseModel):
    documents: List[str]

class ProcessingStatusResponse(BaseModel):
    total_documents: int
    processed_chunks: int

class UserProfile(BaseModel):
    phone_number: str
    district: str
    primary_crop: Optional[str] = None
class FeedbackRequest(BaseModel):
    thread_id: str
    message_index: int
    rating: int # e.g., 1 for upvote, -1 for downvote

class EscalateRequest(BaseModel):
    thread_id: str

# -------------------- Crop Planner Pydantic Models --------------------
class CropInfo(BaseModel):
    crop_name: str
    variety: Optional[str] = None
    area_value: float
    area_unit: str  # hectares, acres, square_meters
    planting_date: str  # YYYY-MM-DD
    current_stage: str
    last_activity_date: Optional[str] = None  # YYYY-MM-DD
    soil_type: Optional[str] = None
    irrigation_type: Optional[str] = None

class CreateCropPlanRequest(BaseModel):
    user_id: str  # phone_number
    state: str
    district: str
    crops: List[CropInfo]
    notification_preferences: Optional[dict] = None

class UpdateActivityStatusRequest(BaseModel):
    plan_id: str
    activity_id: str
    status: str  # completed, in_progress, skipped
    completed_date: Optional[str] = None
    completion_notes: Optional[str] = None

class UpdateNotificationPreferencesRequest(BaseModel):
    user_id: str
    enabled: bool = True
    reminder_days_before: List[int] = [3, 1]
    send_on_activity_day: bool = True
    notification_time: str = "08:00"  # HH:MM
    language: str = "en"

# -------------------- Utility Functions --------------------
def generate_thread_id():
    return str(uuid.uuid4())

def retrieve_all_threads():
    """
    Definitive Version: Correctly sorts conversations using the 'checkpoint_id' column.
    """
    try:
        with conn:
            cursor = conn.cursor()
            # Step 1: Select all thread_ids, correctly sorted by the chronological checkpoint_id.
            cursor.execute(
                "SELECT thread_id FROM checkpoints ORDER BY checkpoint_id DESC"
            )
            rows = cursor.fetchall()

            # Step 2: Create a unique list in Python, which preserves the correct sorted order.
            unique_thread_ids = []
            seen_ids = set()
            for row in rows:
                thread_id = row[0]
                if thread_id not in seen_ids:
                    unique_thread_ids.append(thread_id)
                    seen_ids.add(thread_id)
            
            return unique_thread_ids
            
    except Exception as e:
        if "no such table" in str(e) or "no such column" in str(e):
            logger.warning(f"Database query failed (table or column might be missing): {e}")
            return []
        
        logger.error(f"Failed to retrieve threads directly from database: {e}")
        traceback.print_exc()
        return []


def convert_messages(messages: List[Message]) -> List[BaseMessage]:
    converted = []
    for m in messages:
        if m.role == 'user':
            converted.append(HumanMessage(content=m.content))
        elif m.role == 'assistant':
            converted.append(AIMessage(content=m.content))
    return converted

# -------------------- API Endpoints --------------------
# In backend.py

@app.get("/mandi-prices", response_model=MandiPriceResponse)
def get_mandi_prices(arrival_date: date, district: str, commodity: str, market: Optional[str] = None):
    """
    Fetches crop prices for a given district, commodity, and optional market from data.gov.in.
    """
    api_key = os.getenv("DATA_GOV_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="DATA_GOV_API_KEY is not configured on the server.")

    formatted_date = arrival_date.strftime("%d-%b-%Y")
    api_url = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"

    # Build params more flexibly - don't hardcode variety and grade
    params = {
        "api-key": api_key,
        "format": "json",
        "offset": "0",
        "limit": "100",
        "filters[state.keyword]": "Kerala",
        "filters[district]": district,
        "filters[commodity]": commodity
    }
    
    if market:
        params["filters[market]"] = market.title()
    
    logger.info(f"Requesting Mandi data with params: {params}")

    try:
        response = requests.get(api_url, params=params, timeout=20)
        response.raise_for_status()
        api_data = response.json()

        records = api_data.get("records", [])
        if not records:
            # Return helpful message instead of error
            return MandiPriceResponse(
                data=[], 
                message=f"No price data found for {commodity} in {district} on {formatted_date}. Try a different date or check if the market operates on this day."
            )

        price_data = []
        for record in records:
            try:
                price_data.append(MandiPrice(
                    market=record.get("market", "N/A").strip(),
                    commodity=record.get("commodity", "N/A").strip(),
                    min_price=float(record.get("min_price", 0.0)),
                    max_price=float(record.get("max_price", 0.0)),
                    modal_price=float(record.get("modal_price", 0.0))
                ))
            except (ValueError, TypeError) as e:
                logger.warning(f"Skipping record with invalid price data: {record}, error: {e}")
                continue
        
        if not price_data:
            return MandiPriceResponse(
                data=[], 
                message="Data was found but prices could not be parsed. The API may have returned unexpected data format."
            )
        
        return MandiPriceResponse(
            data=price_data, 
            message=f"Found {len(price_data)} market price records for {commodity} in {district}."
        )

    except requests.exceptions.HTTPError as e:
        logger.error(f"HTTP Error fetching mandi data: {e.response.status_code} - {e.response.text}")
        # Return more helpful error message
        if e.response.status_code == 401:
            raise HTTPException(status_code=500, detail="Invalid API key for government data portal. Please check DATA_GOV_API_KEY.")
        elif e.response.status_code == 403:
            raise HTTPException(status_code=503, detail="Access forbidden to government data portal. API key may be inactive or rate limited.")
        else:
            raise HTTPException(status_code=503, detail=f"Government data portal returned error {e.response.status_code}. Please try again later.")
    except requests.exceptions.Timeout:
        logger.error(f"Timeout connecting to government data portal")
        raise HTTPException(status_code=503, detail="Government data portal is taking too long to respond. Please try again later.")
    except requests.exceptions.ConnectionError as e:
        logger.error(f"Connection Error fetching mandi data: {e}")
        raise HTTPException(status_code=503, detail="Cannot connect to government data portal. Please check your internet connection and try again later.")
    except requests.exceptions.RequestException as e:
        logger.error(f"Request Error fetching mandi data: {e}")
        raise HTTPException(status_code=503, detail="Network error while fetching data from government portal. Please try again later.")
    except Exception as e:
        logger.error(f"Unexpected error in mandi prices endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/schedule-notification")
def schedule_notification(request: NotificationRequest):
    """Schedules a one-time SMS notification for a user."""
    try:
        # For this implementation, we'll notify the most recently added user.
        # In a multi-user system, you would link this to a logged-in user's ID.
        with conn:
            cursor = conn.cursor()
            cursor.execute("SELECT phone_number FROM users ORDER BY id DESC LIMIT 1")
            user_row = cursor.fetchone()

        if not user_row:
            raise HTTPException(status_code=404, detail="No registered user found in the database.")

        user_phone_number = user_row[0]
        notification_date = datetime.strptime(request.notify_date, "%Y-%m-%d")

        # Create a user-friendly message for the SMS
        reminder_message = (
            f"Reminder from Digital Krishi Officer: "
            f"It's time to start your next farming activity: '{request.activity_name}'. "
            f"Scheduled to begin around {notification_date.strftime('%B %d, %Y')}."
        )

        # Schedule the job using the existing scheduler instance
        scheduler.add_job(
            send_sms_notification,
            trigger='date',
            run_date=notification_date,
            args=[user_phone_number, reminder_message],
            id=f"notification_{user_phone_number}_{uuid.uuid4()}", # Unique ID for the job
            replace_existing=False
        )
        logger.info(f"Notification scheduled for {user_phone_number} on {request.notify_date}")
        return {"status": "success", "message": f"Notification scheduled for {request.notify_date}."}

    except Exception as e:
        logger.error(f"Failed to schedule notification: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Optional: Add a testing endpoint to trigger the check manually
@app.post("/trigger-advisory-manually")
def trigger_advisory():
    run_advisory_check()
    return {"status": "Advisory check triggered manually."}


@app.post("/register-user")
def register_user(user: UserProfile):
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (phone_number, district, primary_crop) VALUES (?, ?, ?)",
                (user.phone_number, user.district, user.primary_crop)
            )
            conn.commit()
        return {"status": "success", "message": f"User {user.phone_number} registered."}
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Phone number already registered.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/debug-schema")
def debug_schema():
    """
    A temporary endpoint to read the exact schema of the checkpoints table.
    """
    try:
        with conn:
            cursor = conn.cursor()
            # This command asks the database to describe the 'checkpoints' table
            cursor.execute("PRAGMA table_info(checkpoints);")
            schema_info = cursor.fetchall()
            
            if not schema_info:
                return {"error": "Could not retrieve schema. The 'checkpoints' table may not exist."}

            # Format the result into a readable JSON
            columns = [
                {"column_index": row[0], "name": row[1], "type": row[2], "can_be_null": not row[3]}
                for row in schema_info
            ]
            return {"table_name": "checkpoints", "schema": columns}
            
    except Exception as e:
        return {"error": str(e), "traceback": traceback.format_exc()}


@app.post("/process-file-upload")
async def process_file_upload(file: UploadFile = File(...)):
    """
    Process uploaded files (images, PDFs, documents) and extract text.
    Supports: Images (JPG, PNG), PDF, TXT, CSV, DOCX
    """
    try:
        # Read file content
        content = await file.read()
        filename = file.filename
        file_extension = filename.split('.')[-1].lower() if '.' in filename else ''
        
        extracted_text = ""
        preview = None
        file_type = "unknown"
        
        # Process based on file type
        if file_extension in ['jpg', 'jpeg', 'png', 'gif', 'bmp']:
            file_type = "image"
            # For images, we'll try to use OCR if pytesseract is available
            try:
                import pytesseract
                image = Image.open(io.BytesIO(content))
                # Perform OCR
                extracted_text = pytesseract.image_to_string(image)
                
                # Create base64 preview (resize for efficiency)
                image.thumbnail((300, 300))
                buffered = io.BytesIO()
                image.save(buffered, format="PNG")
                preview = base64.b64encode(buffered.getvalue()).decode()
            except ImportError:
                # If OCR not available, just describe the image
                extracted_text = f"[Image uploaded: {filename}. Image description: This appears to be an agricultural image. Please describe what you see in the image for better assistance.]"
                logger.warning("pytesseract not installed. OCR unavailable.")
            except Exception as ocr_error:
                extracted_text = f"[Image uploaded: {filename}. Unable to extract text from image.]"
                logger.error(f"OCR error: {ocr_error}")
        
        elif file_extension == 'pdf':
            file_type = "pdf"
            try:
                import PyPDF2
                pdf_reader = PyPDF2.PdfReader(io.BytesIO(content))
                text_parts = []
                for page in pdf_reader.pages:
                    text_parts.append(page.extract_text())
                extracted_text = "\n".join(text_parts)
            except ImportError:
                extracted_text = f"[PDF uploaded: {filename}. PDF processing library not available.]"
                logger.warning("PyPDF2 not installed")
            except Exception as pdf_error:
                extracted_text = f"[PDF uploaded: {filename}. Unable to extract text from PDF.]"
                logger.error(f"PDF error: {pdf_error}")
        
        elif file_extension == 'txt':
            file_type = "text"
            try:
                extracted_text = content.decode('utf-8')
            except:
                extracted_text = content.decode('latin-1')
        
        elif file_extension == 'csv':
            file_type = "csv"
            try:
                import pandas as pd
                df = pd.read_csv(io.BytesIO(content))
                extracted_text = f"CSV Data (first 10 rows):\n{df.head(10).to_string()}"
            except:
                extracted_text = content.decode('utf-8')
        
        elif file_extension in ['doc', 'docx']:
            file_type = "document"
            try:
                import docx
                doc = docx.Document(io.BytesIO(content))
                text_parts = [paragraph.text for paragraph in doc.paragraphs]
                extracted_text = "\n".join(text_parts)
            except ImportError:
                extracted_text = f"[Document uploaded: {filename}. Document processing library not available.]"
                logger.warning("python-docx not installed")
            except Exception as doc_error:
                extracted_text = f"[Document uploaded: {filename}. Unable to extract text from document.]"
                logger.error(f"Document error: {doc_error}")
        
        else:
            extracted_text = f"[File uploaded: {filename}. Unsupported file type: {file_extension}]"
        
        # Limit text length to avoid token issues
        if len(extracted_text) > 10000:
            extracted_text = extracted_text[:10000] + "\n\n[Text truncated due to length...]"
        
        return FileUploadResponse(
            filename=filename,
            file_type=file_type,
            extracted_text=extracted_text,
            preview=preview
        )
    
    except Exception as e:
        logger.error(f"File upload processing error: {e}")
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")


@app.post("/chat", response_model=List[Message])
def chat_endpoint(request: ChatRequest):
    # <<< CHANGE START: This is the main fix.
    # We no longer pass the whole history. LangGraph's checkpointer handles that.
    # We only pass the NEWEST message from the user.
    
    thread_id = request.thread_id
    CONFIG = {'configurable': {'thread_id': thread_id}}
    
    if not request.messages:
        raise HTTPException(status_code=400, detail="No messages provided.")
        
    # Extract only the last message from the list sent by the frontend
    last_user_message = request.messages[-1]
    if last_user_message.role != 'user':
        raise HTTPException(status_code=400, detail="Last message must be from the user.")

    # Convert just the new message
    new_message_converted = HumanMessage(content=last_user_message.content)
    
    try:
        # Invoke the chatbot with only the new message, language, and optional user_id
        # The checkpointer will load the previous messages for this thread_id automatically
        invoke_params = {
            'messages': [new_message_converted],
            'language': request.language
        }
        
        # Add user_id if provided for location-aware context
        if request.user_id:
            invoke_params['user_id'] = request.user_id
            logger.info(f"Processing chat for user: {request.user_id}")
        
        response = chatbot.invoke(invoke_params, config=CONFIG)
        
        # The graph's response contains the new AI message(s).
        # We find the last AIMessage, which is our reply.
        ai_reply = None
        for msg in reversed(response['messages']):
            if isinstance(msg, AIMessage):
                ai_reply = {"role": "assistant", "content": msg.content}
                break
        
        if ai_reply:
            # Generate follow-up questions
            follow_up_questions = generate_follow_up_questions(
                last_user_message.content, 
                ai_reply["content"], 
                request.language
            )
            ai_reply["follow_up_questions"] = follow_up_questions
            return [ai_reply]
        else:
            raise HTTPException(status_code=500, detail="AI did not generate a response.")

    except Exception as e:
        logger.error(f"Chat endpoint error for thread {thread_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    # <<< CHANGE END

@app.post("/new_thread", response_model=NewThreadResponse)
def new_thread():
    thread_id = generate_thread_id()
    return NewThreadResponse(thread_id=thread_id)
    
@app.get("/load_thread/{thread_id}", response_model=List[Message])
def load_thread(thread_id: str):
    try:
        state = chatbot.get_state(config={'configurable': {'thread_id': thread_id}})
        
        # State can be None if thread doesn't exist
        if not state:
            return []
            
        messages = state.values.get('messages', [])
        formatted = []
        for msg in messages:
            if isinstance(msg, HumanMessage):
                role = 'user'
            elif isinstance(msg, AIMessage):
                role = 'assistant'
            # We don't need to send the system message to the frontend
            elif isinstance(msg, SystemMessage):
                continue
            else:
                continue
            formatted.append({'role': role, 'content': msg.content})
        return formatted
    except Exception as e:
        # Catch cases where the thread might not exist in the checkpointer
        logger.error(f"Could not load thread {thread_id}: {e}")
        return []

# ... (The rest of your endpoints like /voice_query, /documents, etc., are fine and remain unchanged) ...
@app.post("/voice_query")
async def voice_query(file: UploadFile = File(...), language: str = Form("Malayalam")):
    """
    Accepts a voice query (audio file), transcribes it, and returns RAG chatbot answer.
    """
    try:
        # Save uploaded audio to temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as temp_audio:
            shutil.copyfileobj(file.file, temp_audio)
            temp_audio_path = temp_audio.name

        # Transcribe audio
        recognizer = sr.Recognizer()
        with sr.AudioFile(temp_audio_path) as source:
            audio_data = recognizer.record(source)
            # Use Malayalam or selected language
            lang_code = {
                "Malayalam": "ml-IN", "English": "en-US", "Hindi": "hi-IN", "Spanish": "es-ES", "French": "fr-FR", "German": "de-DE", "Chinese": "zh-CN", "Arabic": "ar-SA"
            }.get(language, "ml-IN")
            try:
                query_text = recognizer.recognize_google(audio_data, language=lang_code)
            except sr.UnknownValueError:
                os.remove(temp_audio_path)
                raise HTTPException(status_code=400, detail="Google Speech Recognition could not understand audio")
            except sr.RequestError as e:
                os.remove(temp_audio_path)
                raise HTTPException(status_code=503, detail=f"Could not request results from Google Speech Recognition service; {e}")
            # <<< CHANGE END

        os.remove(temp_audio_path)

        # Pass transcribed text to RAG chatbot
        # Use a new thread for each voice query (or you can use session)
        thread_id = str(uuid.uuid4())
        messages = [HumanMessage(content=query_text)]
        CONFIG = {'configurable': {'thread_id': thread_id}}
        response = chatbot.invoke({'messages': messages, 'language': language}, config=CONFIG)
        
        ai_messages = response['messages']
        # Find the last AI message in the response
        answer = "No answer generated."
        for msg in reversed(ai_messages):
            if isinstance(msg, AIMessage):
                answer = msg.content
                break
        return {"transcription": query_text}
    except Exception as e:
        # Clean up temp file in case of an early error
        if 'temp_audio_path' in locals() and os.path.exists(temp_audio_path):
            os.remove(temp_audio_path)
        logger.error(f"Voice query processing failed: {e}")
        raise HTTPException(status_code=500, detail=f"Voice query failed: {str(e)}")

@app.get("/threads", response_model=ThreadListResponse)
def get_all_threads():
    threads = retrieve_all_threads()
    return ThreadListResponse(threads=threads)
    
@app.get("/documents", response_model=DocumentListResponse)
def get_documents():
    """Get list of documents in the knowledge base"""
    try:
        documents_folder = "documents"
        if os.path.exists(documents_folder):
            documents = [f for f in os.listdir(documents_folder) if os.path.isfile(os.path.join(documents_folder, f))]
            return DocumentListResponse(documents=documents)
        return DocumentListResponse(documents=[])
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/processing_status", response_model=ProcessingStatusResponse)
def get_processing_status():
    """Get the status of document processing"""
    try:
        documents_folder = "documents"
        total_docs = 0
        if os.path.exists(documents_folder):
            total_docs = len([f for f in os.listdir(documents_folder) if os.path.isfile(os.path.join(documents_folder, f))])
        
        # Get chunk count from Pinecone if available
        processed_chunks = 0
        retriever = get_retriever()
        if retriever:
            try:
                pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
                index_name = os.getenv("PINECONE_INDEX_NAME", "medical-chatbot")
                if index_name in pc.list_indexes().names():
                    index = pc.Index(index_name)
                    stats = index.describe_index_stats()
                    processed_chunks = stats.get('total_vector_count', 0)
            except Exception as e:
                logger.error(f"Error getting Pinecone stats: {e}")
        
        return ProcessingStatusResponse(total_documents=total_docs, processed_chunks=processed_chunks)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))




@app.post("/api/predict-disease/")
async def predict_disease(file: UploadFile = File(...)):
    temp_file_path = None
    try:
        temp_file_path = f"temp_{file.filename}"
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Use cached model (loads once, reuses for all predictions)
        pipeline = get_disease_model()
        result = pipeline.predict(temp_file_path)

        os.remove(temp_file_path)
        
        # Ensure result has the expected structure
        if result and isinstance(result, list) and "image" in result[0]:
            return {"prediction": result[0]["image"], "probabilities": result[0].get("probabilities")}
        else:
            logger.error(f"Unexpected prediction result format: {result}")
            return {"error": "Prediction result in unexpected format."}
            
    except Exception as e:
        logger.error(f"Prediction error: {type(e).__name__}: {str(e)}")
        logger.error(f"Full traceback: {traceback.format_exc()}")
        # Clean up temp file in case of error
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except:
                pass
        raise HTTPException(status_code=500, detail=f"{type(e).__name__}: {str(e)}")


class CropPredictionRequest(BaseModel):
    n: float
    p: float
    k: float
    temperature: float
    humidity: float
    ph: float
    rainfall: float


@app.post("/api/predict-crop/")
def predict_crop(request: CropPredictionRequest):
    """
    Simple rule-based crop recommendation system for Kerala.
    In production, this would use a trained ML model.
    """
    try:
        # Extract values
        n, p, k = request.n, request.p, request.k
        temp, humidity, ph, rainfall = request.temperature, request.humidity, request.ph, request.rainfall
        
        # Simple rule-based logic for Kerala crops
        if rainfall > 200 and humidity > 70:
            if temp > 25 and ph >= 5.5 and ph <= 7.5:
                if n > 80:
                    prediction = "rice"
                else:
                    prediction = "coconut"
            elif temp > 20 and temp <= 25:
                prediction = "pepper"
            else:
                prediction = "banana"
        elif rainfall > 100 and rainfall <= 200:
            if temp > 25:
                if k > 50:
                    prediction = "banana"
                else:
                    prediction = "tapioca"
            else:
                prediction = "ginger"
        else:  # Low rainfall
            if temp > 30:
                prediction = "coconut"
            elif ph > 6.5:
                prediction = "turmeric"
            else:
                prediction = "cashew"
        
        logger.info(f"Crop prediction request: N={n}, P={p}, K={k}, temp={temp}, humidity={humidity}, ph={ph}, rainfall={rainfall} -> {prediction}")
        
        return {"prediction": prediction}
        
    except Exception as e:
        logger.error(f"Crop prediction error: {e}")
        raise HTTPException(status_code=500, detail=f"Crop prediction failed: {str(e)}")


@app.post("/log-feedback")
def log_feedback(request: FeedbackRequest):
    try:
        with conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO feedback (thread_id, message_index, rating) VALUES (?, ?, ?)",
                (request.thread_id, request.message_index, request.rating)
            )
            conn.commit()
        return {"status": "success", "message": "Feedback logged."}
    except Exception as e:
        logger.error(f"Feedback logging error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/escalate-query")
def escalate_query(request: EscalateRequest):
    try:
        # Get the full conversation history for the thread
        thread_state = chatbot.get_state(config={'configurable': {'thread_id': request.thread_id}})
        if not thread_state:
            raise HTTPException(status_code=404, detail="Thread not found.")

        messages = thread_state.values.get('messages', [])
        # Convert messages to a JSON-serializable format
        history_list = [{"type": msg.__class__.__name__, "content": msg.content} for msg in messages]
        chat_history_json = json.dumps(history_list, indent=2)

        with conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO escalations (thread_id, chat_history) VALUES (?, ?)",
                (request.thread_id, chat_history_json)
            )
            conn.commit()
        
        return {"status": "success", "message": "Query has been escalated to an expert."}
    except Exception as e:
        logger.error(f"Escalation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== CROP ACTIVITY PLANNER ENDPOINTS ====================

@app.get("/available-crops/{state}")
def get_available_crops(state: str):
    """Get list of crops with JSON calendars for a state."""
    try:
        crops = list_available_crops(state)
        return {"state": state, "crops": crops, "count": len(crops)}
    except Exception as e:
        logger.error(f"Error fetching available crops: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/reminder-suggestions/{user_id}")
def get_reminder_suggestions(user_id: str, days_ahead: int = 7):
    """
    Get intelligent reminder suggestions for a user based on their active crops.
    
    Args:
        user_id: User phone number
        days_ahead: Number of days to look ahead for activities (default: 7)
    """
    try:
        from reminder_analyzer import get_reminder_analyzer
        from crop_stage_calculator import get_stage_calculator
        from profile_context_manager import get_profile_manager
        
        profile_manager = get_profile_manager()
        stage_calculator = get_stage_calculator()
        reminder_analyzer = get_reminder_analyzer()
        
        # Get user profile
        profile = profile_manager.get_farmer_profile(user_id)
        if not profile or not profile.get('active_crops'):
            return {"reminders": [], "message": "No active crops found for user"}
        
        all_suggestions = []
        
        # Get reminders for each active crop
        for crop in profile['active_crops']:
            crop_name = crop.get('crop_name')
            planting_date = crop.get('planting_date')
            
            if not planting_date:
                continue
            
            # Get upcoming activities
            upcoming = stage_calculator.get_upcoming_activities(
                crop_name, 
                planting_date, 
                days_ahead=days_ahead
            )
            
            # Generate suggestions
            crop_suggestions = []
            for activity in upcoming:
                crop_suggestions.append({
                    "type": "scheduled_activity",
                    "crop": crop_name,
                    "activity": activity['activity_name'],
                    "date": activity['date'],
                    "days_until": activity['days_until'],
                    "is_critical": activity.get('is_critical', False),
                    "description": activity.get('description', '')
                })
            
            all_suggestions.extend(crop_suggestions)
        
        # Sort by days_until
        all_suggestions.sort(key=lambda x: x.get('days_until', 999))
        
        return {
            "user_id": user_id,
            "reminders": all_suggestions,
            "count": len(all_suggestions),
            "days_ahead": days_ahead
        }
    
    except Exception as e:
        logger.error(f"Error getting reminder suggestions: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/create-crop-plan")
def create_crop_plan(request: CreateCropPlanRequest):
    """
    Create complete crop activity plans for user's crops with scheduled notifications.
    """
    try:
        plans = []
        
        for crop_info in request.crops:
            # Generate plan for each crop
            plan = generate_crop_plan(
                user_id=request.user_id,
                crop_name=crop_info.crop_name,
                area_value=crop_info.area_value,
                area_unit=crop_info.area_unit,
                planting_date=crop_info.planting_date,
                current_stage=crop_info.current_stage,
                last_activity_date=crop_info.last_activity_date,
                variety=crop_info.variety,
                soil_type=crop_info.soil_type,
                irrigation_type=crop_info.irrigation_type
            )
            
            if not plan:
                raise HTTPException(
                    status_code=400,
                    detail=f"Failed to generate plan for {crop_info.crop_name}"
                )
            
            # Save to database
            with conn:
                cursor = conn.cursor()
                
                # Insert into user_crops
                cursor.execute(
                    """
                    INSERT OR REPLACE INTO user_crops 
                    (user_id, crop_id, crop_name, variety, area_value, area_unit, 
                     planting_date, current_stage, soil_type, irrigation_type, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
                    """,
                    (request.user_id, plan['crop_id'], crop_info.crop_name, 
                     crop_info.variety, crop_info.area_value, crop_info.area_unit,
                     crop_info.planting_date, crop_info.current_stage,
                     crop_info.soil_type, crop_info.irrigation_type)
                )
                
                # Insert into crop_plans
                cursor.execute(
                    """
                    INSERT INTO crop_plans 
                    (plan_id, user_id, crop_id_ref, plan_status, expected_harvest_date, yield_prediction)
                    VALUES (?, ?, ?, 'active', ?, ?)
                    """,
                    (plan['plan_id'], request.user_id, plan['crop_id'],
                     plan['expected_harvest_date'], plan['yield_prediction']['confidence'])
                )
                
                # Insert planned activities
                for activity in plan['planned_activities']:
                    cursor.execute(
                        """
                        INSERT INTO planned_activities 
                        (plan_id, activity_id, activity_name, sequence_order, 
                         planned_date, adjusted_date, adjustment_reason, status, 
                         completed_date, completion_notes, weather_snapshot)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (plan['plan_id'], activity['activity_id'], activity['activity_name'],
                         activity['sequence_order'], activity['planned_date'],
                         activity['adjusted_date'], activity['adjustment_reason'],
                         activity['status'], activity['completed_date'],
                         activity['completion_notes'], activity['weather_snapshot'])
                    )
                
                conn.commit()
            
            # Schedule notifications for pending activities
            preferences = request.notification_preferences or get_notification_preferences(request.user_id)
            
            for activity in plan['planned_activities']:
                if activity['status'] in ['pending', 'in_progress']:
                    schedule_activity_notifications(
                        scheduler,
                        plan['plan_id'],
                        request.user_id,
                        crop_info.crop_name,
                        activity,
                        preferences
                    )
            
            # Calculate cost
            cost_info = calculate_total_cost(plan)
            plan['cost_breakdown'] = cost_info
            
            plans.append(plan)
        
        logger.info(f"Created {len(plans)} crop plans for user {request.user_id}")
        
        return {
            "status": "success",
            "plans": plans,
            "message": f"Successfully created {len(plans)} crop plan(s)"
        }
    
    except Exception as e:
        logger.error(f"Error creating crop plan: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/get-crop-plan/{user_id}")
def get_crop_plan(user_id: str):
    """Retrieve all active crop plans for a user."""
    try:
        with conn:
            cursor = conn.cursor()
            
            # Get all active plans
            cursor.execute(
                """
                SELECT plan_id, crop_id_ref, plan_status, plan_created_at, 
                       expected_harvest_date, yield_prediction
                FROM crop_plans
                WHERE user_id = ? AND plan_status = 'active'
                ORDER BY plan_created_at DESC
                """,
                (user_id,)
            )
            
            plan_rows = cursor.fetchall()
            
            if not plan_rows:
                return {"status": "success", "plans": [], "count": 0}
            
            plans = []
            
            for plan_row in plan_rows:
                plan_id, crop_id_ref, status, created_at, harvest_date, yield_pred = plan_row
                
                # Get crop info
                cursor.execute(
                    """
                    SELECT crop_name, variety, area_value, area_unit, planting_date, 
                           current_stage, soil_type, irrigation_type
                    FROM user_crops
                    WHERE crop_id = ?
                    """,
                    (crop_id_ref,)
                )
                
                crop_row = cursor.fetchone()
                if not crop_row:
                    continue
                
                crop_name, variety, area_value, area_unit, planting_date, current_stage, soil_type, irrigation_type = crop_row
                
                # Get activities
                cursor.execute(
                    """
                    SELECT activity_id, activity_name, sequence_order, planned_date, 
                           adjusted_date, adjustment_reason, status, completed_date, 
                           completion_notes
                    FROM planned_activities
                    WHERE plan_id = ?
                    ORDER BY sequence_order
                    """,
                    (plan_id,)
                )
                
                activity_rows = cursor.fetchall()
                activities = []
                
                for act_row in activity_rows:
                    activities.append({
                        "activity_id": act_row[0],
                        "activity_name": act_row[1],
                        "sequence_order": act_row[2],
                        "planned_date": act_row[3],
                        "adjusted_date": act_row[4],
                        "adjustment_reason": act_row[5],
                        "status": act_row[6],
                        "completed_date": act_row[7],
                        "completion_notes": act_row[8]
                    })
                
                # Calculate progress
                total = len(activities)
                completed = sum(1 for a in activities if a['status'] == 'completed')
                
                # Find next activity
                next_activity = None
                for activity in activities:
                    if activity['status'] in ['pending', 'in_progress']:
                        next_activity = {
                            "activity_name": activity['activity_name'],
                            "planned_date": activity.get('adjusted_date') or activity['planned_date'],
                            "sequence_order": activity['sequence_order']
                        }
                        break
                
                plans.append({
                    "plan_id": plan_id,
                    "crop_id": crop_id_ref,
                    "crop_name": crop_name,
                    "variety": variety,
                    "area": {"value": area_value, "unit": area_unit},
                    "planting_date": planting_date,
                    "current_stage": current_stage,
                    "plan_created_at": created_at,
                    "plan_status": status,
                    "expected_harvest_date": harvest_date,
                    "activities": activities,
                    "progress": {
                        "total_activities": total,
                        "completed_activities": completed,
                        "completion_percentage": round((completed / total * 100), 2) if total > 0 else 0
                    },
                    "next_activity": next_activity,
                    "metadata": {
                        "soil_type": soil_type,
                        "irrigation_type": irrigation_type
                    }
                })
            
            return {"status": "success", "plans": plans, "count": len(plans)}
    
    except Exception as e:
        logger.error(f"Error retrieving crop plans: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/update-activity-status")
def update_activity_status_endpoint(request: UpdateActivityStatusRequest):
    """Mark an activity as completed, in progress, or skipped."""
    try:
        with conn:
            cursor = conn.cursor()
            
            # Update activity status
            cursor.execute(
                """
                UPDATE planned_activities
                SET status = ?, completed_date = ?, completion_notes = ?
                WHERE plan_id = ? AND activity_id = ?
                """,
                (request.status, request.completed_date, request.completion_notes,
                 request.plan_id, request.activity_id)
            )
            
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Activity not found")
            
            conn.commit()
        
        # Cancel pending notifications for this activity if completed
        if request.status == "completed":
            cancel_activity_notifications(scheduler, request.plan_id, request.activity_id)
        
        logger.info(f"Updated activity {request.activity_id} status to {request.status}")
        
        return {
            "status": "success",
            "message": f"Activity status updated to {request.status}"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating activity status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/update-notification-preferences")
def update_notification_preferences(request: UpdateNotificationPreferencesRequest):
    """Update user's notification preferences."""
    try:
        with conn:
            cursor = conn.cursor()
            
            import json
            reminder_days_json = json.dumps(request.reminder_days_before)
            
            cursor.execute(
                """
                INSERT OR REPLACE INTO user_notification_preferences
                (user_id, enabled, reminder_days_before_json, send_on_activity_day, 
                 notification_time, language)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (request.user_id, int(request.enabled), reminder_days_json,
                 int(request.send_on_activity_day), request.notification_time, request.language)
            )
            
            conn.commit()
        
        logger.info(f"Updated notification preferences for user {request.user_id}")
        
        return {
            "status": "success",
            "message": "Notification preferences updated successfully"
        }
    
    except Exception as e:
        logger.error(f"Error updating notification preferences: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/cancel-plan/{plan_id}")
def cancel_plan(plan_id: str):
    """Cancel (soft delete) a crop plan and its pending notifications."""
    try:
        with conn:
            cursor = conn.cursor()
            
            # Update plan status to abandoned
            cursor.execute(
                "UPDATE crop_plans SET plan_status = 'abandoned' WHERE plan_id = ?",
                (plan_id,)
            )
            
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Plan not found")
            
            # Get all activities for this plan
            cursor.execute(
                "SELECT activity_id FROM planned_activities WHERE plan_id = ?",
                (plan_id,)
            )
            
            activities = cursor.fetchall()
            
            conn.commit()
        
        # Cancel all pending notifications
        total_cancelled = 0
        for (activity_id,) in activities:
            total_cancelled += cancel_activity_notifications(scheduler, plan_id, activity_id)
        
        logger.info(f"Cancelled plan {plan_id} and {total_cancelled} notifications")
        
        return {
            "status": "success",
            "message": f"Plan cancelled successfully. {total_cancelled} notifications removed."
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error cancelling plan: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/check-weather-suitability/{plan_id}")
def check_weather_suitability_endpoint(plan_id: str, days_ahead: int = 7):
    """Check weather suitability for upcoming activities in a plan."""
    try:
        with conn:
            cursor = conn.cursor()
            
            # Get plan and user info
            cursor.execute(
                """
                SELECT cp.user_id, uc.crop_name
                FROM crop_plans cp
                JOIN user_crops uc ON cp.crop_id_ref = uc.crop_id
                WHERE cp.plan_id = ?
                """,
                (plan_id,)
            )
            
            plan_row = cursor.fetchone()
            if not plan_row:
                raise HTTPException(status_code=404, detail="Plan not found")
            
            user_id, crop_name = plan_row
            
            # Get user's district
            cursor.execute("SELECT district FROM users WHERE phone_number = ?", (user_id,))
            user_row = cursor.fetchone()
            
            if not user_row:
                raise HTTPException(status_code=404, detail="User not found")
            
            district = user_row[0]
            
            # Get upcoming activities
            cursor.execute(
                """
                SELECT activity_id, activity_name, planned_date, adjusted_date, status
                FROM planned_activities
                WHERE plan_id = ? AND status IN ('pending', 'in_progress')
                ORDER BY sequence_order
                """,
                (plan_id,)
            )
            
            activities = []
            for row in cursor.fetchall():
                # Load full activity details from crop calendar
                calendar = load_crop_calendar(crop_name)
                if calendar:
                    for act in calendar['activities']:
                        if act['activity_id'] == row[0]:
                            activities.append({
                                "activity_id": row[0],
                                "activity_name": row[1],
                                "planned_date": row[2],
                                "adjusted_date": row[3],
                                "status": row[4],
                                "weather_requirements": act.get('weather_requirements', {})
                            })
                            break
        
        # Check weather suitability
        results = check_all_upcoming_activities(activities, district, days_ahead)
        
        return {
            "status": "success",
            "plan_id": plan_id,
            "district": district,
            "results": results
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error checking weather suitability: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/plan-analytics/{plan_id}")
def get_plan_analytics(plan_id: str):
    """Get detailed analytics and progress metrics for a crop plan."""
    try:
        with conn:
            cursor = conn.cursor()
            
            # Get plan details
            cursor.execute(
                """
                SELECT cp.user_id, cp.crop_id_ref, cp.plan_created_at, cp.expected_harvest_date,
                       uc.crop_name, uc.area_value, uc.area_unit, uc.planting_date
                FROM crop_plans cp
                JOIN user_crops uc ON cp.crop_id_ref = uc.crop_id
                WHERE cp.plan_id = ?
                """,
                (plan_id,)
            )
            
            plan_row = cursor.fetchone()
            if not plan_row:
                raise HTTPException(status_code=404, detail="Plan not found")
            
            user_id, crop_id, created_at, harvest_date, crop_name, area_value, area_unit, planting_date = plan_row
            
            # Get all activities
            cursor.execute(
                """
                SELECT activity_id, activity_name, sequence_order, planned_date, adjusted_date,
                       status, completed_date
                FROM planned_activities
                WHERE plan_id = ?
                ORDER BY sequence_order
                """,
                (plan_id,)
            )
            
            activities = cursor.fetchall()
            total_activities = len(activities)
            
            # Calculate metrics
            completed_activities = sum(1 for a in activities if a[5] == 'completed')
            pending_activities = sum(1 for a in activities if a[5] == 'pending')
            in_progress_activities = sum(1 for a in activities if a[5] == 'in_progress')
            delayed_activities = sum(1 for a in activities if a[5] == 'delayed')
            
            completion_percentage = round((completed_activities / total_activities * 100), 2) if total_activities > 0 else 0
            
            # Calculate on-time completion rate
            on_time_completed = 0
            for activity in activities:
                if activity[5] == 'completed':
                    completed_date = activity[6]
                    planned_date = activity[4] or activity[3]  # adjusted or planned
                    
                    if completed_date and planned_date:
                        from datetime import datetime
                        completed_dt = datetime.strptime(completed_date, "%Y-%m-%d")
                        planned_dt = datetime.strptime(planned_date, "%Y-%m-%d")
                        
                        # Consider on-time if completed within 3 days of planned date
                        if abs((completed_dt - planned_dt).days) <= 3:
                            on_time_completed += 1
            
            on_time_rate = round((on_time_completed / completed_activities * 100), 2) if completed_activities > 0 else 100
            
            # Calculate days since planting
            from datetime import datetime
            planting_dt = datetime.strptime(planting_date, "%Y-%m-%d")
            days_since_planting = (datetime.now() - planting_dt).days
            
            # Calculate days until harvest
            harvest_dt = datetime.strptime(harvest_date, "%Y-%m-%d")
            days_until_harvest = (harvest_dt - datetime.now()).days
            
            # Load crop calendar for cost calculation
            calendar = load_crop_calendar(crop_name)
            total_estimated_cost = 0
            completed_cost = 0
            
            # Convert area to hectares
            if area_unit == "hectares":
                area_ha = area_value
            elif area_unit == "acres":
                area_ha = area_value * 0.4047
            else:  # square_meters
                area_ha = area_value / 10000
            
            if calendar:
                for activity in activities:
                    activity_id = activity[0]
                    status = activity[5]
                    
                    # Find cost in calendar
                    for cal_act in calendar['activities']:
                        if cal_act['activity_id'] == activity_id:
                            cost_per_ha = cal_act.get('cost_estimate_per_hectare', 0)
                            activity_cost = cost_per_ha * area_ha
                            total_estimated_cost += activity_cost
                            
                            if status == 'completed':
                                completed_cost += activity_cost
                            break
            
            pending_cost = total_estimated_cost - completed_cost
            
            # Calculate critical activities status
            critical_activities = []
            if calendar:
                for activity in activities:
                    activity_id = activity[0]
                    activity_name = activity[1]
                    status = activity[5]
                    
                    for cal_act in calendar['activities']:
                        if cal_act['activity_id'] == activity_id and cal_act.get('critical', False):
                            critical_activities.append({
                                "activity_name": activity_name,
                                "status": status,
                                "critical": True
                            })
                            break
            
            critical_completed = sum(1 for a in critical_activities if a['status'] == 'completed')
            critical_total = len(critical_activities)
            
            # Build analytics response
            analytics = {
                "plan_id": plan_id,
                "crop_name": crop_name,
                "planting_date": planting_date,
                "expected_harvest_date": harvest_date,
                "days_since_planting": days_since_planting,
                "days_until_harvest": days_until_harvest,
                "area": {
                    "value": area_value,
                    "unit": area_unit,
                    "hectares": round(area_ha, 2)
                },
                "progress": {
                    "total_activities": total_activities,
                    "completed_activities": completed_activities,
                    "pending_activities": pending_activities,
                    "in_progress_activities": in_progress_activities,
                    "delayed_activities": delayed_activities,
                    "completion_percentage": completion_percentage,
                    "on_time_completion_rate": on_time_rate
                },
                "critical_activities": {
                    "total": critical_total,
                    "completed": critical_completed,
                    "completion_rate": round((critical_completed / critical_total * 100), 2) if critical_total > 0 else 0
                },
                "cost_analysis": {
                    "total_estimated_cost": round(total_estimated_cost, 2),
                    "completed_cost": round(completed_cost, 2),
                    "pending_cost": round(pending_cost, 2),
                    "currency": "INR"
                },
                "health_score": {
                    "score": round((completion_percentage * 0.4 + on_time_rate * 0.6), 2),
                    "rating": "Excellent" if completion_percentage > 80 and on_time_rate > 80 else
                             "Good" if completion_percentage > 60 and on_time_rate > 60 else
                             "Fair" if completion_percentage > 40 else "Needs Attention"
                }
            }
            
            return {"status": "success", "analytics": analytics}
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching plan analytics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("backend:app", host="0.0.0.0", port=port)
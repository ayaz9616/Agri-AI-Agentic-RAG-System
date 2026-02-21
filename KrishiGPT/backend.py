from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, TypedDict, Annotated, Dict
import uuid, sqlite3, shutil, os
import tempfile
import json
import base64
import io
import traceback
from typing import Optional
import requests
from datetime import date
import speech_recognition as sr
from dotenv import load_dotenv
import subprocess
from langchain_core.messages import HumanMessage, BaseMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_openai import ChatOpenAI
from langchain_openai import OpenAIEmbeddings
# Pinecone VectorStore import compatibility across versions (optional)
LC_PineconeVectorStore = None
try:
    from langchain_pinecone import PineconeVectorStore as LC_PineconeVectorStore
except Exception:
    try:
        # Community split
        from langchain_community.vectorstores import Pinecone as LC_PineconeVectorStore
    except Exception:
        LC_PineconeVectorStore = None
# Note: Avoid importing langchain.chains utilities to keep compatibility across versions.
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_groq import ChatGroq
from groq import Groq as GroqClient
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain_core.tools import tool
from langgraph.prebuilt import ToolNode
import re
from apscheduler.schedulers.background import BackgroundScheduler
from contextlib import asynccontextmanager
from advisory_engine import run_advisory_check # Import your main function
from pinecone import Pinecone
from models.prediction import PredictionPipeline
import logging
import sqlite3
from datetime import datetime
from twilio.rest import Client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
load_dotenv()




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
        
        
def ensure_models_available():
    """
    Ensure required model artifacts are present.

    Strategy:
    1) If files exist locally, do nothing.
    2) If missing and MODEL8_URL is set, download directly.
    3) Otherwise, attempt `dvc pull` if DVC is installed (backward compatibility).
    """
    try:
        target_path = os.path.join("model", "model8.keras")
        os.makedirs(os.path.dirname(target_path), exist_ok=True)

        if os.path.exists(target_path):
            return

        # Try direct download first if URL provided
        model_url = os.getenv("MODEL8_URL")
        if model_url:
            try:
                logger.info(f"Downloading model from MODEL8_URL to {target_path}...")
                with requests.get(model_url, stream=True, timeout=300) as r:
                    r.raise_for_status()
                    tmp_path = target_path + ".part"
                    with open(tmp_path, "wb") as f:
                        for chunk in r.iter_content(chunk_size=1024 * 1024):
                            if chunk:
                                f.write(chunk)
                    os.replace(tmp_path, target_path)
                logger.info("Model download completed.")
                return
            except Exception as de:
                logger.error(f"Direct model download failed: {de}")

        # Fallback: Try pulling via DVC if available
        dvc_exe = shutil.which("dvc") if hasattr(shutil, "which") else None
        if dvc_exe:
            logger.info("Attempting 'dvc pull' to fetch model artifacts...")
            completed = subprocess.run([dvc_exe, "pull"], capture_output=True, text=True, timeout=300)
            if completed.returncode != 0:
                logger.error(f"dvc pull failed: {completed.stderr}")
            else:
                logger.info(f"dvc pull succeeded: {completed.stdout[:400]}...")
        else:
            logger.warning("Model file is missing and neither MODEL8_URL is set nor DVC is available.\n"
                           "Provide MODEL8_URL as an env var or vendor the model file during build.")
    except Exception as e:
        logger.error(f"ensure_models_available failed: {e}")


# -------------------- RAG Setup --------------------
try:
    pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
    index_name = os.getenv("PINECONE_INDEX_NAME", "medical-chatbot")
    
    oai_model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
    embeddings = OpenAIEmbeddings(model=oai_model)
    embedding_dimension = len(embeddings.embed_query("test"))
    logger.info(f"Using OpenAI embedding model: {oai_model} with dimension: {embedding_dimension}")

    if LC_PineconeVectorStore is None:
        logger.warning("Pinecone vectorstore class not available. Install 'langchain-community' or 'langchain-pinecone'. RAG disabled.")
        retriever = None
    elif index_name in pc.list_indexes().names():
        index = pc.Index(index_name)
        index_stats = index.describe_index_stats()
        if index_stats.get('dimension') != embedding_dimension:
            logger.warning(f"Index dimension ({index_stats.get('dimension')}) doesn't match embedding dimension ({embedding_dimension})")
        
        # Create vector store with best-effort signature compatibility
        def _make_store(idx, embed):
            try:
                return LC_PineconeVectorStore(index=idx, embedding=embed, text_key="text")
            except TypeError:
                try:
                    return LC_PineconeVectorStore(index=idx, embedding_function=embed, text_key="text")
                except TypeError:
                    # Some very old versions accept (index, embedding)
                    return LC_PineconeVectorStore(idx, embed)

        vector_store = _make_store(index, embeddings)
        retriever = vector_store.as_retriever(search_kwargs={"k": 3})
    else:
        logger.warning(f"Pinecone index '{index_name}' not found. RAG features will be disabled.")
        retriever = None
except Exception as e:
    logger.error(f"Could not initialize Pinecone: {e}. RAG features will be disabled.")
    retriever = None

# -------------------- LLM Setup --------------------
try:
    from langchain_groq import ChatGroq
    _groq_api_key = os.getenv("GROQ_API_KEY")
    if not _groq_api_key:
        raise RuntimeError("GROQ_API_KEY not configured")
    llm = ChatGroq(
        api_key=_groq_api_key,
        model="openai/gpt-oss-120b",
        temperature=0.7,
    )
except Exception as e:
    logger.warning(f"Groq LLM unavailable at startup: {e}. Falling back to dummy LLM. Configure GROQ_API_KEY to enable.")
    class _DummyLLM:
        def invoke(self, messages):
            return AIMessage(content="LLM temporarily unavailable. Please try again later.")
        def bind_tools(self, tools):
            return self
    llm = _DummyLLM()

# -------------------- Chatbot Tools --------------------
_tavily = TavilySearchResults(max_results=4)

@tool
def search_mandi_prices(crop_name: str, state: str = "Kerala") -> str:
    """Search current mandi/market prices for a crop in a given state.
    Use this when the user asks about crop prices, market rates, or mandi prices."""
    query = f"{crop_name} mandi market price today {state} India 2024"
    try:
        results = _tavily.invoke(query)
        if not results:
            return f"No current price data found for {crop_name} in {state}."
        snippets = [r.get("content", "") for r in results[:3]]
        return f"Current market prices for {crop_name} in {state}:\n" + "\n---\n".join(snippets)
    except Exception as e:
        return f"Could not fetch mandi prices: {str(e)}"

@tool
def search_government_schemes(crop_name: str, state: str = "Kerala", farmer_query: str = "") -> str:
    """Search for government schemes, subsidies, and policies for farmers.
    Use this when the user asks about government subsidies, schemes, financial aid, or support programs."""
    query = f"government scheme subsidy {crop_name} farmer {state} India 2024 {farmer_query}"
    try:
        results = _tavily.invoke(query)
        if not results:
            return f"No government schemes found for {crop_name} farmers in {state}."
        snippets = [r.get("content", "") for r in results[:3]]
        return f"Government schemes for {crop_name} farmers in {state}:\n" + "\n---\n".join(snippets)
    except Exception as e:
        return f"Could not fetch government schemes: {str(e)}"

@tool
def estimate_crop_profit(crop_name: str, area_acres: float, state: str = "Kerala") -> str:
    """Estimate profit/income for growing a crop on a given area.
    Use this when the user asks about expected profit, income, return on investment, or earnings from farming."""
    query = f"{crop_name} cultivation profit per acre cost income {state} India"
    try:
        results = _tavily.invoke(query)
        snippets = [r.get("content", "") for r in results[:3]]
        web_data = "\n---\n".join(snippets) if snippets else "No web data found."
        return (
            f"Profit estimation for {crop_name} on {area_acres} acres in {state}:\n"
            f"Reference data from web:\n{web_data}\n\n"
            f"Note: Actual profit depends on local conditions, input costs, and market prices."
        )
    except Exception as e:
        return f"Could not estimate profit: {str(e)}"

_chatbot_tools = [search_mandi_prices, search_government_schemes, estimate_crop_profit]

try:
    llm_with_tools = llm.bind_tools(_chatbot_tools)
except Exception:
    llm_with_tools = llm

# -------------------- LangGraph Setup --------------------
class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    # Keep track of language per-thread
    language: str 

def retrieve_context(query: str, relevance_threshold: float = 0.7):
    """
    Retrieves context from RAG with relevance checking.
    Returns: (context_text, is_relevant, score)
    """
    if retriever is None:
        return "", False, 0.0
    
    try:
        # Use similarity_search_with_score if available
        if hasattr(retriever.vectorstore, 'similarity_search_with_score'):
            docs_with_scores = retriever.vectorstore.similarity_search_with_score(query, k=4)
            
            if not docs_with_scores:
                return "", False, 0.0
            
            # Get the best score (lower is better for some, higher for others)
            # For most vector stores, scores are distances (lower = more similar)
            # Check if score makes sense and filter by threshold
            best_score = docs_with_scores[0][1] if docs_with_scores else 1.0
            
            # For distance-based scores, invert them (assuming cosine or euclidean)
            # Typically, scores < 0.5 are good matches
            is_relevant = best_score < 0.5  # Adjust threshold based on your vector store
            
            if is_relevant:
                docs = [doc for doc, score in docs_with_scores if score < 0.6]
                context = "\n\n".join([doc.page_content for doc in docs])
                return context, True, float(best_score)
            else:
                return "", False, float(best_score)
        else:
            # Fallback to regular retrieval without scores
            docs = retriever.get_relevant_documents(query)
            if docs and len(docs) > 0:
                context = "\n\n".join([doc.page_content for doc in docs])
                return context, True, 1.0  # Assume relevant if docs returned
            else:
                return "", False, 0.0
                
    except Exception as e:
        logger.error(f"Error retrieving context: {e}")
        return "", False, 0.0

def chat_node(state: ChatState):
    messages = state['messages']
    language = state.get('language', 'English') # Default to English
    
    # Get the last human message for context retrieval (search backwards; last msg may be ToolMessage)
    last_human_msg_content = ""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            last_human_msg_content = msg.content
            break
    
    if not last_human_msg_content:
        return {"messages": [AIMessage(content="I didn't receive a message to respond to.")]}

    # Prepare messages for the LLM
    llm_messages = list(messages)

    # <<< CHANGE START: More robust system prompt management
    # Check if a system message is already present
    has_system_message = any(isinstance(m, SystemMessage) for m in llm_messages)

    # If it's the start of the chat (no system message), add one.
    if not has_system_message:
        # Check if question is agriculture-related
        agriculture_keywords = [
            'crop', 'farm', 'soil', 'fertilizer', 'pest', 'disease', 'harvest', 'seed',
            'irrigation', 'rainfall', 'agriculture', 'cultivation', 'plant', 'grow',
            'mandi', 'price', 'market', 'weather', 'monsoon', 'organic', 'pesticide',
            'yield', 'land', 'field', 'kerala', 'paddy', 'rice', 'coconut', 'banana',
            'scheme', 'subsidy', 'government', 'profit', 'income', 'cost', 'benefit',
            'loan', 'insurance', 'kisan', 'kissan', 'farmer', 'harvest', 'sow',
            'wheat', 'maize', 'cotton', 'sugarcane', 'vegetable', 'fruit', 'spice',
            'കൃഷി', 'നെല്ല്', 'വളം', 'വിള'  # Malayalam keywords
        ]
        
        query_lower = last_human_msg_content.lower()
        is_agriculture_related = any(keyword in query_lower for keyword in agriculture_keywords)
        
        # Retrieve context with relevance checking
        context, is_relevant, relevance_score = retrieve_context(last_human_msg_content)
        
        language_prompt = f"Your primary language for responding is {language}. Provide answers in {language} unless the user explicitly asks for another."
        
        # Decision logic for answering
        if not is_agriculture_related:
            # Question not related to agriculture
            system_content = f"""You are KrishiGPT, a specialized agricultural advisory assistant for farmers in Kerala. {language_prompt}
            
IMPORTANT: You ONLY answer questions related to agriculture, farming, crops, soil, weather, and rural life in Kerala.
The user asked a question that is not related to agriculture.

Politely inform them that you are specialized in agricultural topics and can only help with:
- Crop cultivation and recommendations
- Soil health and fertilizers
- Pest and disease management
- Weather and climate advice
- Market prices and farming economics
- Irrigation and water management
- Organic farming practices

Ask them to rephrase their question related to farming if they need agricultural guidance."""
        elif context and is_relevant:
            # Have relevant RAG context
            context_prompt = f"Use the following verified agricultural information to answer the question:\n{context}"
            system_content = f"""You are KrishiGPT, a specialized agricultural advisory assistant for farmers in Kerala. {language_prompt}
Be accurate, helpful, and provide practical, actionable advice based STRICTLY on the provided context.
Consider local Kerala conditions and farming practices.

{context_prompt}

You also have access to the following tools — use them when appropriate:
- search_mandi_prices: look up current mandi/market prices for any crop
- search_government_schemes: find government subsidies and schemes for farmers
- estimate_crop_profit: estimate profit/income for growing a crop

IMPORTANT: 
- Answer ONLY using information from the provided context above
- If the context doesn't contain enough information, use the available tools to fetch live data
- Do not make up information
- Be specific and cite details from the context when relevant"""
        else:
            # No relevant RAG context — rely on tools
            system_content = f"""You are KrishiGPT, a specialized agricultural advisory assistant for farmers in Kerala. {language_prompt}

You have access to the following tools — USE THEM to answer the user's agriculture-related question:
- search_mandi_prices(crop_name, state): look up current mandi/market prices for any crop
- search_government_schemes(crop_name, state, farmer_query): find government subsidies and schemes
- estimate_crop_profit(crop_name, area_acres, state): estimate farming profit/income

If the question is about crop prices, call search_mandi_prices.
If the question is about government subsidies or schemes, call search_government_schemes.
If the question is about profit, income, or return from farming, call estimate_crop_profit.
For general agriculture questions, answer from your training knowledge.
Always be practical, concise, and relevant to Kerala farmers."""
        
        system_msg = SystemMessage(content=system_content.strip())
        llm_messages.insert(0, system_msg)
    # <<< CHANGE END

    try:
        response = llm_with_tools.invoke(llm_messages)
        return {"messages": [response]}
    except Exception as e:
        logger.error(f"LLM invoke error: {e}")
        return {"messages": [AIMessage(content=f"Sorry, I encountered an error: {str(e)}")]}

def _route_after_chat(state: ChatState):
    """Route to tool_node if the LLM made tool calls, otherwise end."""
    last_msg = state["messages"][-1]
    if hasattr(last_msg, "tool_calls") and last_msg.tool_calls:
        return "tool_node"
    return END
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
        primary_crop TEXT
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
    
    # Create price alerts table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS price_alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phone_number TEXT NOT NULL,
        crop_name TEXT NOT NULL,
        crop_variety TEXT,
        state TEXT NOT NULL,
        district TEXT NOT NULL,
        target_price REAL NOT NULL,
        alert_type TEXT DEFAULT 'above',
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    print("Table 'price_alerts' created or already exists.")
    
    # Create price history table for tracking
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS price_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        crop_name TEXT NOT NULL,
        crop_variety TEXT,
        state TEXT NOT NULL,
        district TEXT NOT NULL,
        market TEXT,
        min_price REAL,
        max_price REAL,
        modal_price REAL,
        recorded_date DATE NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    print("Table 'price_history' created or already exists.")
    
    # Drop and recreate crop_plans table to ensure correct schema
    cursor.execute("DROP TABLE IF EXISTS crop_plans")
    
    # Create crop_plans table for schedule planning
    cursor.execute("""
    CREATE TABLE crop_plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        state TEXT NOT NULL,
        district TEXT NOT NULL,
        crop_name TEXT NOT NULL,
        variety TEXT,
        area_value REAL,
        area_unit TEXT,
        planting_date DATE NOT NULL,
        current_stage TEXT NOT NULL,
        last_activity_date DATE,
        soil_type TEXT,
        irrigation_type TEXT,
        notification_enabled BOOLEAN DEFAULT 1,
        reminder_days_before TEXT,
        send_on_activity_day BOOLEAN DEFAULT 1,
        notification_time TEXT,
        notification_language TEXT DEFAULT 'English',
        status TEXT DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    print("Table 'crop_plans' created.")

    # Create yield optimizer history table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS yield_optimizer_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT,
        crop_name TEXT NOT NULL,
        state TEXT NOT NULL,
        district TEXT NOT NULL,
        current_yield REAL,
        target_yield_min REAL,
        target_yield_max REAL,
        area_acres REAL,
        soil_type TEXT,
        irrigation_type TEXT,
        season TEXT,
        report_json TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    print("Table 'yield_optimizer_history' created or already exists.")

    setup_conn.commit()
    setup_conn.close()
create_db_and_tables()    
    
graph = StateGraph(ChatState)
graph.add_node("chat_node", chat_node)
graph.add_node("tool_node", ToolNode(_chatbot_tools))
graph.add_edge(START, "chat_node")
graph.add_conditional_edges("chat_node", _route_after_chat, ["tool_node", END])
graph.add_edge("tool_node", "chat_node")
chatbot = graph.compile(checkpointer=checkpointer)


scheduler = BackgroundScheduler()
@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Code to run on startup ---
    print("--- Initializing application ---")
    create_db_and_tables()
    # Ensure DVC-tracked models are present (fetch from remote if configured)
    try:
        ensure_models_available()
    except Exception as e:
        logger.warning(f"Model availability check failed: {e}")
    
    # Schedule the job to run every day at 7:00 AM Kerala time (IST)
    # scheduler.add_job(run_advisory_check, 'cron', hour=19, minute=44, timezone='Asia/Kolkata')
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

# Lightweight health endpoint to verify the app boots on Heroku
@app.get("/health")
def health():
    try:
        return {"status": "ok", "time": datetime.utcnow().isoformat()}
    except Exception:
        # In case something odd happens, never fail health
        return {"status": "ok"}

# -------------------- Pydantic Models --------------------
class MandiPrice(BaseModel):
    market: str
    commodity: str
    min_price: float
    max_price: float
    modal_price: float
    source: str = "AI Web Search"
    arrival_date: str = ""
    search_sources: List[str] = []  # URLs of sources used by AI

class MandiPriceResponse(BaseModel):
    data: List[MandiPrice]
    message: str
    source_url: Optional[str] = None
    sources: List[Dict[str, str]] = []  # List of source titles and URLs

class NotificationRequest(BaseModel):
    activity_name: str
    notify_date: str

class PriceAlertRequest(BaseModel):
    phone_number: str
    crop_name: str
    crop_variety: Optional[str] = None
    state: str
    district: str
    target_price: float
    alert_type: str = "above"  # 'above' or 'below'

class CropInfo(BaseModel):
    crop_name: str
    variety: Optional[str] = None
    area_value: float
    area_unit: str
    planting_date: str
    current_stage: str
    last_activity_date: str
    soil_type: Optional[str] = None
    irrigation_type: Optional[str] = None

class NotificationPreferences(BaseModel):
    enabled: bool = True
    reminder_days_before: List[int] = []
    send_on_activity_day: bool = True
    notification_time: str = "09:00"
    language: str = "English"

class YieldOptimizerRequest(BaseModel):
    crop_name: str
    current_yield: float          # quintals per acre
    area_acres: float
    state: str = "Kerala"
    district: str = ""
    soil_type: str = "Loamy"
    irrigation_type: str = "Rainfed"
    fertilizers_used: str = "Urea only"
    season: str = "Kharif"
    user_id: Optional[str] = None


class CropPlanRequest(BaseModel):
    user_id: str
    state: str
    district: str
    crops: List[CropInfo]
    notification_preferences: NotificationPreferences

class CropPlanResponse(BaseModel):
    message: str
    plan_id: Optional[int] = None

class PriceAlertResponse(BaseModel):
    message: str
    alert_id: int # Expecting "YYYY-MM-DD" format
    
class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    thread_id: str  # Made thread_id mandatory for clarity
    messages: List[Message]
    language: str = "English"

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

@app.get("/available-crops/{state}")
async def get_available_crops(state: str):
    """Get list of available crops for a given state"""
    crops = [
        'rice', 'maize', 'chickpea', 'kidneybeans', 'pigeonpeas',
        'mothbeans', 'mungbean', 'blackgram', 'lentil', 'pomegranate',
        'banana', 'mango', 'grapes', 'watermelon', 'muskmelon', 'apple',
        'orange', 'papaya', 'coconut', 'cotton', 'jute', 'coffee'
    ]
    return {"state": state, "crops": crops}

@app.post("/create-crop-plan", response_model=CropPlanResponse)
def create_crop_plan(request: CropPlanRequest):
    """Create a new crop plan with schedule and notifications"""
    try:
        cursor = conn.cursor()
        plan_ids = []
        
        for crop in request.crops:
            # Convert reminder days list to comma-separated string
            reminder_days_str = ",".join(map(str, request.notification_preferences.reminder_days_before))
            
            cursor.execute("""
                INSERT INTO crop_plans (
                    user_id, state, district, crop_name, variety,
                    area_value, area_unit, planting_date, current_stage,
                    last_activity_date, soil_type, irrigation_type,
                    notification_enabled, reminder_days_before, send_on_activity_day,
                    notification_time, notification_language, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
            """, (
                request.user_id,
                request.state,
                request.district,
                crop.crop_name,
                crop.variety,
                crop.area_value,
                crop.area_unit,
                crop.planting_date,
                crop.current_stage,
                crop.last_activity_date,
                crop.soil_type,
                crop.irrigation_type,
                request.notification_preferences.enabled,
                reminder_days_str,
                request.notification_preferences.send_on_activity_day,
                request.notification_preferences.notification_time,
                request.notification_preferences.language
            ))
            plan_ids.append(cursor.lastrowid)
        
        conn.commit()
        
        return CropPlanResponse(
            message=f"Successfully created crop plan(s) for {len(request.crops)} crop(s)",
            plan_id=plan_ids[0] if plan_ids else None
        )
    
    except Exception as e:
        logger.error(f"Error creating crop plan: {e}")
        raise HTTPException(status_code=500, detail=f"Error creating crop plan: {str(e)}")

@app.get("/get-crop-plan/{user_id}")
def get_crop_plan(user_id: str):
    """Get all active crop plans for a user"""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 
                id, state, district, crop_name, variety, area_value, area_unit,
                planting_date, current_stage, last_activity_date, soil_type,
                irrigation_type, notification_enabled, reminder_days_before,
                send_on_activity_day, notification_time, notification_language,
                status, created_at
            FROM crop_plans
            WHERE user_id = ? AND status = 'active'
            ORDER BY created_at DESC
        """, (user_id,))
        
        rows = cursor.fetchall()
        
        plans = []
        for row in rows:
            plan = {
                "id": row[0],
                "state": row[1],
                "district": row[2],
                "crop_name": row[3],
                "variety": row[4],
                "area_value": row[5],
                "area_unit": row[6],
                "planting_date": row[7],
                "current_stage": row[8],
                "last_activity_date": row[9],
                "soil_type": row[10],
                "irrigation_type": row[11],
                "notification_enabled": bool(row[12]),
                "reminder_days_before": row[13].split(",") if row[13] else [],
                "send_on_activity_day": bool(row[14]),
                "notification_time": row[15],
                "notification_language": row[16],
                "status": row[17],
                "created_at": row[18]
            }
            plans.append(plan)
        
        return {"plans": plans, "count": len(plans)}
    
    except Exception as e:
        logger.error(f"Error fetching crop plans: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching crop plans: {str(e)}")

@app.post("/yield-optimizer")
def yield_optimizer(request: YieldOptimizerRequest):
    """
    Analyzes farmer's current situation and returns a detailed yield
    optimization report with actionable recommendations.
    """
    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY not configured")

    crop = request.crop_name
    state = request.state
    district = request.district or state

    # Tavily searches for context
    search_results = []
    queries = [
        f"how to increase {crop} yield per acre {state} India best practices 2024",
        f"high yielding variety {crop} {state} India recommended",
        f"fertilizer dose recommendation {crop} {state} soil management",
        f"integrated pest management {crop} {state} India",
    ]
    for q in queries:
        try:
            results = _tavily.invoke(q)
            snippets = [r.get("content", "")[:300] for r in (results or [])[:2]]
            search_results.append("\n".join(snippets))
        except Exception:
            search_results.append("")

    web_context = "\n\n---\n\n".join(search_results)

    prompt = f"""You are an expert agricultural advisor for Indian farmers.

Farmer's Details:
- Crop: {crop}
- State: {state}, District: {district}
- Current Yield: {request.current_yield} quintals/acre
- Area: {request.area_acres} acres
- Soil Type: {request.soil_type}
- Irrigation: {request.irrigation_type}
- Fertilizers Used: {request.fertilizers_used}
- Season: {request.season}

Web research data:
{web_context}

Based on the above, generate a comprehensive yield optimization report.
Include realistic INR cost estimates (cost_inr_min, cost_inr_max) for every recommendation based on current Indian market rates.
Respond ONLY with a valid JSON object in this EXACT format (no extra text):
{{
  "target_yield_min": <number, quintals/acre>,
  "target_yield_max": <number, quintals/acre>,
  "yield_gap_percent": <number, % improvement possible>,
  "recommendations": [
    {{
      "title": "<short title>",
      "category": "<Seeds|Fertilizer|Irrigation|Pest Management|Timing|Other>",
      "current_practice": "<what farmer likely does now>",
      "recommended_action": "<specific actionable advice>",
      "implementation_steps": ["<step1>", "<step2>", "<step3>"],
      "expected_yield_gain_percent": <number>,
      "cost_estimate": "<Low/Medium/High>",
      "cost_inr_min": <number, minimum cost in INR per acre>,
      "cost_inr_max": <number, maximum cost in INR per acre>,
      "cost_unit": "<per acre|per season|one-time>",
      "cost_breakup": "<brief cost breakdown e.g. Seeds ₹X + Labour ₹Y>",
      "priority": "<High/Medium/Low>"
    }}
  ],
  "best_varieties": ["<variety1>", "<variety2>", "<variety3>"],
  "financial_impact": {{
    "current_revenue_per_acre": <number in INR>,
    "expected_revenue_per_acre": <number in INR>,
    "net_gain_per_acre": <number in INR>,
    "total_gain_for_farm": <number in INR>,
    "total_investment_per_acre": <number, total INR cost of all recommendations per acre>,
    "roi_percent": <number, (net_gain_per_acre / total_investment_per_acre) * 100>
  }},
  "quick_wins": ["<tip1>", "<tip2>", "<tip3>"],
  "government_schemes": ["<scheme1>", "<scheme2>"]
}}"""

    try:
        _llm = ChatGroq(api_key=groq_api_key, model="llama-3.3-70b-versatile", temperature=0.3)
        response = _llm.invoke([HumanMessage(content=prompt)])
        content = response.content.strip()

        # Extract JSON
        json_match = re.search(r'\{[\s\S]+\}', content)
        if not json_match:
            raise ValueError(f"No JSON in response: {content[:200]}")
        report = json.loads(json_match.group())

        # Save to history
        try:
            hist_conn = sqlite3.connect(db_path)
            hist_conn.execute("""
                INSERT INTO yield_optimizer_history
                (user_id, crop_name, state, district, current_yield, target_yield_min,
                 target_yield_max, area_acres, soil_type, irrigation_type, season, report_json)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                request.user_id, crop, state, district,
                request.current_yield,
                report.get("target_yield_min"), report.get("target_yield_max"),
                request.area_acres, request.soil_type,
                request.irrigation_type, request.season,
                json.dumps(report)
            ))
            hist_conn.commit()
            hist_conn.close()
        except Exception as db_err:
            logger.warning(f"Could not save yield history: {db_err}")

        return {"status": "success", "report": report, "crop": crop, "state": state}

    except Exception as e:
        logger.error(f"Yield optimizer error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/yield-optimizer-history")
def get_yield_history(user_id: str, limit: int = 5):
    """Fetch past yield optimization reports for a user."""
    try:
        hist_conn = sqlite3.connect(db_path)
        rows = hist_conn.execute("""
            SELECT id, crop_name, state, district, current_yield, target_yield_min,
                   target_yield_max, area_acres, season, report_json, created_at
            FROM yield_optimizer_history
            WHERE user_id = ?
            ORDER BY created_at DESC LIMIT ?
        """, (user_id, limit)).fetchall()
        hist_conn.close()
        history = []
        for row in rows:
            try:
                report = json.loads(row[9]) if row[9] else {}
            except Exception:
                report = {}
            history.append({
                "id": row[0], "crop_name": row[1], "state": row[2],
                "district": row[3], "current_yield": row[4],
                "target_yield_min": row[5], "target_yield_max": row[6],
                "area_acres": row[7], "season": row[8],
                "report": report, "created_at": row[10]
            })
        return {"history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/detect-soil")
async def detect_soil(image: UploadFile = File(...)):
    """Detect soil type from uploaded image using Groq Vision (Llama 4 Scout)."""
    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY not configured")
    
    try:
        # Read image
        img_bytes = await image.read()
        b64_image = base64.b64encode(img_bytes).decode("utf-8")
        
        # Determine MIME type
        mime = "image/png" if image.filename.lower().endswith(".png") else "image/jpeg"
        
        # Call Groq Vision API
        groq_client = GroqClient(api_key=groq_api_key)
        response = groq_client.chat.completions.create(
            model="meta-llama/llama-4-scout-17b-16e-instruct",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64_image}"}},
                    {"type": "text", "text": (
                        "You are an expert agricultural soil analyst for India. "
                        "Analyze this soil image and identify the soil type. "
                        "Return ONLY this exact format:\n"
                        "SOIL_TYPE | CONFIDENCE% | ONE_LINE_REASON\n"
                        "SOIL_TYPE must be one of: Sandy, Clay, Loamy, Laterite, Red Soil, Black Soil, Alluvial"
                    )}
                ]
            }],
            max_tokens=120
        )
        
        result = response.choices[0].message.content.strip()
        parts = [p.strip() for p in result.split("|")]
        
        return {
            "soilType": parts[0] if parts else "Loamy",
            "confidence": parts[1] if len(parts) > 1 else "N/A",
            "reason": parts[2] if len(parts) > 2 else "Analysis complete"
        }
        
    except Exception as e:
        logger.error(f"Soil detection error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to detect soil type: {str(e)}")


@app.get("/mandi-prices", response_model=MandiPriceResponse)
def get_mandi_prices(arrival_date: date, district: str, commodity: str, market: Optional[str] = None):
    """
    Uses Groq LLM + Tavily web search to find current mandi prices.
    Returns prices along with source URLs for transparency.
    """
    groq_api_key = os.getenv("GROQ_API_KEY")
    tavily_api_key = os.getenv("TAVILY_API_KEY")
    if not groq_api_key:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY is not configured.")
    if not tavily_api_key:
        raise HTTPException(status_code=500, detail="TAVILY_API_KEY is not configured.")

    os.environ["TAVILY_API_KEY"] = tavily_api_key
    today = arrival_date.strftime("%d %B %Y")
    location = f"{market}, {district}" if market else district

    search_tool = TavilySearchResults(max_results=5, tavily_api_key=tavily_api_key)
    llm = ChatGroq(api_key=groq_api_key, model="llama-3.3-70b-versatile", temperature=0)
    llm_with_tools = llm.bind_tools([search_tool])

    messages = [
        SystemMessage(content=(
            f"You are a helpful assistant that finds current mandi/wholesale market crop prices in India.\n"
            f"Today's date is {today}.\n"
            "Use the search tool to find the LATEST and MOST RECENT mandi prices for the given crop and location.\n"
            "Search for prices from TODAY or the most recent available data (within last 7 days).\n"
            "After searching, respond ONLY with a valid JSON object — no extra text — in this exact format:\n"
            '{"min_price": <lowest price as number>, "max_price": <highest price as number>, '
            '"modal_price": <average/modal price as number>, "market": "<market or source name>"}\n'
            "Prices must be in INR per Quintal (100 kg). Use your best estimate if exact data is unavailable."
        )),
        HumanMessage(content=f"Find the LATEST and MOST RECENT mandi prices for {commodity} in {location}, India. Search for prices as of {today} or the most recent available data.")
    ]

    # Track sources from search results
    search_sources = []
    source_details = []

    try:
        response = llm_with_tools.invoke(messages)
        messages.append(response)

        if response.tool_calls:
            for tool_call in response.tool_calls:
                tool_result = search_tool.invoke(tool_call["args"])
                
                # Extract source URLs from Tavily results
                if isinstance(tool_result, list):
                    for result in tool_result:
                        if isinstance(result, dict):
                            url = result.get('url', '')
                            title = result.get('title', result.get('content', '')[:50] + '...')
                            if url:
                                search_sources.append(url)
                                source_details.append({
                                    'title': title,
                                    'url': url
                                })
                
                messages.append({
                    "role": "tool",
                    "content": str(tool_result),
                    "tool_call_id": tool_call["id"]
                })
            final_response = llm.invoke(messages)
        else:
            final_response = response

        content = final_response.content.strip()
        logger.info(f"LLM mandi response: {content}")

        json_match = re.search(r'\{[^{}]+\}', content, re.DOTALL)
        if not json_match:
            raise HTTPException(status_code=500, detail=f"AI did not return structured price data. Response: {content}")

        price_data = json.loads(json_match.group())
        result = MandiPrice(
            market=str(price_data.get("market", f"{district} Mandi")),
            commodity=commodity,
            min_price=float(price_data.get("min_price", 0)),
            max_price=float(price_data.get("max_price", 0)),
            modal_price=float(price_data.get("modal_price", 0)),
            source="AI Web Search (Groq + Tavily)",
            arrival_date=today,
            search_sources=search_sources[:5]  # Limit to first 5 sources
        )
        
        return MandiPriceResponse(
            data=[result],
            message=f"AI-searched prices for {commodity} in {location} as of {today}. Lowest: ₹{result.min_price}, Avg: ₹{result.modal_price}, Highest: ₹{result.max_price} per Quintal.",
            sources=source_details[:5]  # Return source details
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in LLM mandi prices: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error fetching prices via AI search: {str(e)}")


@app.post("/price-alert")
def create_price_alert(request: PriceAlertRequest):
    """Create a new price alert for a farmer."""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO price_alerts 
            (phone_number, crop_name, crop_variety, state, district, target_price, alert_type)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            request.phone_number,
            request.crop_name,
            request.crop_variety,
            request.state,
            request.district,
            request.target_price,
            request.alert_type
        ))
        conn.commit()
        alert_id = cursor.lastrowid
        
        return PriceAlertResponse(
            message=f"Price alert created! You'll be notified when {request.crop_name} reaches ₹{request.target_price}/quintal.",
            alert_id=alert_id
        )
    except Exception as e:
        logger.error(f"Error creating price alert: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/price-alerts/{phone_number}")
def get_price_alerts(phone_number: str):
    """Get all active price alerts for a phone number."""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, crop_name, crop_variety, state, district, target_price, alert_type, created_at
            FROM price_alerts
            WHERE phone_number = ? AND is_active = 1
            ORDER BY created_at DESC
        """, (phone_number,))
        
        alerts = []
        for row in cursor.fetchall():
            alerts.append({
                "id": row[0],
                "crop_name": row[1],
                "crop_variety": row[2],
                "state": row[3],
                "district": row[4],
                "target_price": row[5],
                "alert_type": row[6],
                "created_at": row[7]
            })
        
        return {"alerts": alerts}
    except Exception as e:
        logger.error(f"Error fetching price alerts: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/price-alert/{alert_id}")
def delete_price_alert(alert_id: int):
    """Deactivate a price alert."""
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE price_alerts SET is_active = 0 WHERE id = ?", (alert_id,))
        conn.commit()
        return {"message": "Price alert deleted successfully"}
    except Exception as e:
        logger.error(f"Error deleting price alert: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/save-price-history")
def save_price_history(data: dict):
    """Save historical price data."""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO price_history 
            (crop_name, crop_variety, state, district, market, min_price, max_price, modal_price, recorded_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get('crop_name'),
            data.get('crop_variety'),
            data.get('state'),
            data.get('district'),
            data.get('market'),
            data.get('min_price'),
            data.get('max_price'),
            data.get('modal_price'),
            data.get('recorded_date')
        ))
        conn.commit()
        return {"message": "Price history saved successfully"}
    except Exception as e:
        logger.error(f"Error saving price history: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/price-history/{crop_name}")
def get_price_history(crop_name: str, district: str, days: int = 365):
    """Get historical price data for a crop."""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT recorded_date, min_price, max_price, modal_price, market
            FROM price_history
            WHERE crop_name = ? AND district = ?
            AND recorded_date >= date('now', '-' || ? || ' days')
            ORDER BY recorded_date DESC
        """, (crop_name, district, days))
        
        history = []
        for row in cursor.fetchall():
            history.append({
                "date": row[0],
                "min_price": row[1],
                "max_price": row[2],
                "modal_price": row[3],
                "market": row[4]
            })
        
        # Calculate yearly statistics
        if history:
            min_prices = [h['min_price'] for h in history if h['min_price']]
            max_prices = [h['max_price'] for h in history if h['max_price']]
            modal_prices = [h['modal_price'] for h in history if h['modal_price']]
            
            stats = {
                "year_low": min(min_prices) if min_prices else 0,
                "year_high": max(max_prices) if max_prices else 0,
                "year_avg": sum(modal_prices) / len(modal_prices) if modal_prices else 0
            }
        else:
            stats = {"year_low": 0, "year_high": 0, "year_avg": 0}
        
        return {"history": history, "statistics": stats}
    except Exception as e:
        logger.error(f"Error fetching price history: {e}")
        raise HTTPException(status_code=500, detail=str(e))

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
        # Invoke the chatbot with only the new message and the language preference
        # The checkpointer will load the previous messages for this thread_id automatically
        response = chatbot.invoke(
            {
                'messages': [new_message_converted],
                'language': request.language
            }, 
            config=CONFIG
        )
        
        # The graph's response contains the new AI message(s).
        # We find the last AIMessage, which is our reply.
        ai_reply = None
        for msg in reversed(response['messages']):
            if isinstance(msg, AIMessage):
                ai_reply = {"role": "assistant", "content": msg.content}
                break
        
        if ai_reply:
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
async def voice_query(file: UploadFile = File(...), language: str = Form("en")):
    """
    Accepts a voice query (audio file), transcribes it, and returns RAG chatbot answer.
    """
    try:
        # Save uploaded audio to temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as temp_audio:
            shutil.copyfileobj(file.file, temp_audio)
            temp_audio_path = temp_audio.name

        # Map language codes to full names and language codes for Google Speech Recognition
        lang_mapping = {
            "en": ("English", "en-US"),
            "ml": ("Malayalam", "ml-IN"),
            "hi": ("Hindi", "hi-IN"),
            "te": ("Telugu", "te-IN"),
            "ta": ("Tamil", "ta-IN"),
            "English": ("English", "en-US"),
            "Malayalam": ("Malayalam", "ml-IN"),
            "Hindi": ("Hindi", "hi-IN"),
            "Telugu": ("Telugu", "te-IN"),
            "Tamil": ("Tamil", "ta-IN")
        }
        
        lang_name, lang_code = lang_mapping.get(language, ("English", "en-US"))

        # Transcribe audio
        recognizer = sr.Recognizer()
        with sr.AudioFile(temp_audio_path) as source:
            audio_data = recognizer.record(source)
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
        if retriever and index_name in pc.list_indexes().names():
            index = pc.Index(index_name)
            stats = index.describe_index_stats()
            processed_chunks = stats.get('total_vector_count', 0)
        
        return ProcessingStatusResponse(total_documents=total_docs, processed_chunks=processed_chunks)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))




@app.post("/api/predict-disease/")
async def predict_disease(file: UploadFile = File(...)):
    try:
        # Ensure model exists at runtime (supports Heroku where model isn't in slug)
        try:
            ensure_models_available()
        except Exception as _e:
            logger.warning(f"Model availability check failed just before prediction: {_e}")

        model_path = os.path.join("model", "model8.keras")
        if not os.path.exists(model_path):
            raise HTTPException(
                status_code=503,
                detail=(
                    "File not found: filepath=model/model8.keras. Set MODEL8_URL as a Heroku Config Var "
                    "to a direct download link (e.g., GitHub Release/S3/Dropbox) so the server can fetch it."
                ),
            )

        temp_file_path = f"temp_{file.filename}"
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        pipeline = PredictionPipeline(temp_file_path)
        result = pipeline.predict()

        os.remove(temp_file_path)
        
        # Ensure result has the expected structure
        if result and isinstance(result, list) and "image" in result[0]:
            return {"prediction": result[0]["image"], "probabilities": result[0].get("probabilities")}
        else:
            return {"error": "Prediction result in unexpected format."}
            
    except Exception as e:
        logger.error(f"Prediction error: {e}")
        # Clean up temp file in case of error
        if 'temp_file_path' in locals() and os.path.exists(temp_file_path):
            os.remove(temp_file_path)
        raise HTTPException(status_code=500, detail=str(e))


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

class ConversationSummaryRequest(BaseModel):
    messages: list
    disliked_message: str
    farmer_name: str = ""
    farmer_district: str = ""

@app.post("/generate-conversation-summary")
def generate_conversation_summary(request: ConversationSummaryRequest):
    """Generate an AI summary of a disliked conversation for officer review."""
    try:
        conversation_text = "\n".join([
            f"{'Farmer' if m.get('role') == 'user' else 'AI'}: {m.get('content', '')}"
            for m in request.messages
        ])

        prompt = f"""You are a senior agricultural supervisor reviewing a farmer's chat with an AI assistant.

Farmer: {request.farmer_name or 'Unknown'}
District: {request.farmer_district or 'Unknown'}

CONVERSATION:
{conversation_text}

The farmer was dissatisfied with this specific AI response:
"{request.disliked_message}"

Please provide a structured review report with:
1. **Conversation Summary** – What the farmer was asking about
2. **What went wrong** – Why the AI response was unsatisfactory
3. **Knowledge Gap** – What correct information should have been given
4. **Recommended Officer Action** – What the officer should reply to the farmer
5. **Training Note** – How the AI should learn from this for future responses

Keep it concise and actionable for a field officer."""

        client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=800,
            temperature=0.3
        )
        summary = completion.choices[0].message.content
        return {"status": "success", "summary": summary}
    except Exception as e:
        logger.error(f"Summary generation error: {e}")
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



# -------------------- Voice Chat Endpoint --------------------
# ─── Groq Whisper STT ─────────────────────────────────────────────────────────

# Language name → Whisper ISO 639-1 code
WHISPER_LANG_MAP = {
    "Hindi": "hi",
    "Malayalam": "ml",
    "Tamil": "ta",
    "Telugu": "te",
    "Kannada": "kn",
    "Bengali": "bn",
    "Punjabi": "pa",
    "English": "en",
}

# ─── Vosk offline STT (Hindi + English) ───────────────────────────────────────
_VOSK_MODELS_DIR = os.path.join(os.path.dirname(__file__), "vosk_models")
_VOSK_MODEL_PATHS = {
    "Hindi":   os.path.join(_VOSK_MODELS_DIR, "vosk-model-small-hi-0.22"),
    "English": os.path.join(_VOSK_MODELS_DIR, "vosk-model-small-en-in-0.4"),
}
_vosk_models: dict = {}   # cached after first load

def _get_vosk_model(language_name: str):
    """Load (and cache) a Vosk model. Returns None if not available."""
    if language_name not in _VOSK_MODEL_PATHS:
        return None
    if language_name in _vosk_models:
        return _vosk_models[language_name]
    path = _VOSK_MODEL_PATHS[language_name]
    if not os.path.isdir(path):
        logger.warning(f"Vosk model path not found: {path}")
        return None
    try:
        from vosk import Model, KaldiRecognizer, SetLogLevel
        SetLogLevel(-1)  # silence vosk logs
        model = Model(path)
        _vosk_models[language_name] = model
        logger.info(f"Vosk model loaded for {language_name}")
        return model
    except Exception as e:
        logger.error(f"Failed to load Vosk model for {language_name}: {e}")
        return None

def _vosk_transcribe(wav_bytes: bytes, language_name: str) -> str | None:
    """Transcribe 16kHz mono 16-bit WAV with Vosk. Returns None on failure."""
    model = _get_vosk_model(language_name)
    if model is None:
        return None
    try:
        from vosk import KaldiRecognizer
        import wave, json as _json
        with io.BytesIO(wav_bytes) as wav_io:
            with wave.open(wav_io, "rb") as wf:
                if wf.getnchannels() != 1 or wf.getsampwidth() != 2:
                    logger.warning("Vosk: expected mono 16-bit WAV")
                    return None
                rec = KaldiRecognizer(model, wf.getframerate())
                rec.SetWords(True)
                results = []
                while True:
                    data = wf.readframes(4000)
                    if not data:
                        break
                    rec.AcceptWaveform(data)
                final = _json.loads(rec.FinalResult())
                text = final.get("text", "").strip()
                logger.info(f"Vosk [{language_name}]: {text!r}")
                return text
    except Exception as e:
        logger.error(f"Vosk transcription error: {e}")
        return None

def _whisper_transcribe(audio_bytes: bytes, filename: str, lang_code: str) -> str:
    """Transcribe with Groq Whisper. Raises on failure."""
    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY not configured")
    client = GroqClient(api_key=groq_api_key)
    transcription = client.audio.transcriptions.create(
        file=(filename, audio_bytes),
        model="whisper-large-v3-turbo",
        language=lang_code,
        response_format="text",
    )
    text = transcription if isinstance(transcription, str) else transcription.text
    logger.info(f"Whisper [{lang_code}]: {text!r}")
    return text.strip()

@app.post("/voice-stt")
async def voice_stt(
    audio: UploadFile = File(...),
    language_name: str = Form("Hindi"),
):
    """
    Accepts a WAV (16kHz mono 16-bit) from browser AudioContext capture.
    Uses Vosk offline STT for Hindi/English; Groq Whisper for all others.
    """
    audio_bytes = await audio.read()
    if len(audio_bytes) < 500:
        return {"transcript": "", "engine": "none"}

    # ── Try Vosk first for supported languages ──────────────────────────────
    if language_name in _VOSK_MODEL_PATHS:
        try:
            text = _vosk_transcribe(audio_bytes, language_name)
            if text is not None:
                return {"transcript": text, "engine": "vosk"}
        except Exception as e:
            logger.warning(f"Vosk failed, falling back to Whisper: {e}")

    # ── Groq Whisper fallback ────────────────────────────────────────────────
    lang_code = WHISPER_LANG_MAP.get(language_name, "hi")
    filename = audio.filename or "audio.wav"
    try:
        text = _whisper_transcribe(audio_bytes, filename, lang_code)
        return {"transcript": text, "engine": "whisper"}
    except Exception as e:
        logger.error(f"All STT failed: {e}")
        raise HTTPException(status_code=500, detail=f"STT failed: {e}")


class VoiceChatRequest(BaseModel):
    text: str
    conversation_history: List[Dict] = []   # [{"role": "user"|"assistant", "content": "..."}]
    language_name: str = "Hindi"
    user_id: str = "guest"

@app.post("/voice-chat")
def voice_chat(request: VoiceChatRequest):
    """
    Voice assistant endpoint with RAG context.
    Retrieves relevant knowledge from Pinecone, then generates a short spoken response.
    """
    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY not configured")

    # ── RAG: retrieve relevant context from Pinecone ──────────────────────────
    rag_context, is_relevant, score = retrieve_context(request.text)
    context_block = ""
    if is_relevant and rag_context:
        # Trim context so it doesn't blow up the prompt — 400 chars is enough for voice
        trimmed = rag_context[:400].rsplit(" ", 1)[0]
        context_block = f"\n\nRELEVANT KNOWLEDGE (use this to answer accurately):\n{trimmed}"
        logger.info(f"Voice RAG hit (score={score:.3f}): {len(rag_context)} chars")
    else:
        logger.info(f"Voice RAG miss (score={score:.3f}), using LLM-only")

    system_prompt = f"""You are KrishiMitra, a friendly voice assistant for Indian farmers.{context_block}

STRICT RULES:
- Always respond ONLY in {request.language_name} language
- Use VERY simple words that an illiterate farmer can understand when read aloud
- Keep response to 2-3 SHORT sentences MAXIMUM — this plays as audio, not text
- If RELEVANT KNOWLEDGE is provided above, base your answer on it; do not invent facts
- Be warm and respectful
- Topics: crops, soil, weather, fertilizers, pests, market prices, government schemes
- Never use bullet points, headers, or any formatting — speak naturally
- Respond as if talking, not writing"""

    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(request.conversation_history[-6:])
    messages.append({"role": "user", "content": request.text})

    try:
        _llm = ChatGroq(api_key=groq_api_key, model="llama-3.3-70b-versatile", temperature=0.7)
        lc_messages = []
        for m in messages:
            if m["role"] == "system":
                lc_messages.append(SystemMessage(content=m["content"]))
            elif m["role"] == "user":
                lc_messages.append(HumanMessage(content=m["content"]))
            else:
                lc_messages.append(AIMessage(content=m["content"]))
        response = _llm.invoke(lc_messages)
        return {
            "response": response.content.strip(),
            "rag_used": is_relevant,
        }
    except Exception as e:
        logger.error(f"Voice chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ─── gTTS text-to-speech ──────────────────────────────────────────────────────

GTTS_LANG_MAP = {
    "Hindi":     "hi",
    "Malayalam": "ml",
    "Tamil":     "ta",
    "Telugu":    "te",
    "Kannada":   "kn",
    "Bengali":   "bn",
    "Punjabi":   "pa",
    "English":   "en",
}

class VoiceTTSRequest(BaseModel):
    text: str
    language_name: str = "Hindi"

@app.post("/voice-tts")
def voice_tts(request: VoiceTTSRequest):
    """
    Convert text to speech using gTTS and return base64-encoded MP3.
    Supports all major Indian languages.
    """
    try:
        from gtts import gTTS
        lang_code = GTTS_LANG_MAP.get(request.language_name, "hi")
        tts = gTTS(text=request.text, lang=lang_code, slow=False)
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        audio_b64 = base64.b64encode(buf.read()).decode("utf-8")
        return {"audio_b64": audio_b64, "mime": "audio/mpeg"}
    except Exception as e:
        logger.error(f"TTS error: {e}")
        raise HTTPException(status_code=500, detail=f"TTS failed: {e}")


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("backend:app", host="0.0.0.0", port=port)
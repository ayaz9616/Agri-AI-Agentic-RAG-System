from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, TypedDict, Annotated, Dict
import uuid, sqlite3, shutil, os
import tempfile
import json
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
from langchain_community.tools.tavily_search import TavilySearchResults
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
    llm = _DummyLLM()

# -------------------- LangGraph Setup --------------------
class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    # Keep track of language per-thread
    language: str 

def retrieve_context(query: str) -> str:
    if retriever is None: return ""
    try:
        docs = retriever.get_relevant_documents(query)
        return "\n\n".join([doc.page_content for doc in docs])
    except Exception as e:
        logger.error(f"Error retrieving context: {e}")
        return ""

def chat_node(state: ChatState):
    messages = state['messages']
    language = state.get('language', 'English') # Default to English
    
    # Get the last human message for context retrieval
    last_human_msg_content = ""
    if messages and isinstance(messages[-1], HumanMessage):
        last_human_msg_content = messages[-1].content
    
    if not last_human_msg_content:
        return {"messages": [AIMessage(content="I didn't receive a message to respond to.")]}

    # Prepare messages for the LLM
    llm_messages = list(messages)

    # <<< CHANGE START: More robust system prompt management
    # Check if a system message is already present
    has_system_message = any(isinstance(m, SystemMessage) for m in llm_messages)

    # If it's the start of the chat (no system message), add one.
    if not has_system_message:
        context = retrieve_context(last_human_msg_content)
        
        context_prompt = f"Use the following context to answer: {context}" if context else ""
        language_prompt = f"Your primary language for responding is {language}. Provide answers in {language} unless the user explicitly asks for another."

        system_content = f"""You are a helpful agricultural advisory assistant for farmers in Kerala. {language_prompt}
Be accurate, helpful, and provide practical, actionable advice. Consider local Kerala conditions.
If you don't know the answer, say so.
{context_prompt}"""
        
        system_msg = SystemMessage(content=system_content.strip())
        llm_messages.insert(0, system_msg)
    # <<< CHANGE END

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

    setup_conn.commit()
    setup_conn.close()
create_db_and_tables()    
    
graph = StateGraph(ChatState)
graph.add_node("chat_node", chat_node)
graph.add_edge(START, "chat_node")
graph.add_edge("chat_node", END)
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



if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("backend:app", host="0.0.0.0", port=port)
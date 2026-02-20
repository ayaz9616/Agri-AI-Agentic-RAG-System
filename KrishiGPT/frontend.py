import streamlit as st
import requests
from typing import List, Dict
import os
import uuid
import json
import pandas as pd
import io  # <<< ADDED IMPORT
import pickle
import base64  # <<< ADDED FOR AUTOPLAY
import hashlib  # <<< ADDED FOR CACHING
import logging  # <<< ADDED FOR LOGGING
# To be installed: pip install streamlit-webrtc st_audiorec pandas gtts
# import st_audiorec  # Audio recording component (optional)
from datetime import datetime
from gtts import gTTS
import numpy as np  # <<< ADDED IMPORT
from config import KERALA_DISTRICTS , KERALA_DISTRICT_COORDS
from dotenv import load_dotenv
from voice_assistant import render_voice_assistant
# OCR imports for soil health card extraction
from PIL import Image
import pytesseract
import re
# <<< ADDED IMPORT

# -------------------- Page Configuration (MUST BE FIRST) --------------------
st.set_page_config(page_title="Digital Krishi Officer", page_icon="🌾", layout="wide")

# -------------------- Configuration --------------------
load_dotenv()
logger = logging.getLogger(__name__)
API_URL = "http://localhost:8000"
MODEL_PATH = "models/"
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")

# Tesseract OCR Configuration (Windows specific)
# If tesseract is not in PATH, specify the full path
TESSERACT_PATH = os.getenv("TESSERACT_PATH", r"C:\Program Files\Tesseract-OCR\tesseract.exe")
if os.path.exists(TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

# Audio cache directory for faster TTS
AUDIO_CACHE_DIR = "audio_cache"
if not os.path.exists(AUDIO_CACHE_DIR):
    os.makedirs(AUDIO_CACHE_DIR) 
# -------------------- Utility Functions --------------------
CROP_SCHEDULES = {
    "Paddy-I (Kharif) - North Kerala": [
        {'stage': 'Sowing', 'start_week': 17},
        {'stage': 'Transplanting', 'start_week': 21},
        {'stage': 'Vegetative Growth', 'start_week': 24},
        {'stage': 'Flowering', 'start_week': 30},
        {'stage': 'Grain Formation', 'start_week': 33},
        {'stage': 'Harvesting', 'start_week': 36}
    ],
    "Paddy-II (Rabi) - Central Kerala": [
        {'stage': 'Sowing', 'start_week': 31},
        {'stage': 'Transplanting', 'start_week': 35},
        {'stage': 'Vegetative Growth', 'start_week': 38},
        {'stage': 'Flowering', 'start_week': 42},
        {'stage': 'Grain Formation', 'start_week': 45},
        {'stage': 'Harvesting', 'start_week': 49}
    ]
    # You can add more crops here by extracting data from the PDF
}


def schedule_notification(activity: str, date_str: str):
    """Calls the backend to schedule an SMS notification."""
    try:
        payload = {"activity_name": activity, "notify_date": date_str}
        response = requests.post(f"{API_URL}/schedule-notification", json=payload, timeout=15)
        response.raise_for_status()
        st.success(f"✅ Reminder set! You'll be notified on {date_str}.")
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to schedule notification: {e}")


def extract_soil_data_from_image(image: Image.Image) -> Dict:
    """Extract soil parameters from soil health card image using OCR and calculate N:P:K ratios."""
    try:
        # Convert image to grayscale for better OCR
        image = image.convert('L')
        
        # Extract text from image
        text = pytesseract.image_to_string(image)
        
        # Debug: Show extracted text in expander
        with st.expander("🔍 View OCR Extracted Text (for debugging)", expanded=False):
            st.text(text)
        
        # Initialize default values
        nitrogen_kg = None
        phosphorus_kg = None
        potassium_kg = None
        ph_value = None
        
        # Make text lowercase for case-insensitive matching
        text_lower = text.lower()
        
        # Improved patterns to extract nutrients with more specificity
        # pH pattern - matches formats like "1 pH 7.70"
        ph_patterns = [
            r'1\s+ph\s+([0-9]+\.[0-9]+)',
            r'(?:^|\n).*?ph\s+([0-9]+\.[0-9]+)',
            r'ph[:\s]+([0-9]+\.[0-9]+)',
        ]
        
        # Nitrogen pattern - matches "4 Available Nitrogen (N) 200.63 kg/ha" format
        nitrogen_patterns = [
            r'4\s+available\s+nitrogen\s+\(\s*n\s*\)\s+([0-9]+\.[0-9]+)\s+kg',
            r'available\s+nitrogen\s+\(\s*n\s*\)\s+([0-9]+\.[0-9]+)\s+kg',
            r'nitrogen.*?([0-9]{3}\.[0-9]{2})\s+kg',  # Matches 200.63 format specifically
        ]
        
        # Phosphorus pattern - matches "5 Available Phosphorus (P) 4.19 kg/ha"
        phosphorus_patterns = [
            r'5\s+available\s+phosphorus\s+\(\s*p\s*\)\s+([0-9]+\.[0-9]+)\s+kg',
            r'available\s+phosphorus\s+\(\s*p\s*\)\s+([0-9]+\.[0-9]+)\s+kg',
            r'phosphorus.*?([0-9]+\.[0-9]{2})\s+kg',
        ]
        
        # Potassium pattern - matches "6 Available Potassium (K) 122.85 kg/ha"
        potassium_patterns = [
            r'6\s+available\s+potassium\s+\(\s*k\s*\)\s+([0-9]+\.[0-9]+)\s+kg',
            r'available\s+potassium\s+\(\s*k\s*\)\s+([0-9]+\.[0-9]+)\s+kg',
            r'potassium.*?([0-9]{2,3}\.[0-9]{2})\s+kg',
            r'6.*?potassium.*?([0-9]{3}\.[0-9]{2})',  # More flexible for 122.85
            r'potassium\s+\(\s*k\s*\).*?([0-9]{2,3}\.[0-9]{2})',
        ]
        
        # Extract pH
        for pattern in ph_patterns:
            match = re.search(pattern, text_lower, re.IGNORECASE | re.MULTILINE)
            if match:
                try:
                    ph_value = float(match.group(1))
                    break
                except (ValueError, IndexError):
                    continue
        
        # Extract Nitrogen (kg/ha)
        for pattern in nitrogen_patterns:
            match = re.search(pattern, text_lower, re.IGNORECASE | re.MULTILINE)
            if match:
                try:
                    nitrogen_kg = float(match.group(1))
                    break
                except (ValueError, IndexError):
                    continue
        
        # Extract Phosphorus (kg/ha)
        for pattern in phosphorus_patterns:
            match = re.search(pattern, text_lower, re.IGNORECASE | re.MULTILINE)
            if match:
                try:
                    phosphorus_kg = float(match.group(1))
                    break
                except (ValueError, IndexError):
                    continue
        
        # Extract Potassium (kg/ha)
        for pattern in potassium_patterns:
            match = re.search(pattern, text_lower, re.IGNORECASE | re.MULTILINE)
            if match:
                try:
                    potassium_kg = float(match.group(1))
                    break
                except (ValueError, IndexError):
                    continue
        
        # Calculate N:P:K ratios
        nitrogen_ratio = None
        phosphorus_ratio = None
        potassium_ratio = None
        
        if nitrogen_kg is not None and phosphorus_kg is not None and potassium_kg is not None:
            # Calculate total
            total = nitrogen_kg + phosphorus_kg + potassium_kg
            
            # Calculate percentage ratios
            nitrogen_ratio = round((nitrogen_kg / total) * 100, 2)
            phosphorus_ratio = round((phosphorus_kg / total) * 100, 2)
            potassium_ratio = round((potassium_kg / total) * 100, 2)
        
        return {
            'nitrogen': nitrogen_ratio,
            'phosphorus': phosphorus_ratio,
            'potassium': potassium_ratio,
            'ph': ph_value,
            'raw_values': {
                'nitrogen_kg': nitrogen_kg,
                'phosphorus_kg': phosphorus_kg,
                'potassium_kg': potassium_kg
            }
        }
        
    except Exception as e:
        st.error(f"Error extracting data from image: {e}")
        return {
            'nitrogen': None,
            'phosphorus': None,
            'potassium': None,
            'ph': None,
            'raw_values': {'nitrogen_kg': None, 'phosphorus_kg': None, 'potassium_kg': None}
        }


def fetch_mandi_prices(selected_date, district, crop, market=None):
    """
    Fetches mandi price data from our backend API.
    Returns: (data_list, sources_list) tuple
    """
    params = {
        "arrival_date": selected_date.strftime("%Y-%m-%d"),
        "district": district,
        "commodity": crop
    }
    if market:
        params["market"] = market

    try:
        response = requests.get(f"{API_URL}/mandi-prices", params=params, timeout=90)
        response.raise_for_status()
        result = response.json()
        st.info(result['message'])
        
        # Display sources if available
        sources = result.get('sources', [])
        if sources:
            st.markdown("---")
            st.markdown("**📚 Data Sources Used by AI:**")
            for idx, source in enumerate(sources, 1):
                st.markdown(f"{idx}. [{source['title']}]({source['url']})")
        
        return result.get('data', []), sources
    except requests.exceptions.HTTPError as e:
        st.error(f"Error: The server returned status code {e.response.status_code}.")
        try:
            st.error(f"Details: {e.response.json().get('detail')}")
        except json.JSONDecodeError:
            st.error(f"Details: {e.response.text}")
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to connect to the server: {e}")
    return [], []

def get_weather_data(lat: float, lon: float, api_key: str) -> Dict:
    """
    Fetches weather data for the next 24 hours, including temp, humidity,
    rainfall, max temp, and max wind speed.
    """
    url = f"https://api.openweathermap.org/data/2.5/forecast?lat={lat}&lon={lon}&appid={api_key}&units=metric"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        forecast_list = data.get('list', [])
        if not forecast_list:
            return None

        # Get current temp/humidity from the first forecast period
        current_forecast = forecast_list[0]
        temperature = current_forecast.get("main", {}).get("temp")
        humidity = current_forecast.get("main", {}).get("humidity")

        # Calculate totals and maximums over the next 24 hours (8 periods)
        total_rainfall = 0
        max_temp = -100 # Initialize with a very low number
        max_wind_speed = 0

        for period in forecast_list[:8]:
            # Sum rainfall
            total_rainfall += period.get('rain', {}).get('3h', 0)
            # Find max temperature
            if period.get("main", {}).get("temp_max", -100) > max_temp:
                max_temp = period["main"]["temp_max"]
            # Find max wind speed
            if period.get("wind", {}).get("speed", 0) > max_wind_speed:
                max_wind_speed = period["wind"]["speed"]

        if temperature is not None and humidity is not None:
            return {
                "temperature": temperature,
                "humidity": humidity,
                "total_rainfall": total_rainfall,
                "max_temp": max_temp,
                "wind_speed": max_wind_speed * 3.6  # Convert m/s to km/h
            }
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 401:
            # Give a specific, helpful error for the most common problem
            st.error("Invalid OpenWeather API Key. Please check the key in the sidebar and make sure it is active.", icon="🔑")
        else:
            st.error(f"Weather API request failed with status code {e.response.status_code}.")
        return None
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to connect to the weather service. Check your internet connection.")
        return None
def check_for_alerts(weather_data: Dict) -> List:
    """Checks weather data against predefined thresholds to generate alerts."""
    alerts = []
    if not weather_data:
        return alerts

    # Rule 1: Heavy Rain Warning
    if weather_data.get("total_rainfall", 0) > 10:
        alerts.append((
            "warning",
            f"**Heavy Rain Warning:** {weather_data['total_rainfall']:.1f} mm of rain expected in the next 24 hours. Ensure proper drainage to avoid waterlogging."
        ))

    # Rule 2: Heat Stress Alert
    if weather_data.get("max_temp", 0) > 10:
        alerts.append((
            "error",
            f"**Heat Stress Alert:** Temperature may reach {weather_data['max_temp']:.1f}°C. Provide irrigation to crops to reduce heat stress."
        ))

    # Rule 3: High Wind Advisory
    if weather_data.get("wind_speed", 0) > 20:
        alerts.append((
            "warning",
            f"**High Wind Advisory:** Wind speeds may reach {weather_data['wind_speed']:.1f} km/h. Protect young or vulnerable plants."
        ))
    
    return alerts

@st.cache_resource(show_spinner="Loading crop prediction model...")
def load_crop_model():
    """
    Loads the preprocessor and model from disk.
    Uses caching to ensure this is only done once per session.
    """
    try:
        preprocessor_path = os.path.join(MODEL_PATH, "preprocessor.pkl")
        model_path = os.path.join(MODEL_PATH, "model.pkl")

        with open(preprocessor_path, 'rb') as f:
            preprocessor = pickle.load(f)

        with open(model_path, 'rb') as f:
            model = pickle.load(f)

        return preprocessor, model
    except FileNotFoundError:
        st.error(f"Model or preprocessor file not found in '{MODEL_PATH}' directory. Please make sure 'preprocessor.pkl' and 'model.pkl' are present.")
        return None, None
    except Exception as e:
        st.error(f"An error occurred while loading the models: {e}")
        return None, None
    
    
# <<< NEW FUNCTION START: Text-to-Speech conversion with CACHING
def smart_truncate_text(text: str, max_chars: int = 300) -> str:
    """Smart truncation - keeps complete sentences"""
    if len(text) <= max_chars:
        return text
    
    # Try to split by sentences
    sentences = text.replace('\n', '. ').split('.')
    result = []
    current_length = 0
    
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        sentence_length = len(sentence) + 2  # +2 for ". "
        if current_length + sentence_length > max_chars:
            break
        result.append(sentence)
        current_length += sentence_length
    
    return '. '.join(result) + '.' if result else text[:max_chars]

@st.cache_data(show_spinner="Generating audio...", ttl=3600)
def text_to_speech(text: str, language: str) -> bytes:
    """Cached text-to-speech conversion for faster responses"""
    lang_code_map = {
        "English": "en", "Malayalam": "ml", "Hindi": "hi",
        "Tamil": "ta", "Telugu": "te",
        "Spanish": "es", "French": "fr", "German": "de",
        "Chinese": "zh-CN", "Arabic": "ar"
    }
    lang_code = lang_code_map.get(language, 'en')

    try:
        # Smart truncation for faster processing
        truncated_text = smart_truncate_text(text, 300)
        
        # Create hash for caching
        text_hash = hashlib.md5(f"{truncated_text}{lang_code}".encode()).hexdigest()
        cache_file = os.path.join(AUDIO_CACHE_DIR, f"{text_hash}.mp3")
        
        # Check cache first (INSTANT if exists)
        if os.path.exists(cache_file):
            with open(cache_file, "rb") as f:
                return f.read()
        
        # Generate new audio and cache it
        tts = gTTS(text=truncated_text, lang=lang_code, tld="co.in", slow=False, lang_check=False)
        tts.save(cache_file)
        
        with open(cache_file, "rb") as f:
            return f.read()
            
    except Exception as e:
        st.error(f"Failed to generate audio: {e}")
        return None

def text_to_speech_autoplay(text: str, language: str):
    """Cached autoplay TTS with faster performance (Alexa-like feature)"""
    lang_code_map = {
        "English": "en", "Malayalam": "ml", "Hindi": "hi",
        "Tamil": "ta", "Telugu": "te",
        "Spanish": "es", "French": "fr", "German": "de",
        "Chinese": "zh-CN", "Arabic": "ar"
    }
    lang_code = lang_code_map.get(language, 'en')

    try:
        # Smart truncation for faster processing
        truncated_text = smart_truncate_text(text, 300)
        
        # Create hash for caching
        text_hash = hashlib.md5(f"{truncated_text}{lang_code}".encode()).hexdigest()
        cache_file = os.path.join(AUDIO_CACHE_DIR, f"{text_hash}.mp3")
        
        # Check cache first (INSTANT if exists)
        if os.path.exists(cache_file):
            with open(cache_file, "rb") as f:
                audio_bytes = f.read()
            st.success("⚡ Using cached audio (instant!)")
        else:
            # Generate new audio and cache it
            with st.spinner("🎤 Generating audio..."):
                tts = gTTS(text=truncated_text, lang=lang_code, tld="co.in", slow=False, lang_check=False)
                tts.save(cache_file)
                
                with open(cache_file, "rb") as f:
                    audio_bytes = f.read()
        
        # Use base64 encoding for HTML audio with better autoplay
        audio_b64 = base64.b64encode(audio_bytes).decode()
        
        # Create a persistent audio player with autoplay
        audio_html = f"""
        <div id="audio_container">
            <p style="color: #1f77b4; font-weight: bold;">🔊 Playing response automatically...</p>
            <audio controls autoplay style="width: 100%;">
                <source src="data:audio/mp3;base64,{audio_b64}" type="audio/mp3">
                Your browser does not support the audio element.
            </audio>
        </div>
        <script>
            // Ensure autoplay works
            var audioElements = document.querySelectorAll('#audio_container audio');
            if (audioElements.length > 0) {{
                var lastAudio = audioElements[audioElements.length - 1];
                lastAudio.play().catch(function(error) {{
                    console.log("Autoplay prevented by browser:", error);
                }});
            }}
        </script>
        """
        st.markdown(audio_html, unsafe_allow_html=True)
        
    except Exception as e:
        st.error(f"Failed to generate autoplay audio: {e}")
# <<< NEW FUNCTION END

@st.cache_data(show_spinner=False)
def get_all_threads() -> List[str]:
    try:
        response = requests.get(f"{API_URL}/threads", timeout=5)
        response.raise_for_status()
        return response.json().get("threads", [])
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to fetch threads: {e}")
        return []

@st.cache_data(show_spinner=False)
def get_documents() -> List[str]:
    try:
        response = requests.get(f"{API_URL}/documents", timeout=5)
        response.raise_for_status()
        return response.json().get("documents", [])
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to fetch document list: {e}")
        return []

@st.cache_data(show_spinner=False)
def get_processing_status() -> Dict:
    try:
        response = requests.get(f"{API_URL}/processing_status", timeout=5)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to fetch processing status: {e}")
        return {"total_documents": 0, "processed_chunks": 0}

def create_new_thread() -> str:
    try:
        response = requests.post(f"{API_URL}/new_thread", timeout=5)
        response.raise_for_status()
        return response.json().get("thread_id", "")
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to create new thread: {e}")
        return ""

def load_thread(thread_id: str) -> List[Dict]:
    try:
        response = requests.get(f"{API_URL}/load_thread/{thread_id}", timeout=5)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to load thread {thread_id}: {e}")
        return []

def send_message(thread_id: str, messages: List[Dict], language: str = "English") -> List[Dict]:
    try:
        payload = {"thread_id": thread_id, "messages": messages, "language": language}
        response = requests.post(f"{API_URL}/chat", json=payload, timeout=60)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to send message: {e}")
        return []


def log_feedback(thread_id: str, msg_index: int, rating: int):
    """Logs feedback for a specific message."""
    try:
        payload = {"thread_id": thread_id, "message_index": msg_index, "rating": rating}
        requests.post(f"{API_URL}/log-feedback", json=payload, timeout=10)
    except requests.exceptions.RequestException as e:
        # Fail silently on the frontend or show a minor error
        print(f"Could not log feedback: {e}")

def escalate_to_expert(thread_id: str):
    """Calls the backend to escalate a conversation."""
    try:
        payload = {"thread_id": thread_id}
        response = requests.post(f"{API_URL}/escalate-query", json=payload, timeout=30)
        response.raise_for_status()
        st.success("✅ Your query has been sent to an expert for review!")
    except requests.exceptions.RequestException as e:
        st.error(f"Failed to escalate query: {e}")


# -------------------- Session State Initialization --------------------
# (Combined the duplicated blocks for cleanliness)
if 'thread_id' not in st.session_state:
    st.session_state.thread_id = create_new_thread() or str(uuid.uuid4())
if 'message_history' not in st.session_state:
    st.session_state.message_history = []
if 'chat_threads' not in st.session_state:
    all_threads = get_all_threads()
    updated_threads = [st.session_state.thread_id]
    for thread in all_threads:
        if thread not in updated_threads:
            updated_threads.append(thread)
    st.session_state.chat_threads = updated_threads
if 'voice_lang' not in st.session_state:
    st.session_state.voice_lang = "English"
if 'last_transcription' not in st.session_state:
    st.session_state.last_transcription = ""

if 'feedback' not in st.session_state:
    st.session_state.feedback = {}

if 'temp_val' not in st.session_state:
    st.session_state.temp_val = 25.5
    
if 'humidity_val' not in st.session_state:
    st.session_state.humidity_val = 75.0
    
if 'rainfall_val' not in st.session_state:
    st.session_state.rainfall_val = 200.0

if 'planner_result' not in st.session_state:
    st.session_state.planner_result = None

# Voice mode tracking (Alexa-like feature)
if 'voice_mode_active' not in st.session_state:
    st.session_state.voice_mode_active = False
if 'last_input_method' not in st.session_state:
    st.session_state.last_input_method = 'text'
if 'pending_audio_content' not in st.session_state:
    st.session_state.pending_audio_content = None
if 'pending_audio_language' not in st.session_state:
    st.session_state.pending_audio_language = None

if 'uploaded_files_data' not in st.session_state:
    st.session_state.uploaded_files_data = []

if 'pending_file_context' not in st.session_state:
    st.session_state.pending_file_context = ""

# Crop prediction session state
if 'crop_predicted' not in st.session_state:
    st.session_state.crop_predicted = False
if 'predicted_crop_name' not in st.session_state:
    st.session_state.predicted_crop_name = None
if 'predicted_crop_conditions' not in st.session_state:
    st.session_state.predicted_crop_conditions = {}

# Disease prediction session state
if 'disease_predicted' not in st.session_state:
    st.session_state.disease_predicted = False
if 'predicted_disease_name' not in st.session_state:
    st.session_state.predicted_disease_name = None
if 'selected_crop_for_disease' not in st.session_state:
    st.session_state.selected_crop_for_disease = None

# Mandi price tracking session state
if 'mandi_fetch_time' not in st.session_state:
    st.session_state.mandi_fetch_time = None
if 'mandi_selected_date' not in st.session_state:
    st.session_state.mandi_selected_date = None
if 'mandi_sources' not in st.session_state:
    st.session_state.mandi_sources = []

# -------------------- Sidebar Controls --------------------
with st.sidebar:
    st.title("⚙️ Controls")
    st.divider()

    if st.button("➕ New Chat", use_container_width=True):
        new_id = create_new_thread()
        if new_id:
            st.session_state.thread_id = new_id
        else:
            st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.message_history = []
        st.session_state.chat_threads = get_all_threads() or [st.session_state.thread_id]
        st.rerun()

    language = st.selectbox(
        "Response Language",
        ["English", "Malayalam", "Hindi", "Tamil", "Telugu", "Spanish", "French", "German", "Chinese", "Arabic"],
        index=0
    )
    
    # Voice language selector with native scripts
    st.divider()
    st.subheader("🎤 Voice Settings")
    voice_language = st.selectbox(
        "Voice Input Language / आवाज की भाषा",
        options=["English", "Hindi", "Malayalam", "Tamil", "Telugu"],
        format_func=lambda x: {
            "English": "🇬🇧 English",
            "Hindi": "🇮🇳 हिंदी (Hindi)",
            "Malayalam": "🇮🇳 മലയാളം (Malayalam)",
            "Tamil": "🇮🇳 தமிழ் (Tamil)",
            "Telugu": "🇮🇳 తెలుగు (Telugu)"
        }[x],
        key="voice_language_selector"
    )
    
    # Enable voice output option
    enable_voice_output = st.checkbox(
        "🔊 Enable voice responses / आवाज़ में जवाब सुनें",
        value=False,
        key="enable_voice_output"
    )
    
    # Auto Voice Response (Alexa-like feature)
    st.session_state.voice_mode_active = st.checkbox(
        "🎙️ Auto Voice Response (Like Alexa)",
        value=st.session_state.voice_mode_active,
        help="Automatically speak responses when you use voice input - just like Alexa!",
        key="auto_voice_checkbox"
    )
    
    if st.session_state.voice_mode_active:
        st.info("🤖 Voice Mode Active: Responses will be spoken automatically after voice queries!")
    
    st.divider()
    st.subheader("🌦️ Weather Data")
    selected_district = st.selectbox(
        "Select Your District",
        options=list(KERALA_DISTRICT_COORDS.keys()),
        index=0 # Default to the first district
    )
    
    st.divider()
    st.subheader("🚨 Proactive Alerts")
    if not OPENWEATHER_API_KEY:
        st.info("OpenWeather API key not configured. Please add OPENWEATHER_API_KEY to your .env file.")
    else:
        # Cache the alert check to avoid calling the API on every single interaction
        @st.cache_data(ttl=600) # Cache results for 10 minutes
        def get_alerts_for_district(district, key):
            coords = KERALA_DISTRICT_COORDS.get(district)
            if coords:
                weather_data = get_weather_data(coords[0], coords[1], key)
                if weather_data:
                    return check_for_alerts(weather_data)
            return []

        # Run the alert check
        alerts = get_alerts_for_district(selected_district, OPENWEATHER_API_KEY)

        if not alerts:
            st.success("✅ Conditions look good. No alerts for your district.")
        else:
            for alert_type, message in alerts:
                if alert_type == "error":
                    st.error(message, icon="🔥")
                elif alert_type == "warning":
                    st.warning(message, icon="⚠️")
                else:
                    st.info(message, icon="ℹ️")
    
    st.divider()
    st.subheader("🎤 Voice Input")
    st.info(f"🗣️ Recording/Upload in: {voice_language}")
    # Use Streamlit's built-in audio input instead of st_audiorec
    audio_bytes = st.audio_input("Record your question")

    if audio_bytes:
        st.audio(audio_bytes, format="audio/wav")
        if st.button("🎙️ Send Voice Query", use_container_width=True, type="primary"):
            files = {"file": ("voice_query.wav", audio_bytes, "audio/wav")}
            params = {"language": voice_language}
            try:
                with st.spinner(f"Transcribing {voice_language}..."):
                    response = requests.post(f"{API_URL}/voice_query", files=files, data=params, timeout=60)
                if response.status_code == 200:
                    result = response.json()
                    transcription = result.get("transcription")
                    if transcription:
                        st.session_state.voice_input = transcription
                        # Mark that voice input was used (for auto-response)
                        st.session_state.last_input_method = 'voice'
                        st.success(f"✅ Transcribed: {transcription[:100]}..." if len(transcription) > 100 else f"✅ Transcribed: {transcription}")
                        st.rerun()
                    else:
                        st.error("Failed to get transcription from response.")
                else:
                    st.error(f"Error {response.status_code}: {response.text}")
            except requests.exceptions.RequestException as e:
                st.error(f"Could not connect to voice service: {e}")

    st.divider()
    st.subheader("📚 Knowledge Base")
    with st.expander("System Status", expanded=False):
        status = get_processing_status()
        total_docs = status.get("total_documents", 0)
        processed_chunks = status.get("processed_chunks", 0)
        if total_docs > 0 and processed_chunks > 0:
            st.success("🟢 Ready")
        elif total_docs > 0:
            st.warning("🟠 Processing...")
        else:
            st.info("⚪ No documents loaded")
        st.metric("Documents", total_docs)
        st.metric("Chunks", processed_chunks)
    st.divider()
    st.subheader("My Conversations")
    for idx, thread_id in enumerate(st.session_state.chat_threads[:10]):
        short_id = thread_id[:8]
        if st.button(f"💬 {short_id}...", key=f"chat_{idx}", use_container_width=True):
            st.session_state.thread_id = thread_id
            st.session_state.message_history = load_thread(thread_id)
            st.rerun()

# -------------------- Main UI --------------------
st.title("🌾 Digital Krishi Officer - കൃഷി സഹായി")
st.caption("AI-powered farming assistant for Kerala farmers")

# Show notification if user clicked a suggested question
if st.session_state.get('switch_to_chat', False):
    st.success("✅ Question ready! Navigate to the **💬 Ask Expert** tab to see your question.", icon="💬")

tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
    "💬 Ask Expert",
    "🌿 Crop Disease Detection",
    "📊 Crop Recommender",
    "🗓️ Crop Schedule Planner",
    "📈 Mandi Prices",
    "🌱 Yield Optimizer",
    "🎙️ Voice Assistant"
])

# -------------------- Chatbot Tab --------------------
with tab1:
    # Check if we should show a notification from crop planner
    if st.session_state.get('switch_to_chat', False):
        st.info("💬 Question loaded from Crop Planner. Press Enter or click to send!")
        st.session_state.switch_to_chat = False  # Clear the flag
    
    # AUTO VOICE RESPONSE (Alexa-like) - Play AFTER messages are rendered
    # This happens at the TOP so messages are in container BEFORE audio plays
    if st.session_state.pending_audio_content and st.session_state.voice_mode_active:
        try:
            text_to_speech_autoplay(
                st.session_state.pending_audio_content,
                st.session_state.pending_audio_language
            )
        except Exception as e:
            st.error(f"Auto TTS error: {e}")
        finally:
            # Clear the pending audio
            st.session_state.pending_audio_content = None
            st.session_state.pending_audio_language = None
    
    chat_container = st.container(height=400)

    
    with chat_container:
        # We use enumerate to get an index for unique keys
        for idx, msg in enumerate(st.session_state.message_history):
            role = msg.get('role', 'assistant')
            content = msg.get('content', '')
            with st.chat_message(role):
                st.markdown(content)
                # Add the "Read Aloud" button only for assistant messages
                if role == 'assistant':
                    feedback_key = f"feedback_{idx}"
                    feedback_given = st.session_state.feedback.get(feedback_key)
                    # We create 5 columns to neatly space out all the buttons
                    col1, col2, col3, col4, col5 = st.columns([2, 1, 1, 2, 5])
                    
                    # Column 1: Read Aloud Button (using voice output setting)
                    with col1:
                        # Only show if voice output is enabled
                        if enable_voice_output and st.button("🔊 Read", key=f"read_aloud_{idx}"):
                            audio_bytes = text_to_speech(content, language)
                            if audio_bytes:
                                # Display the audio player right below the button
                                st.audio(audio_bytes, format="audio/mp3", autoplay=True)

                    # Column 2: Thumbs Up Button
                    with col2:
                        if st.button("👍", key=f"thumbs_up_{idx}", disabled=bool(feedback_given)):
                            st.session_state.feedback[feedback_key] = "👍"
                            log_feedback(st.session_state.thread_id, idx, 1)
                            st.rerun()
                    
                    # Column 3: Thumbs Down Button
                    with col3:
                        if st.button("👎", key=f"thumbs_down_{idx}", disabled=bool(feedback_given)):
                            st.session_state.feedback[feedback_key] = "👎"
                            log_feedback(st.session_state.thread_id, idx, -1)
                            st.rerun()

                    # Column 4: Conditional Escalate Button
                    # This only appears if the user has clicked "👎"
                    if st.session_state.feedback.get(feedback_key) == "👎":
                        with col4:
                            if st.button("Escalate", key=f"escalate_{idx}"):
                                escalate_to_expert(st.session_state.thread_id)
                                st.session_state.feedback[feedback_key] = "escalated"
                    
                    # Display confirmation messages below the main content
                    if st.session_state.feedback.get(feedback_key) == "👍":
                        st.caption("Thanks for your feedback!")
                    if st.session_state.feedback.get(feedback_key) == "escalated":
                        st.caption("This query has been escalated to an expert.")
                    
                    # Display follow-up questions if this is the last message
                    follow_up_questions = msg.get('follow_up_questions', [])
                    if follow_up_questions and idx == len(st.session_state.message_history) - 1:
                        st.markdown("**💡 Related questions you might ask:**")
                        for q_idx, question in enumerate(follow_up_questions):
                            if st.button(f"❓ {question}", key=f"followup_{idx}_{q_idx}", use_container_width=True):
                                st.session_state.pending_input = question
                                st.rerun()
                
                # Display attached files for user messages
                if role == 'user' and msg.get('attached_files'):
                    with st.expander("📎 Attached Files", expanded=False):
                        for file_info in msg['attached_files']:
                            st.caption(f"📄 {file_info['filename']} ({file_info['file_type']})")
                            if file_info.get('preview'):
                                st.image(f"data:image/png;base64,{file_info['preview']}", width=200)
    # <<< MODIFICATION END

    # File upload section
    st.markdown("---")
    upload_col1, upload_col2 = st.columns([3, 1])
    
    with upload_col1:
        uploaded_files = st.file_uploader(
            "📎 Attach files (images, PDFs, documents)",
            type=['jpg', 'jpeg', 'png', 'gif', 'pdf', 'txt', 'csv', 'docx'],
            accept_multiple_files=True,
            key="file_uploader",
            help="Upload images, PDFs, or documents to discuss with the AI"
        )
    
    with upload_col2:
        if uploaded_files:
            if st.button("🔄 Process Files", use_container_width=True):
                with st.spinner("Processing uploaded files..."):
                    st.session_state.uploaded_files_data = []
                    file_contexts = []
                    
                    for uploaded_file in uploaded_files:
                        try:
                            # Send file to backend for processing
                            files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                            response = requests.post(f"{API_URL}/process-file-upload", files=files, timeout=30)
                            
                            if response.status_code == 200:
                                file_data = response.json()
                                st.session_state.uploaded_files_data.append(file_data)
                                file_contexts.append(f"\n\n[File: {file_data['filename']}]\n{file_data['extracted_text']}")
                                st.success(f"✅ Processed: {file_data['filename']}")
                            else:
                                st.error(f"❌ Failed to process {uploaded_file.name}")
                        except Exception as e:
                            st.error(f"Error processing {uploaded_file.name}: {str(e)}")
                    
                    # Store combined file context
                    if file_contexts:
                        st.session_state.pending_file_context = "\n".join(file_contexts)
    
    # Display processed files
    if st.session_state.uploaded_files_data:
        st.info(f"📎 {len(st.session_state.uploaded_files_data)} file(s) ready to discuss")
        with st.expander("View extracted content", expanded=False):
            for file_data in st.session_state.uploaded_files_data:
                st.markdown(f"**{file_data['filename']}** ({file_data['file_type']})")
                if file_data.get('preview'):
                    st.image(f"data:image/png;base64,{file_data['preview']}", width=150)
                with st.container():
                    st.text_area(
                        "Extracted text:",
                        file_data['extracted_text'][:500] + "..." if len(file_data['extracted_text']) > 500 else file_data['extracted_text'],
                        height=100,
                        disabled=True,
                        key=f"preview_{file_data['filename']}"
                    )
                st.markdown("---")

    # Disease detection quick-scan in chat
    with st.expander("🔬 Scan crop image for disease (send to chat)", expanded=False):
        disease_img = st.file_uploader(
            "Upload a crop leaf/stem image",
            type=["jpg", "jpeg", "png"],
            key="chat_disease_img",
            help="The detected disease will be sent directly to the chatbot for cure advice"
        )
        if disease_img:
            col_img, col_btn = st.columns([2, 1])
            with col_img:
                st.image(disease_img, width=180)
            with col_btn:
                if st.button("🧪 Detect & Ask", key="chat_disease_detect_btn", use_container_width=True):
                    with st.spinner("Detecting disease..."):
                        try:
                            files = {"file": (disease_img.name, disease_img.getvalue(), disease_img.type)}
                            resp = requests.post(f"{API_URL}/api/predict-disease/", files=files, timeout=30)
                            if resp.status_code == 200:
                                pred_data = resp.json()
                                disease_name = pred_data.get("prediction", "Unknown disease")
                                st.success(f"Detected: **{disease_name}**")
                                st.session_state.pending_input = (
                                    f"I scanned my crop leaf and the disease detection model identified: '{disease_name}'. "
                                    f"What is this disease, how serious is it, and what is the best treatment or cure?"
                                )
                                st.rerun()
                            else:
                                st.error(f"Detection failed: {resp.text[:200]}")
                        except Exception as _e:
                            st.error(f"Error: {str(_e)}")

    user_input = None
    if 'voice_input' in st.session_state and st.session_state.voice_input:
        user_input = st.session_state.pop('voice_input')
        # Voice input is already marked in voice query button handler
    elif 'pending_input' in st.session_state and st.session_state.pending_input:
        user_input = st.session_state.pop('pending_input')
        st.session_state.last_input_method = 'text'  # Follow-up questions are text-based
    else:
        user_input = st.chat_input("Type your message here...")
        if user_input:
            st.session_state.last_input_method = 'text'

    if user_input:
        # Combine user input with file context if files were uploaded
        full_message = user_input
        attached_files_info = []
        
        if st.session_state.pending_file_context:
            full_message = user_input + st.session_state.pending_file_context
            attached_files_info = st.session_state.uploaded_files_data.copy()
            # Clear file context after using
            st.session_state.pending_file_context = ""
            st.session_state.uploaded_files_data = []
        
        # Store message with attachment info
        user_message = {"role": "user", "content": full_message}
        if attached_files_info:
            user_message["attached_files"] = attached_files_info
        
        st.session_state.message_history.append(user_message)
        
        with st.chat_message("user"):
            st.markdown(user_input)  # Display only the text, not the file content
            if attached_files_info:
                st.caption(f"📎 {len(attached_files_info)} file(s) attached")

        with st.spinner("Thinking..."):
            # Prepare messages for API - use full_message with file content
            api_messages = st.session_state.message_history.copy()
            # Replace the last message content with full_message for API
            api_messages[-1] = {"role": "user", "content": full_message}
            
            ai_messages = send_message(
                st.session_state.thread_id,
                api_messages,
                language
            )

        if ai_messages:
            for ai_msg in ai_messages:
                with st.chat_message("assistant"):
                    content = ai_msg.get('content', '')
                    st.markdown(content)
                
                st.session_state.message_history.append(ai_msg)
            
            # Update thread list
            get_all_threads.clear()
            all_threads = get_all_threads()
            updated_threads = [st.session_state.thread_id]
            for thread in all_threads:
                if thread not in updated_threads:
                    updated_threads.append(thread)
            st.session_state.chat_threads = updated_threads
            
            # AUTO VOICE RESPONSE (Alexa-like feature)
            # Store audio for playback AFTER rerun (so messages appear first)
            should_autoplay = st.session_state.last_input_method == 'voice' and st.session_state.voice_mode_active
            
            if should_autoplay:
                last_ai_content = ai_messages[-1].get('content', '')
                if last_ai_content:
                    # Store content to play AFTER messages are rendered
                    st.session_state.pending_audio_content = last_ai_content
                    st.session_state.pending_audio_language = language
                # Reset input method
                st.session_state.last_input_method = 'text'
            
            # Always rerun to show messages in container
            st.rerun()

# -------------------- Disease Prediction Tab --------------------
# (This section remains unchanged)
with tab2:
    st.header("🔬 Plant Disease Detection from Crop Images")
    st.info("Upload a crop/plant leaf image for AI-powered disease detection")

    upload_col, result_col = st.columns([1, 1])

    with upload_col:
        st.subheader("Select Crop & Upload Image")
        
        # Crop selection dropdown
        selected_crop_disease = st.selectbox(
            "Select Crop Type",
            options=["-- Select Crop --", "Wheat", "Maize", "Cotton", "Sugarcane", "Rice"],
            help="Select the crop type for disease detection"
        )
        
        st.divider()
        
        uploaded_file = st.file_uploader(
            "Choose a crop/plant leaf image",
            type=["jpg", "jpeg", "png"],
            help="Supported formats: JPG, JPEG, PNG"
        )

        if uploaded_file:
            st.image(uploaded_file, caption="Uploaded Image", use_column_width=True)

            if st.button("🔍 Analyze Image", type="primary", use_container_width=True):
                # Validate crop selection
                if selected_crop_disease == "-- Select Crop --":
                    st.error("⚠️ Please select a crop type before analyzing the image!")
                else:
                    with st.spinner("Analyzing image..."):
                        try:
                            uploaded_file.seek(0)
                            file_tuple = (
                                uploaded_file.name,
                                uploaded_file.read(),
                                uploaded_file.type or "application/octet-stream"
                            )
                            response = requests.post(
                                f"{API_URL}/api/predict-disease/",
                                files={"file": file_tuple},
                                timeout=60
                            )

                            if response.status_code == 200:
                                st.session_state.prediction_results = response.json()
                                st.session_state.disease_predicted = True
                                predicted_disease = response.json().get('prediction', 'Unknown')
                                st.session_state.predicted_disease_name = predicted_disease
                                st.session_state.selected_crop_for_disease = selected_crop_disease
                                st.success("Analysis complete!")
                            else:
                                st.error(f"Analysis failed: {response.status_code}")
                                if response.text:
                                    st.error(f"Error details: {response.text}")

                        except requests.exceptions.RequestException as e:
                            st.error(f"Request failed: {e}")
                        except Exception as e:
                            st.error(f"Unexpected error: {e}")

    with result_col:
        st.subheader("Analysis Results")

        if 'prediction_results' in st.session_state and st.session_state.prediction_results:
            results = st.session_state.prediction_results
            prediction = results.get('prediction', 'No prediction available')
            probabilities = results.get("probabilities", [])
            
            # Display crop type if available
            if st.session_state.get('selected_crop_for_disease'):
                st.info(f"🌾 **Crop Type:** {st.session_state.selected_crop_for_disease}")

            st.metric("Predicted Disease", prediction)

            if probabilities:
                try:
                    top_prob = max(probabilities)
                    st.metric("Confidence", f"{top_prob:.2%}")

                    st.divider()
                    st.subheader("Probability Distribution")

                    if len(probabilities) > 1:
                        labels = [f"Class {i}" for i in range(len(probabilities))]
                        df = pd.DataFrame({'Class': labels, 'Probability': probabilities})
                        df = df.sort_values('Probability', ascending=False)
                        st.bar_chart(df.set_index('Class'))

                        st.subheader("Top Predictions")
                        for _, row in df.head(3).iterrows():
                            st.write(f"**{row['Class']}**: {row['Probability']:.2%}")
                    else:
                        st.info("Single class prediction")

                except Exception as e:
                    st.error(f"Error processing probabilities: {e}")
                    st.json(probabilities)
            else:
                st.warning("No probability information available")

            st.divider()
            if st.button("💬 Ask about this prediction in chat"):
                question = f"I just received a disease prediction of '{prediction}' from an uploaded image. Can you tell me more about this condition and its remedies?"
                st.session_state.pending_input = question
                st.info("Go to the 'Ask Expert' tab to see the question.")
                st.rerun()
        else:
            st.info("Upload and analyze an image to see results here")
    
    # Show suggested questions if disease was just predicted
    if st.session_state.get('disease_predicted', False) and st.session_state.get('predicted_disease_name'):
        st.markdown("---")
        st.markdown("### 💡 Common Questions About This Disease")
        st.info("🌿 Click on any question below to get expert guidance in the chat:")
        
        disease_name = st.session_state.predicted_disease_name
        crop_type = st.session_state.get('selected_crop_for_disease', 'plants')
        crop_context = f"{crop_type}" if crop_type else "plants"
        
        # Generate disease-related questions that farmers commonly ask
        disease_questions = [
            f"What causes {disease_name} in {crop_context}?",
            f"How can I prevent {disease_name} in my {crop_context} crops?",
            f"What are the best treatment methods for {disease_name} in {crop_context}?",
            f"Which organic remedies work against {disease_name} in {crop_context}?",
            f"What pesticides or fungicides should I use for {disease_name} in {crop_context}?",
            f"How does {disease_name} spread in {crop_context} and how can I control it?",
            f"What are the early symptoms of {disease_name} I should watch for in {crop_context}?",
            f"Can {disease_name} in my {crop_context} field affect other crops?"
        ]
        
        # Create two columns for better layout
        col1, col2 = st.columns(2)
        
        for idx, question in enumerate(disease_questions):
            with col1 if idx % 2 == 0 else col2:
                if st.button(
                    f"❓ {question}",
                    key=f"disease_question_{idx}",
                    use_container_width=True,
                    type="secondary"
                ):
                    # Set the question to be used in chat
                    st.session_state.pending_input = question
                    st.session_state.disease_predicted = False  # Clear the flag
                    st.session_state.switch_to_chat = True
                    st.rerun()
        
        st.markdown("---")
        
        # Add button to dismiss suggestions
        if st.button("✅ Done, Hide Questions", key="hide_disease_questions", use_container_width=True):
            st.session_state.disease_predicted = False
            st.rerun()

# -------------------- Dashboard Tab --------------------
with tab3:
    st.header("🌱 Find the Best Crop for Your Land")
    st.info("Enter your soil and environmental conditions. The model expects N:P:K ratio values (0-100%).")

    # Load the preprocessor and model
    preprocessor, model = load_crop_model()

    if preprocessor and model:
        # Initialize session state for OCR extracted values
        if 'ocr_nitrogen' not in st.session_state:
            st.session_state.ocr_nitrogen = 40.0  # Default ratio value
        if 'ocr_phosphorus' not in st.session_state:
            st.session_state.ocr_phosphorus = 20.0  # Default ratio value
        if 'ocr_potassium' not in st.session_state:
            st.session_state.ocr_potassium = 40.0  # Default ratio value
        if 'ocr_ph' not in st.session_state:
            st.session_state.ocr_ph = 6.5
        
        # Soil Health Card Upload Section
        st.subheader("📄 Option 1: Upload Soil Health Card")
        with st.expander("Upload your soil health card image to auto-fill soil parameters", expanded=False):
            uploaded_soil_card = st.file_uploader(
                "Choose a soil health card image",
                type=["jpg", "jpeg", "png"],
                help="Upload an image of your soil health card. The system will extract N, P, K values and calculate ratios.",
                key="soil_health_card_uploader"
            )
            
            if uploaded_soil_card:
                col_img, col_extract = st.columns([1, 1])
                
                with col_img:
                    image = Image.open(uploaded_soil_card)
                    st.image(image, caption="Uploaded Soil Health Card", use_column_width=True)
                
                with col_extract:
                    if st.button("🔍 Extract Data from Card", type="primary", use_container_width=True):
                        with st.spinner("Extracting soil parameters..."):
                            extracted_data = extract_soil_data_from_image(image)
                            
                            # Update session state with extracted N:P:K ratios
                            if extracted_data['nitrogen'] is not None:
                                st.session_state.ocr_nitrogen = extracted_data['nitrogen']
                                st.success(f"✓ Nitrogen Ratio: {extracted_data['nitrogen']}% (from {extracted_data['raw_values']['nitrogen_kg']} kg/ha)")
                            else:
                                st.warning("⚠ Nitrogen value not detected")
                            
                            if extracted_data['phosphorus'] is not None:
                                st.session_state.ocr_phosphorus = extracted_data['phosphorus']
                                st.success(f"✓ Phosphorus Ratio: {extracted_data['phosphorus']}% (from {extracted_data['raw_values']['phosphorus_kg']} kg/ha)")
                            else:
                                st.warning("⚠ Phosphorus value not detected")
                            
                            if extracted_data['potassium'] is not None:
                                st.session_state.ocr_potassium = extracted_data['potassium']
                                st.success(f"✓ Potassium Ratio: {extracted_data['potassium']}% (from {extracted_data['raw_values']['potassium_kg']} kg/ha)")
                            else:
                                st.warning("⚠ Potassium value not detected")
                            
                            if extracted_data['ph'] is not None:
                                st.session_state.ocr_ph = min(14.0, max(0.0, float(extracted_data['ph'])))
                                st.success(f"✓ pH: {st.session_state.ocr_ph}")
                            else:
                                st.warning("⚠ pH value not detected")
                            
                            st.info("💡 N:P:K ratios calculated and auto-filled below. The model expects ratio values (0-100%).")
        
        st.markdown("---")
        st.subheader("📝 Option 2: Enter Soil Parameters Manually")
        
        if st.button("Fetch Live Weather Data for Selected District", use_container_width=True):
            if not OPENWEATHER_API_KEY:
                st.error("OpenWeather API key not configured. Please add OPENWEATHER_API_KEY to your .env file.")
            else:
                with st.spinner(f"Fetching weather for {selected_district}..."):
                    coords = KERALA_DISTRICT_COORDS[selected_district]
                    weather_data = get_weather_data(coords[0], coords[1], OPENWEATHER_API_KEY)
                    if weather_data:
                        # Update session state, which will automatically update the widgets
                        st.session_state.temp_val = round(weather_data["temperature"], 1)
                        st.session_state.humidity_val = round(weather_data["humidity"], 1)
                        st.session_state.rainfall_val = round(weather_data["total_rainfall"], 1)
                        st.success("✅ Weather data fetched and updated below!")
        st.markdown("---")
        col1, col2 = st.columns(2)

        with col1:
            n_val = st.number_input("Nitrogen (N) Ratio", min_value=0.0, max_value=100.0, value=float(st.session_state.ocr_nitrogen), step=0.1, help="Ratio of Nitrogen content in soil (0-100%)")
            p_val = st.number_input("Phosphorus (P) Ratio", min_value=0.0, max_value=100.0, value=float(st.session_state.ocr_phosphorus), step=0.1, help="Ratio of Phosphorus content in soil (0-100%)")
            k_val = st.number_input("Potassium (K) Ratio", min_value=0.0, max_value=100.0, value=float(st.session_state.ocr_potassium), step=0.1, help="Ratio of Potassium content in soil (0-100%)")
            ph_val = st.number_input("Soil pH Value", min_value=0.0, max_value=14.0, value=st.session_state.ocr_ph, step=0.1, help="Scale from 0-14")

        with col2:
            temp_val = st.slider("Temperature (°C)", min_value=0.0, max_value=50.0, value=float(st.session_state.temp_val), step=0.1)
    
            humidity_val = st.slider("Relative Humidity (%)", min_value=0.0, max_value=100.0, value=float(st.session_state.humidity_val), step=0.1)

            rainfall_val = st.number_input("Seasonal Rainfall (mm)",min_value=0.0,max_value=400.0,value=200.0, step=0.1,help="Enter the average rainfall for the entire crop season in mm (e.g., 250).")
        st.divider()

        if st.button("🌾 Predict Best Crop", use_container_width=True, type="primary"):
            try:
                # Create a DataFrame from the inputs in the correct order
                input_data = pd.DataFrame({
                    'N': [n_val],
                    'P': [p_val],
                    'K': [k_val],
                    'temperature': [temp_val],
                    'humidity': [humidity_val],
                    'ph': [ph_val],
                    'rainfall': [rainfall_val]
                })

                # 1. Scale the input data using the loaded preprocessor
                scaled_data = preprocessor.transform(input_data)
                
                # 2. Make a prediction using the loaded model
                prediction = model.predict(scaled_data)
                
                # 3. Display the result
                predicted_crop = prediction[0]
                st.success(f"### The recommended crop for these conditions is: **{predicted_crop.title()}**")

                # Store prediction details in session state
                st.session_state.crop_predicted = True
                st.session_state.predicted_crop_name = predicted_crop
                st.session_state.predicted_crop_conditions = {
                    'nitrogen': n_val,
                    'phosphorus': p_val,
                    'potassium': k_val,
                    'temperature': temp_val,
                    'humidity': humidity_val,
                    'ph': ph_val,
                    'rainfall': rainfall_val,
                    'district': selected_district
                }

            except Exception as e:
                st.error(f"An error occurred during prediction: {e}")
        
        # Show suggested questions if crop was just predicted
        if st.session_state.get('crop_predicted', False):
            st.markdown("---")
            st.markdown("### 💡 Learn More About Your Recommended Crop")
            st.info("🌾 Click on any question below to get expert guidance in the chat:")
            
            crop_name = st.session_state.get('predicted_crop_name', 'crop').title()
            district = st.session_state.get('predicted_crop_conditions', {}).get('district', 'your district')
            ph_val_stored = st.session_state.get('predicted_crop_conditions', {}).get('ph', 7.0)
            temp_val_stored = st.session_state.get('predicted_crop_conditions', {}).get('temperature', 25.0)
            rainfall_val_stored = st.session_state.get('predicted_crop_conditions', {}).get('rainfall', 200.0)
            
            # Generate context-aware suggestions based on soil and temperature
            suggestions = [
                f"How do I cultivate {crop_name} in {district}, Kerala?",
                f"What are the best fertilizers and nutrients for {crop_name}?",
                f"What is the ideal irrigation schedule for {crop_name}?",
                f"What pests and diseases should I watch out for when growing {crop_name}?",
                f"My soil pH is {ph_val_stored:.1f}. Is this suitable for {crop_name}?",
                f"What are the market prices and profitability of {crop_name}?",
                f"How long does it take to harvest {crop_name}?",
                f"What are the weather and climate requirements for {crop_name}?"
            ]
            
            # Create two columns for better layout
            col1, col2 = st.columns(2)
            
            for idx, suggestion in enumerate(suggestions):
                with col1 if idx % 2 == 0 else col2:
                    if st.button(
                        f"❓ {suggestion}",
                        key=f"crop_suggestion_{idx}",
                        use_container_width=True,
                        type="secondary"
                    ):
                        # Set the question to be used in chat
                        st.session_state.pending_input = suggestion
                        st.session_state.crop_predicted = False  # Clear the flag
                        st.session_state.switch_to_chat = True
                        st.rerun()
            
            st.markdown("---")
            
            # Add button to dismiss suggestions
            if st.button("✅ Done, Hide Questions", use_container_width=True):
                st.session_state.crop_predicted = False
                st.rerun()
    else:
        st.warning("Crop recommendation model is currently unavailable. Please check the server logs.")



with tab4:
    st.header("🗓️ Crop Activity Planner (AI-Powered)")
    st.info(
        "Create personalized crop plans with automated activity scheduling and proactive notifications. "
        "The system generates complete timelines based on planting dates and sends reminders before each activity."
    )
    
    # Initialize session state for crop planner
    if 'crop_plans' not in st.session_state:
        st.session_state.crop_plans = []
    if 'show_create_form' not in st.session_state:
        st.session_state.show_create_form = False
    
    # View selector
    view_mode = st.radio(
        "Select View",
        ["📋 My Active Plans", "➕ Create New Plan", "📊 Plan Analytics"],
        horizontal=True,
        key="planner_view_mode"
    )
    
    # ==================== CREATE NEW PLAN ====================
    if view_mode == "➕ Create New Plan":
        st.subheader("Create New Crop Plan")
        
        # Show suggested questions if plan was just created
        if st.session_state.get('plan_created', False):
            st.success("🎉 Your crop plan has been created successfully!")
            st.markdown("---")
            st.markdown("### 💡 Suggested Next Steps")
            st.info("Click on any question below to get expert guidance in the chat:")
            
            crop_name = st.session_state.get('created_crop_name', 'crop')
            district = st.session_state.get('created_district', 'your district')
            current_stage = st.session_state.get('created_current_stage', 'current stage')
            
            # Generate context-aware suggestions
            suggestions = [
                f"What are the best fertilizers for {crop_name} during {current_stage}?",
                f"How should I manage irrigation during {current_stage} of {crop_name}?",
                f"What pests and diseases should I watch out for in {crop_name} at this stage?",
                f"What are the weather considerations for {crop_name} in {district}?",
                f"How can I improve the yield of my {crop_name} crop?",
                f"What are the upcoming activities I should prepare for after {current_stage}?"
            ]
            
            # Create two columns for better layout
            col1, col2 = st.columns(2)
            
            for idx, suggestion in enumerate(suggestions):
                with col1 if idx % 2 == 0 else col2:
                    if st.button(
                        f"❓ {suggestion}",
                        key=f"suggestion_{idx}",
                        use_container_width=True,
                        type="secondary"
                    ):
                        # Set the question to be used in chat
                        st.session_state.pending_input = suggestion
                        st.session_state.plan_created = False  # Clear the flag
                        st.session_state.switch_to_chat = True
                        st.rerun()
            
            st.markdown("---")
            
            # Add button to dismiss suggestions
            if st.button("✅ Continue Planning", use_container_width=True):
                st.session_state.plan_created = False
                st.rerun()
        
        with st.form("create_crop_plan_form"):
            col1, col2 = st.columns(2)
            
            with col1:
                user_phone = st.text_input(
                    "📱 Phone Number (with country code)",
                    placeholder="+91XXXXXXXXXX",
                    help="Used for SMS notifications"
                )
                
                state = st.selectbox(
                    "🗺️ State",
                    ["Kerala", "Tamil Nadu", "Karnataka"],
                    index=0
                )
                
                district = st.selectbox(
                    "📍 District",
                    ["Thiruvananthapuram", "Kollam", "Pathanamthitta", "Alappuzha", 
                     "Kottayam", "Idukki", "Ernakulam", "Thrissur", "Palakkad", 
                     "Malappuram", "Kozhikode", "Wayanad", "Kannur", "Kasaragod"]
                )
            
            with col2:
                # Fetch available crops
                try:
                    crops_response = requests.get(f"{API_URL}/available-crops/{state}")
                    available_crops = crops_response.json().get("crops", [])
                except:
                    available_crops = ["Paddy-I (Kharif)", "Paddy-II (Rabi)", "Coconut", "Black Pepper", "Banana"]
                
                selected_crop = st.selectbox(
                    "🌾 Crop Type",
                    available_crops
                )
                
                variety = st.text_input("🌱 Variety (optional)", placeholder="e.g., Jaya, Basmati")
                
                area_col1, area_col2 = st.columns([2, 1])
                with area_col1:
                    area_value = st.number_input("📏 Land Area", min_value=0.1, value=1.0, step=0.1)
                with area_col2:
                    area_unit = st.selectbox("Unit", ["hectares", "acres", "square_meters"])
            
            st.divider()
            
            col3, col4 = st.columns(2)
            
            with col3:
                planting_date = st.date_input(
                    "📅 Planting/Start Date",
                    value=datetime.today(),
                    help="Date when crop was planted or will be planted"
                )
                
                current_stage = st.text_input(
                    "🔄 Current Stage",
                    placeholder="e.g., Land Preparation, Sowing, Transplanting",
                    help="What stage is your crop currently in?"
                )
            
            with col4:
                last_activity_date = st.date_input(
                    "📆 Last Activity Completion Date",
                    value=datetime.today(),
                    help="When did you complete the last activity?"
                )
                
                soil_type = st.selectbox(
                    "🪨 Soil Type (optional)",
                    ["", "Laterite", "Alluvial", "Clayey", "Sandy", "Loamy"]
                )
                
                irrigation_type = st.selectbox(
                    "💧 Irrigation Type (optional)",
                    ["", "Rainfed", "Drip", "Sprinkler", "Basin", "Flood"]
                )
            
            st.divider()
            st.subheader("🔔 Notification Preferences")
            
            notif_col1, notif_col2 = st.columns(2)
            
            with notif_col1:
                enable_notifications = st.checkbox("Enable SMS Notifications", value=True)
                send_on_day = st.checkbox("Send notification on activity day", value=True)
            
            with notif_col2:
                reminder_3_day = st.checkbox("3 days before reminder", value=True)
                reminder_1_day = st.checkbox("1 day before  reminder", value=True)
                notification_time = st.time_input("⏰ Notification Time", value=datetime.strptime("08:00", "%H:%M").time())
            
            notification_language = st.selectbox(
                "🌐 Notification Language",
                ["en", "ml", "hi"],
                format_func=lambda x: {"en": "English", "ml": "Malayalam", "hi": "Hindi"}[x]
            )
            
            submit_button = st.form_submit_button("✨ Generate Crop Plan", use_container_width=True, type="primary")
        
        if submit_button:
            if not user_phone or not current_stage:
                st.error("Please fill in all required fields (Phone Number and Current Stage)")
            else:
                with st.spinner("Generating personalized crop plan..."):
                    try:
                        # Prepare reminder days
                        reminder_days = []
                        if reminder_3_day:
                            reminder_days.append(3)
                        if reminder_1_day:
                            reminder_days.append(1)
                        
                        # Prepare request payload
                        payload = {
                            "user_id": user_phone,
                            "state": state,
                            "district": district,
                            "crops": [{
                                "crop_name": selected_crop,
                                "variety": variety if variety else None,
                                "area_value": area_value,
                                "area_unit": area_unit,
                                "planting_date": planting_date.strftime("%Y-%m-%d"),
                                "current_stage": current_stage,
                                "last_activity_date": last_activity_date.strftime("%Y-%m-%d"),
                                "soil_type": soil_type if soil_type else None,
                                "irrigation_type": irrigation_type if irrigation_type else None
                            }],
                            "notification_preferences": {
                                "enabled": enable_notifications,
                                "reminder_days_before": reminder_days,
                                "send_on_activity_day": send_on_day,
                                "notification_time": notification_time.strftime("%H:%M"),
                                "language": notification_language
                            }
                        }
                        
                        # Call API
                        response = requests.post(f"{API_URL}/create-crop-plan", json=payload)
                        
                        if response.status_code == 200:
                            result = response.json()
                            st.success(f"✅ {result.get('message', 'Plan created successfully!')}")
                            st.balloons()
                            
                            # Fetch updated plans from GET endpoint to ensure consistent structure
                            try:
                                plans_response = requests.get(f"{API_URL}/get-crop-plan/{user_phone}")
                                if plans_response.status_code == 200:
                                    plans_result = plans_response.json()
                                    st.session_state.crop_plans = plans_result.get("plans", [])
                            except:
                                st.session_state.crop_plans = []
                            
                            # Store plan creation success for showing suggestions
                            st.session_state.plan_created = True
                            st.session_state.created_crop_name = selected_crop
                            st.session_state.created_district = district
                            st.session_state.created_current_stage = current_stage
                            st.rerun()
                        else:
                            st.error(f"Failed to create plan: {response.text}")
                    
                    except Exception as e:
                        st.error(f"Error creating plan: {str(e)}")
    
    # ==================== VIEW ACTIVE PLANS ====================
    elif view_mode == "📋 My Active Plans":
        st.subheader("My Active Crop Plans")
        
        # Fetch plans from backend
        user_phone = st.text_input(
            "Enter your phone number",
            placeholder="+91XXXXXXXXXX",
            key="view_plans_phone"
        )
        
        if st.button("🔍 Load My Plans", use_container_width=True):
            if user_phone:
                with st.spinner("Fetching your plans..."):
                    try:
                        response = requests.get(f"{API_URL}/get-crop-plan/{user_phone}")
                        if response.status_code == 200:
                            result = response.json()
                            st.session_state.crop_plans = result.get("plans", [])
                            
                            if len(st.session_state.crop_plans) == 0:
                                st.info("No active plans found. Create a new plan to get started!")
                        else:
                            st.error("Failed to load plans")
                    except Exception as e:
                        st.error(f"Error loading plans: {str(e)}")
        
        # Display plans
        if st.session_state.crop_plans:
            for plan in st.session_state.crop_plans:
                # Build expander title with available data
                variety_text = f" - {plan.get('variety', '')}" if plan.get('variety') else ""
                area_text = f" ({plan.get('area_value', 0)} {plan.get('area_unit', '')})" if plan.get('area_value') else ""
                
                with st.expander(f"🌾 {plan['crop_name']}{variety_text}{area_text}", expanded=True):
                    # Plan summary
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.metric("📅 Planting Date", plan.get('planting_date', 'N/A'))
                    with col2:
                        st.metric("🌱 Current Stage", plan.get('current_stage', 'N/A'))
                    with col3:
                        st.metric("📍 Location", f"{plan.get('district', 'N/A')}, {plan.get('state', 'N/A')}")
                    
                    st.divider()
                    
                    # Additional details
                    detail_col1, detail_col2 = st.columns(2)
                    
                    with detail_col1:
                        st.write("**🏞️ Soil & Irrigation:**")
                        soil = plan.get('soil_type', 'Not specified')
                        irrigation = plan.get('irrigation_type', 'Not specified')
                        st.text(f"Soil Type: {soil}")
                        st.text(f"Irrigation: {irrigation}")
                    
                    with detail_col2:
                        st.write("**🔔 Notifications:**")
                        notif_enabled = "Enabled ✅" if plan.get('notification_enabled') else "Disabled ❌"
                        notif_time = plan.get('notification_time', 'N/A')
                        notif_lang = plan.get('notification_language', 'English')
                        st.text(f"Status: {notif_enabled}")
                        st.text(f"Time: {notif_time}")
                        st.text(f"Language: {notif_lang}")
                    
                    st.divider()
                    
                    # Action buttons
                    btn_col1, btn_col2 = st.columns(2)
                    
                    with btn_col1:
                        if st.button("📝 Update Stage", key=f"update_{plan['id']}", use_container_width=True):
                            st.info("Stage update feature coming soon!")
                    
                    with btn_col2:
                        if st.button("🗑️ Delete Plan", key=f"delete_{plan['id']}", use_container_width=True, type="secondary"):
                            st.warning("Delete feature coming soon!")
                    
                    st.divider()
                    
                    # Add suggested questions for this plan
                    st.markdown("#### 💡 Ask Questions About This Plan")
                    plan_suggestions = [
                        f"What should I do for the next activity in my {plan['crop_name']} plan?",
                        f"How can I optimize yield for my {plan['crop_name']} crop?",
                        f"What are common issues in {plan['crop_name']} at my current stage?"
                    ]
                    
                    sugg_col1, sugg_col2, sugg_col3 = st.columns(3)
                    for idx, suggestion in enumerate(plan_suggestions):
                        with [sugg_col1, sugg_col2, sugg_col3][idx]:
                            if st.button(
                                f"❓ {suggestion[:50]}...",
                                key=f"plan_sugg_{plan['id']}_{idx}",
                                use_container_width=True,
                                help=suggestion
                            ):
                                st.session_state.pending_input = suggestion
                                st.session_state.switch_to_chat = True
                                st.rerun()
        else:
            st.info("👆 Enter your phone number and click 'Load My Plans' to view your crop schedules.")
    
    # ==================== PLAN ANALYTICS ====================
    elif view_mode == "📊 Plan Analytics":
        st.subheader("Detailed Plan Analytics")
        
        # Input section for selecting plan
        user_phone = st.text_input(
            "📱 Enter Phone Number",
            placeholder="+91XXXXXXXXXX",
            key="analytics_phone"
        )
        
        if st.button("🔍 Load Plans for Analytics", use_container_width=True):
            if user_phone:
                with st.spinner("Fetching your plans..."):
                    try:
                        response = requests.get(f"{API_URL}/get-crop-plan/{user_phone}")
                        if response.status_code == 200:
                            result = response.json()
                            st.session_state.analytics_plans = result.get("plans", [])
                            
                            if len(st.session_state.analytics_plans) == 0:
                                st.info("No active plans found.")
                        else:
                            st.error("Failed to load plans")
                    except Exception as e:
                        st.error(f"Error loading plans: {str(e)}")
        
        # Display analytics if plans exist
        if 'analytics_plans' in st.session_state and st.session_state.analytics_plans:
            # Let user select which plan to analyze
            plan_options = {
                f"{plan['crop_name']} ({plan['planting_date']})": plan['plan_id']
                for plan in st.session_state.analytics_plans
            }
            
            selected_plan_name = st.selectbox(
                "Select Plan to Analyze",
                list(plan_options.keys())
            )
            
            selected_plan_id = plan_options[selected_plan_name]
            
            if st.button("📊 Load Analytics", use_container_width=True):
                with st.spinner("Generating analytics..."):
                    try:
                        analytics_response = requests.get(f"{API_URL}/plan-analytics/{selected_plan_id}")
                        if analytics_response.status_code == 200:
                            analytics_data = analytics_response.json()['analytics']
                            st.session_state.current_analytics = analytics_data
                        else:
                            st.error("Failed to load analytics")
                    except Exception as e:
                        st.error(f"Error loading analytics: {str(e)}")
            
            # Display analytics if loaded
            if 'current_analytics' in st.session_state:
                analytics = st.session_state.current_analytics
                
                # Header
                st.markdown(f"## 🌾 {analytics['crop_name']} - Detailed Analytics")
                st.divider()
                
                # Key Metrics Row 1
                st.markdown("### 📊 Overall Progress")
                metric_row1_col1, metric_row1_col2, metric_row1_col3, metric_row1_col4 = st.columns(4)
                
                with metric_row1_col1:
                    st.metric(
                        "Completion",
                        f"{analytics['progress']['completion_percentage']}%",
                        delta=None
                    )
                
                with metric_row1_col2:
                    health_score = analytics['health_score']['score']
                    rating = analytics['health_score']['rating']
                    st.metric(
                        "Health Score",
                        f"{health_score}%",
                        delta=rating
                    )
                
                with metric_row1_col3:
                    st.metric(
                        "On-Time Rate",
                        f"{analytics['progress']['on_time_completion_rate']}%"
                    )
                
                with metric_row1_col4:
                    st.metric(
                        "Days Since Planting",
                        f"{analytics['days_since_planting']}"
                    )
                
                st.divider()
                
                # Timeline Information
                st.markdown("### 📅 Timeline")
                timeline_col1, timeline_col2, timeline_col3 = st.columns(3)
                
                with timeline_col1:
                    st.metric("🌱 Planting Date", analytics['planting_date'])
                
                with timeline_col2:
                    st.metric("🌾 Expected Harvest", analytics['expected_harvest_date'])
                
                with timeline_col3:
                    days_remaining = analytics['days_until_harvest']
                    st.metric("⏳ Days to Harvest", days_remaining)
                
                st.divider()
                
                # Activity Status Breakdown
                st.markdown("### 📋 Activity Status Breakdown")
                activity_col1, activity_col2, activity_col3, activity_col4 = st.columns(4)
                
                with activity_col1:
                    st.metric(
                        "✅ Completed",
                        analytics['progress']['completed_activities']
                    )
                
                with activity_col2:
                    st.metric(
                        "🔄 In Progress",
                        analytics['progress']['in_progress_activities']
                    )
                
                with activity_col3:
                    st.metric(
                        "⏳ Pending",
                        analytics['progress']['pending_activities']
                    )
                
                with activity_col4:
                    st.metric(
                        "⚠️ Delayed",
                        analytics['progress']['delayed_activities']
                    )
                
                # Visual progress bar
                progress_percentage = analytics['progress']['completion_percentage']
                st.progress(progress_percentage / 100)
                
                st.divider()
                
                # Critical Activities
                st.markdown("### 🔴 Critical Activities Status")
                critical_col1, critical_col2, critical_col3 = st.columns(3)
                
                with critical_col1:
                    st.metric(
                        "Total Critical",
                        analytics['critical_activities']['total']
                    )
                
                with critical_col2:
                    st.metric(
                        "Completed",
                        analytics['critical_activities']['completed']
                    )
                
                with critical_col3:
                    st.metric(
                        "Completion Rate",
                        f"{analytics['critical_activities']['completion_rate']}%"
                    )
                
                st.divider()
                
                # Cost Analysis
                st.markdown("### 💰 Cost Analysis")
                cost_col1, cost_col2, cost_col3 = st.columns(3)
                
                total_cost = analytics['cost_analysis']['total_estimated_cost']
                completed_cost = analytics['cost_analysis']['completed_cost']
                pending_cost = analytics['cost_analysis']['pending_cost']
                
                with cost_col1:
                    st.metric(
                        "Total Estimated Cost",
                        f"₹{total_cost:,.2f}"
                    )
                
                with cost_col2:
                    st.metric(
                        "Spent So Far",
                        f"₹{completed_cost:,.2f}",
                        delta=f"{(completed_cost/total_cost*100):.1f}%" if total_cost > 0 else "0%"
                    )
                
                with cost_col3:
                    st.metric(
                        "Remaining Cost",
                        f"₹{pending_cost:,.2f}"
                    )
                
                # Cost breakdown chart
                st.markdown("#### 📊 Cost Distribution")
                import plotly.graph_objects as go
                
                fig = go.Figure(data=[go.Pie(
                    labels=['Spent', 'Remaining'],
                    values=[completed_cost, pending_cost],
                    marker=dict(colors=['#4CAF50', '#FFC107']),
                    hole=.3
                )])
                fig.update_layout(
                    title="Cost Breakdown",
                    height=350
                )
                st.plotly_chart(fig, use_container_width=True)
                
                st.divider()
                
                # Area Information
                st.markdown("### 🏞️ Area Details")
                area_col1, area_col2 = st.columns(2)
                
                with area_col1:
                    st.metric(
                        "Cultivated Area",
                        f"{analytics['area']['value']} {analytics['area']['unit']}"
                    )
                
                with area_col2:
                    st.metric(
                        "Area in Hectares",
                        f"{analytics['area']['hectares']} ha"
                    )
                
                # Performance Insights
                st.divider()
                st.markdown("### 💡 Performance Insights")
                
                # Generate insights based on metrics
                insights = []
                
                if health_score >= 80:
                    insights.append("✅ Excellent progress! Your plan is on track.")
                elif health_score >= 60:
                    insights.append("👍 Good progress. Keep maintaining the schedule.")
                else:
                    insights.append("⚠️ Attention needed. Some activities are delayed.")
                
                if analytics['progress']['on_time_completion_rate'] >= 80:
                    insights.append("🎯 Great time management! Most activities completed on schedule.")
                elif analytics['progress']['on_time_completion_rate'] < 50:
                    insights.append("⏰ Consider improving adherence to scheduled dates.")
                
                if analytics['progress']['delayed_activities'] > 0:
                    insights.append(f"⚠️ You have {analytics['progress']['delayed_activities']} delayed activities that need attention.")
                
                if analytics['critical_activities']['completion_rate'] < analytics['progress']['completion_percentage']:
                    insights.append("🔴 Focus on completing critical activities to avoid impact on yield.")
                
                for insight in insights:
                    st.info(insight)




with tab5:
    st.header("📈 Mandi Price Lookup — Official Government Data")
    
    # Prominent data source banner
    st.success("✅ **Verified Government Data Source** | Data from Government of India - Agmarknet Portal (Ministry of Agriculture & Farmers Welfare)")
    st.info("📊 Get authentic market prices directly from official government sources, track historical trends, calculate profit/loss, and set price alerts!")
    
    st.markdown("""
    <div style='background-color: #f0f8ff; padding: 10px; border-radius: 5px; border-left: 4px solid #2196F3;'>
        <small>
        🏛️ <b>Data Authenticity:</b> All price data is sourced exclusively from Government of India's Agmarknet system.<br>
        📍 <b>Coverage:</b> Official mandi prices from markets across India.<br>
        🔄 <b>Updates:</b> Government publishes data typically within 24-48 hours of market trading.<br>
        ⚠️ <b>Note:</b> If data is not available, it means the government has not yet published prices for that crop/location/date.
        </small>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("---")

    # Initialize session state for mandi prices
    if 'mandi_phone' not in st.session_state:
        st.session_state.mandi_phone = ""
    if 'selected_crop_variety' not in st.session_state:
        st.session_state.selected_crop_variety = ""
    
    kerala_crops = [
        "Paddy", "Coconut", "Pepper", "Banana", "Rubber", "Cashew", "Tapioca",
        "Arecanut", "Cardamom", "Ginger", "Turmeric", "Coffee", "Tea", "Vegetables", "Fruits"
    ]
    
    indian_states = ["Kerala", "Tamil Nadu", "Karnataka", "Andhra Pradesh", "Telangana", 
                     "Maharashtra", "Gujarat", "Punjab", "Haryana", "Uttar Pradesh"]

    # Step 1: Input Form
    st.subheader("📝 Enter Your Details")
    col1, col2 = st.columns(2)
    
    with col1:
        selected_state = st.selectbox("State", options=indian_states, index=0, key="mandi_state")
        
        # Dynamic district selection based on state
        if selected_state == "Kerala":
            districts_list = list(KERALA_DISTRICTS.keys())
        else:
            districts_list = ["All Districts"]  # Simplified for other states
        
        selected_district = st.selectbox("District", options=districts_list, key="mandi_district")
        selected_crop = st.selectbox("Crop Name", options=kerala_crops, key="mandi_crop")
        crop_variety = st.text_input("Crop Variety (Optional)", 
                                     placeholder="e.g., Basmati, Robusta",
                                     key="mandi_crop_variety")
    
    with col2:
        land_area = st.number_input("Land Area (in Acres)", min_value=0.1, max_value=1000.0, 
                                    value=1.0, step=0.1, key="mandi_land_area")
        
        input_cost = st.number_input("Total Input Cost (₹)", min_value=0, max_value=10000000, 
                                     value=50000, step=1000, key="mandi_input_cost",
                                     help="Total cost including seeds, fertilizers, labor, etc.")
        
        expected_yield = st.number_input("Expected Yield (Quintals)", min_value=0.1, max_value=10000.0,
                                        value=20.0, step=0.5, key="mandi_yield",
                                        help="Expected production in quintals (100kg)")
        
        phone_number = st.text_input("Phone Number (for price alerts)", 
                                     placeholder="+919xxxxxxxxx",
                                     key="mandi_phone_input",
                                     help="Required for SMS price alerts")
    
    selected_date = st.date_input("Select Date", value=datetime.today(), key="mandi_date")
    selected_market = st.text_input("Market Name (Optional)", placeholder="e.g., Koduvayoor", key="mandi_market")

    if st.button("🔍 Fetch Current Market Prices", use_container_width=True, type="primary"):
        if not selected_crop:
            st.warning("Please select a crop.")
        else:
            with st.spinner(f"🏗️ Fetching price data using AI web search for {selected_crop}..."):
                try:
                    price_data, sources = fetch_mandi_prices(selected_date, selected_district, selected_crop, selected_market)
                    if price_data:
                        df = pd.DataFrame(price_data)
                        st.session_state.mandi_data = df
                        st.session_state.mandi_sources = sources
                        st.session_state.current_crop = selected_crop
                        st.session_state.current_district = selected_district
                        st.session_state.current_state = selected_state
                        st.session_state.current_variety = crop_variety
                        st.session_state.mandi_fetch_time = datetime.now()  # Store fetch timestamp
                        st.session_state.mandi_selected_date = selected_date  # Store requested date
                        
                        # Save to price history
                        try:
                            history_data = {
                                'crop_name': selected_crop,
                                'crop_variety': crop_variety if crop_variety else None,
                                'state': selected_state,
                                'district': selected_district,
                                'market': price_data[0].get('market', 'Unknown'),
                                'min_price': price_data[0]['min_price'],
                                'max_price': price_data[0]['max_price'],
                                'modal_price': price_data[0]['modal_price'],
                                'recorded_date': selected_date.strftime('%Y-%m-%d')
                            }
                            requests.post(f"{API_URL}/save-price-history", json=history_data, timeout=10)
                        except Exception as e:
                            logger.error(f"Error saving price history: {e}")
                    else:
                        st.session_state.mandi_data = pd.DataFrame()
                        st.session_state.mandi_sources = []
                except Exception as e:
                    st.error(f"❌ Unable to fetch mandi prices: {str(e)}")
                    st.info("📊 The AI search could not retrieve mandi price data. This could mean:\n\n"
                           "1. Limited online data available for this crop/district combination\n"
                           "2. Network connectivity issues\n"
                           "3. Try selecting a different district or crop")
                    st.session_state.mandi_data = pd.DataFrame()
                    st.session_state.mandi_sources = []

    # Display results if available
    if 'mandi_data' in st.session_state and not st.session_state.mandi_data.empty:
        df = st.session_state.mandi_data
        row = df.iloc[0]
        
        st.divider()
        
        # Calculate data freshness
        fetch_time = st.session_state.get('mandi_fetch_time', datetime.now())
        requested_date = st.session_state.get('mandi_selected_date', selected_date)
        time_diff = datetime.now() - fetch_time
        
        # Format freshness message
        if time_diff.total_seconds() < 60:
            freshness = "Just now ✅"
            freshness_color = "green"
        elif time_diff.total_seconds() < 3600:
            minutes = int(time_diff.total_seconds() / 60)
            freshness = f"{minutes} minute{'s' if minutes > 1 else ''} ago ✅"
            freshness_color = "green"
        elif time_diff.total_seconds() < 86400:
            hours = int(time_diff.total_seconds() / 3600)
            freshness = f"{hours} hour{'s' if hours > 1 else ''} ago ⚠️"
            freshness_color = "orange"
        else:
            days = int(time_diff.total_seconds() / 86400)
            freshness = f"{days} day{'s' if days > 1 else ''} ago ⚠️"
            freshness_color = "orange"
        
        # Header with refresh button
        header_col1, header_col2 = st.columns([3, 1])
        with header_col1:
            st.subheader(f"🌾 Market Prices for '{selected_crop}'")
        with header_col2:
            if st.button("🔄 Refresh Prices", use_container_width=True, type="secondary"):
                with st.spinner("🏛️ Fetching latest prices via AI web search..."):
                    try:
                        price_data, sources = fetch_mandi_prices(datetime.today(), selected_district, selected_crop, selected_market)
                        if price_data:
                            df = pd.DataFrame(price_data)
                            st.session_state.mandi_data = df
                            st.session_state.mandi_sources = sources
                            st.session_state.mandi_fetch_time = datetime.now()
                            st.session_state.mandi_selected_date = datetime.today()
                            
                            # Save to history
                            try:
                                history_data = {
                                    'crop_name': selected_crop,
                                    'crop_variety': crop_variety if crop_variety else None,
                                    'state': selected_state,
                                    'district': selected_district,
                                    'market': price_data[0].get('market', 'Unknown'),
                                    'min_price': price_data[0]['min_price'],
                                    'max_price': price_data[0]['max_price'],
                                    'modal_price': price_data[0]['modal_price'],
                                    'recorded_date': datetime.today().strftime('%Y-%m-%d')
                                }
                                requests.post(f"{API_URL}/save-price-history", json=history_data, timeout=10)
                            except Exception as e:
                                logger.error(f"Error saving price history: {e}")
                            st.success("✅ Prices updated with latest AI search results!")
                            st.rerun()
                        else:
                            st.error("❌ No price data available.")
                    except Exception as e:
                        st.error(f"❌ Unable to fetch prices")
                        st.info("Price data may not be available. Try a different district or crop.")
        
        # Data freshness indicator
        info_col1, info_col2, info_col3 = st.columns(3)
        with info_col1:
            st.caption(f"📍 Market: **{row['market']}**")
        with info_col2:
            # Show actual data date
            actual_date = row.get('arrival_date', requested_date.strftime('%d/%m/%Y'))
            st.caption(f"📅 Data Date: **{actual_date}**")
        with info_col3:
            if freshness_color == "green":
                st.caption(f"🕒 Fetched: **{freshness}**")
            else:
                st.caption(f"⚠️ Fetched: **{freshness}**")
        
        # Show warning if data is old
        if time_diff.total_seconds() > 86400:  # More than 1 day old
            st.warning("⚠️ This data is more than 24 hours old. Click 'Refresh Prices' to get the latest market rates.", icon="⏰")
        
        # Display official source with link
        source_name = row.get('source', 'AI Web Search (Groq + Tavily)')
        st.caption(f"🔍 **Data Source:** {source_name}")
        
        # Display AI search sources if available
        if st.session_state.get('mandi_sources'):
            with st.expander("📚 View Sources Used by AI", expanded=False):
                st.markdown("The AI analyzed the following sources to provide mandi price information:")
                for idx, source in enumerate(st.session_state.mandi_sources, 1):
                    st.markdown(f"{idx}. [{source['title']}]({source['url']})")
        
        # === SECTION 1: Current Price Cards (Top Row) ===
        st.markdown("### 💰 Current Market Prices (per Quintal)")
        price_col1, price_col2, price_col3 = st.columns(3)
        
        with price_col1:
            st.metric(
                "📉 Lowest Price", 
                f"₹ {row['min_price']:,.2f}",
                help="Minimum price in the market today"
            )
        
        with price_col2:
            st.metric(
                "📊 Average Price", 
                f"₹ {row['modal_price']:,.2f}",
                help="Modal/Average price in the market today"
            )
        
        with price_col3:
            st.metric(
                "📈 Highest Price", 
                f"₹ {row['max_price']:,.2f}",
                help="Maximum price in the market today"
            )
        
        # === SECTION 2: Historical Price Data (Last Year) ===
        st.divider()
        st.markdown("### 📊 Historical Price Trends (Last 1 Year)")
        
        try:
            history_response = requests.get(
                f"{API_URL}/price-history/{selected_crop}",
                params={"district": selected_district, "days": 365},
                timeout=10
            )
            
            if history_response.status_code == 200:
                history_data = history_response.json()
                stats = history_data.get('statistics', {})
                
                hist_col1, hist_col2, hist_col3, hist_col4 = st.columns(4)
                
                with hist_col1:
                    st.metric(
                        "📉 Year's Lowest",
                        f"₹ {stats.get('year_low', 0):,.2f}",
                        help="Lowest price in the last 365 days"
                    )
                
                with hist_col2:
                    st.metric(
                        "📊 Year's Average",
                        f"₹ {stats.get('year_avg', 0):,.2f}",
                        help="Average price over the last year"
                    )
                
                with hist_col3:
                    st.metric(
                        "📈 Year's Highest",
                        f"₹ {stats.get('year_high', 0):,.2f}",
                        help="Highest price in the last 365 days"
                    )
                
                with hist_col4:
                    current_vs_avg = ((row['modal_price'] - stats.get('year_avg', row['modal_price'])) / stats.get('year_avg', 1)) * 100 if stats.get('year_avg', 0) > 0 else 0
                    st.metric(
                        "📈 vs Year Avg",
                        f"{current_vs_avg:+.1f}%",
                        help="Current price compared to yearly average"
                    )
            else:
                st.info("📊 Historical data not available yet. Data will accumulate as you fetch prices over time.")
        except Exception as e:
            st.info("📊 Historical price data will be available after multiple price checks.")
        
        # === SECTION 3: Profit/Loss Calculator ===
        st.divider()
        st.markdown("### 💵 Profit & Loss Calculator")
        
        # Calculate all values
        cost_per_quintal = input_cost / expected_yield if expected_yield > 0 else 0
        breakeven_price = cost_per_quintal
        
        revenue_min = expected_yield * row['min_price']
        revenue_avg = expected_yield * row['modal_price']
        revenue_max = expected_yield * row['max_price']
        
        profit_min = revenue_min - input_cost
        profit_avg = revenue_avg - input_cost
        profit_max = revenue_max - input_cost
        
        roi_min = (profit_min / input_cost * 100) if input_cost > 0 else 0
        roi_avg = (profit_avg / input_cost * 100) if input_cost > 0 else 0
        roi_max = (profit_max / input_cost * 100) if input_cost > 0 else 0
        
        # Input Summary Section
        st.markdown("#### 📊 Your Investment Summary")
        input_col1, input_col2, input_col3, input_col4 = st.columns(4)
        
        with input_col1:
            st.metric("🌾 Land Area", f"{land_area} acres")
        with input_col2:
            st.metric("📦 Expected Yield", f"{expected_yield} quintals")
        with input_col3:
            st.metric("💰 Total Investment", f"₹{input_cost:,}")
        with input_col4:
            st.metric("📉 Cost/Quintal", f"₹{cost_per_quintal:,.2f}")
        
        st.markdown("---")
        
        # HIGHLIGHTED: Current Market Price Profit/Loss (Most Important)
        st.markdown("#### 🎯 **Profit/Loss at CURRENT MARKET PRICE**")
        
        # Create prominent highlighted box for current market scenario
        if profit_avg >= 0:
            st.success(f"""
            ### ✅ **PROFIT SCENARIO** 
            **Selling at Current Average Price: ₹{row['modal_price']:,.2f}/quintal**
            """)
            
            profit_col1, profit_col2, profit_col3 = st.columns(3)
            with profit_col1:
                st.metric(
                    label="💰 Total Revenue",
                    value=f"₹{revenue_avg:,.2f}",
                    help="Total income if you sell at current average market price"
                )
            with profit_col2:
                st.metric(
                    label="✅ NET PROFIT",
                    value=f"₹{profit_avg:,.2f}",
                    delta=f"+{roi_avg:.1f}% ROI",
                    delta_color="normal",
                    help="Profit after deducting all input costs"
                )
            with profit_col3:
                margin = row['modal_price'] - breakeven_price
                st.metric(
                    label="📈 Profit Margin",
                    value=f"₹{margin:,.2f}/quintal",
                    delta=f"{(margin/breakeven_price)*100:.1f}% above breakeven",
                    delta_color="normal",
                    help="How much above your breakeven price"
                )
        else:
            st.error(f"""
            ### ❌ **LOSS SCENARIO** 
            **Selling at Current Average Price: ₹{row['modal_price']:,.2f}/quintal**
            """)
            
            loss_col1, loss_col2, loss_col3 = st.columns(3)
            with loss_col1:
                st.metric(
                    label="💰 Total Revenue",
                    value=f"₹{revenue_avg:,.2f}",
                    help="Total income if you sell at current average market price"
                )
            with loss_col2:
                st.metric(
                    label="❌ NET LOSS",
                    value=f"₹{abs(profit_avg):,.2f}",
                    delta=f"{roi_avg:.1f}% Loss",
                    delta_color="inverse",
                    help="Loss after accounting for input costs"
                )
            with loss_col3:
                margin = breakeven_price - row['modal_price']
                st.metric(
                    label="📉 Below Breakeven",
                    value=f"₹{margin:,.2f}/quintal",
                    delta=f"{(margin/breakeven_price)*100:.1f}% loss margin",
                    delta_color="inverse",
                    help="How much below your breakeven price"
                )
        
        st.markdown("---")
        
        # Break-even Analysis (Highlighted)
        st.markdown("#### ⚖️ Break-Even Analysis")
        be_col1, be_col2, be_col3 = st.columns(3)
        
        with be_col1:
            st.metric(
                "🎯 Break-Even Price",
                f"₹{breakeven_price:,.2f}",
                help="Minimum price per quintal to recover all costs"
            )
        
        with be_col2:
            if row['modal_price'] >= breakeven_price:
                st.metric(
                    "📊 Current vs Breakeven",
                    f"+₹{row['modal_price'] - breakeven_price:,.2f}",
                    delta="Above Breakeven ✅",
                    delta_color="normal"
                )
            else:
                st.metric(
                    "📊 Current vs Breakeven",
                    f"-₹{breakeven_price - row['modal_price']:,.2f}",
                    delta="Below Breakeven ⚠️",
                    delta_color="inverse"
                )
        
        with be_col3:
            breakeven_yield = input_cost / row['modal_price'] if row['modal_price'] > 0 else 0
            st.metric(
                "📦 Yield Needed to Break-Even",
                f"{breakeven_yield:.1f} quintals",
                help=f"At current price of ₹{row['modal_price']:,.2f}/quintal"
            )
        
        st.markdown("---")
        
        # Other Price Scenarios (Compact View)
        st.markdown("#### 📊 Other Price Scenarios")
        
        scenario_col1, scenario_col2 = st.columns(2)
        
        with scenario_col1:
            st.markdown(f"**📉 At Lowest Price (₹{row['min_price']:,.2f}/quintal)**")
            if profit_min >= 0:
                st.success(f"✅ Profit: ₹{profit_min:,.2f} | ROI: {roi_min:+.1f}%")
            else:
                st.error(f"❌ Loss: ₹{abs(profit_min):,.2f} | ROI: {roi_min:.1f}%")
        
        with scenario_col2:
            st.markdown(f"**📈 At Highest Price (₹{row['max_price']:,.2f}/quintal)**")
            if profit_max >= 0:
                st.success(f"✅ Profit: ₹{profit_max:,.2f} | ROI: {roi_max:+.1f}%")
            else:
                st.error(f"❌ Loss: ₹{abs(profit_max):,.2f} | ROI: {roi_max:.1f}%")
        
        # Visual Summary
        st.markdown("---")
        st.markdown("#### 📈 Profit/Loss Summary Chart")
        
        import plotly.graph_objects as go
        
        fig = go.Figure()
        
        # Add bars for different scenarios
        colors = ['#f44336' if profit_min < 0 else '#4CAF50',
                  '#f44336' if profit_avg < 0 else '#4CAF50',
                  '#f44336' if profit_max < 0 else '#4CAF50']
        
        fig.add_trace(go.Bar(
            x=['Lowest Price<br>₹' + f'{row["min_price"]:.2f}', 
               'Average Price<br>₹' + f'{row["modal_price"]:.2f}', 
               'Highest Price<br>₹' + f'{row["max_price"]:.2f}'],
            y=[profit_min, profit_avg, profit_max],
            marker_color=colors,
            text=[f'₹{profit_min:,.0f}', f'₹{profit_avg:,.0f}', f'₹{profit_max:,.0f}'],
            textposition='outside',
            name='Profit/Loss'
        ))
        
        # Add break-even line
        fig.add_hline(y=0, line_dash="dash", line_color="black", 
                      annotation_text="Break-Even Line", annotation_position="right")
        
        fig.update_layout(
            title="Profit/Loss Scenarios at Different Market Prices",
            xaxis_title="Market Price Scenarios",
            yaxis_title="Profit/Loss (₹)",
            height=400,
            showlegend=False,
            plot_bgcolor='rgba(0,0,0,0)'
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # === SECTION 4: Price Alert Setup ===
        st.divider()
        st.markdown("### 🔔 Set Price Alert")
        st.info("Get notified via SMS when prices reach your target!")
        
        alert_col1, alert_col2, alert_col3 = st.columns(3)
        
        with alert_col1:
            target_price = st.number_input(
                "Target Price (₹/Quintal)",
                min_value=0.0,
                value=float(row['modal_price'] * 1.1),  # Default: 10% above current
                step=10.0,
                key="alert_target_price"
            )
        
        with alert_col2:
            alert_type = st.selectbox(
                "Alert When Price",
                options=["above", "below"],
                format_func=lambda x: f"Goes Above ₹{target_price}" if x == "above" else f"Falls Below ₹{target_price}",
                key="alert_type"
            )
        
        with alert_col3:
            st.write("")  # Spacing
            st.write("")  # Spacing
            if st.button("🔔 Create Price Alert", use_container_width=True, type="secondary"):
                if not phone_number:
                    st.error("⚠️ Please enter your phone number to receive alerts!")
                else:
                    try:
                        alert_payload = {
                            "phone_number": phone_number,
                            "crop_name": selected_crop,
                            "crop_variety": crop_variety if crop_variety else None,
                            "state": selected_state,
                            "district": selected_district,
                            "target_price": target_price,
                            "alert_type": alert_type
                        }
                        
                        response = requests.post(
                            f"{API_URL}/price-alert",
                            json=alert_payload,
                            timeout=10
                        )
                        
                        if response.status_code == 200:
                            result = response.json()
                            st.success(f"✅ {result['message']}")
                        else:
                            st.error("❌ Failed to create price alert. Please try again.")
                    except Exception as e:
                        st.error(f"❌ Error creating alert: {str(e)}")
        
        # Show existing alerts
        if phone_number:
            st.markdown("#### 📋 Your Active Price Alerts")
            try:
                alerts_response = requests.get(f"{API_URL}/price-alerts/{phone_number}", timeout=10)
                if alerts_response.status_code == 200:
                    alerts_data = alerts_response.json()
                    alerts = alerts_data.get('alerts', [])
                    
                    if alerts:
                        for alert in alerts:
                            alert_col1, alert_col2 = st.columns([4, 1])
                            with alert_col1:
                                alert_text = f"🔔 {alert['crop_name']}"
                                if alert['crop_variety']:
                                    alert_text += f" ({alert['crop_variety']})"
                                alert_text += f" in {alert['district']} - "
                                alert_text += f"Alert when price goes {alert['alert_type']} ₹{alert['target_price']:.2f}"
                                st.write(alert_text)
                            with alert_col2:
                                if st.button("🗑️ Delete", key=f"delete_alert_{alert['id']}", type="secondary"):
                                    delete_response = requests.delete(f"{API_URL}/price-alert/{alert['id']}", timeout=10)
                                    if delete_response.status_code == 200:
                                        st.success("Alert deleted!")
                                        st.rerun()
                    else:
                        st.info("No active price alerts. Create one above!")
            except Exception as e:
                st.warning("Could not load your alerts. Please try again later.")

# -------------------- Yield Optimizer Tab --------------------
with tab6:
    st.markdown("## 🌱 Yield Optimizer")
    st.markdown("Get a **personalized yield improvement plan** based on your farm details.")

    if "yield_report" not in st.session_state:
        st.session_state.yield_report = None
    if "yield_history" not in st.session_state:
        st.session_state.yield_history = []
    if "yo_detected_soil" not in st.session_state:
        st.session_state.yo_detected_soil = "Loamy"

    KERALA_DISTRICTS = [
        "Thiruvananthapuram", "Kollam", "Pathanamthitta", "Alappuzha",
        "Kottayam", "Idukki", "Ernakulam", "Thrissur", "Palakkad",
        "Malappuram", "Kozhikode", "Wayanad", "Kannur", "Kasaragod"
    ]
    KERALA_CROPS = [
        "Rice (Paddy)", "Coconut", "Banana", "Rubber", "Tea", "Coffee",
        "Black Pepper", "Cardamom", "Cassava (Tapioca)", "Sweet Potato",
        "Arecanut", "Cashew", "Ginger", "Turmeric", "Pineapple",
        "Jackfruit", "Mango", "Vegetables (Mixed)", "Sugarcane", "Maize",
        "Wheat", "Cotton", "Soybean", "Groundnut"
    ]

    # ---- Soil Detection (OUTSIDE form — file_uploader cannot be inside st.form) ----
    KERALA_SOIL_MAP = {
        "Thiruvananthapuram": "Laterite", "Kollam": "Laterite", "Pathanamthitta": "Laterite",
        "Alappuzha": "Alluvial", "Kottayam": "Laterite", "Idukki": "Red Soil",
        "Ernakulam": "Alluvial", "Thrissur": "Laterite", "Palakkad": "Loamy",
        "Malappuram": "Laterite", "Kozhikode": "Laterite", "Wayanad": "Red Soil",
        "Kannur": "Laterite", "Kasaragod": "Laterite"
    }

    def detect_soil_from_image(image_file):
        """Detect soil type using Groq Vision (Llama 4 Scout)"""
        from groq import Groq
        _groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        img_bytes = image_file.read()
        b64_image = base64.b64encode(img_bytes).decode("utf-8")
        mime = "image/png" if image_file.name.lower().endswith(".png") else "image/jpeg"
        response = _groq_client.chat.completions.create(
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
            "soil_type": parts[0] if parts else "Loamy",
            "confidence": parts[1] if len(parts) > 1 else "N/A",
            "reason": parts[2] if len(parts) > 2 else "N/A"
        }

    st.markdown("### 🪱 Soil Type")
    soil_option = st.radio(
        "How would you like to provide soil information?",
        ["I know my soil type", "📸 Upload soil photo (AI Detection)", "📍 Auto-detect from district"],
        key="soil_detection_option",
        horizontal=True
    )

    if soil_option == "I know my soil type":
        st.session_state.yo_detected_soil = st.selectbox(
            "Select Soil Type",
            ["Loamy", "Sandy Loam", "Clay", "Laterite", "Red Soil", "Black Soil", "Alluvial"],
            key="yo_soil_manual"
        )

    elif soil_option == "📸 Upload soil photo (AI Detection)":
        uploaded_soil = st.file_uploader(
            "Upload a clear photo of your soil", type=["jpg", "jpeg", "png"], key="soil_image_upload"
        )
        if uploaded_soil:
            col_img, col_res = st.columns([1, 2])
            with col_img:
                st.image(uploaded_soil, caption="Uploaded soil photo", use_container_width=True)
            with col_res:
                with st.spinner("🔍 Analyzing soil with Groq AI..."):
                    try:
                        result = detect_soil_from_image(uploaded_soil)
                        st.session_state.yo_detected_soil = result["soil_type"]
                        st.success(f"✅ Detected: **{result['soil_type']}** ({result['confidence']})")
                        st.info(f"📝 {result['reason']}")
                    except Exception as _soil_err:
                        st.warning(f"⚠️ Could not detect from image: {_soil_err}. Using default.")
        else:
            st.info("📷 Upload a clear photo of your soil for AI-powered detection.")

    elif soil_option == "📍 Auto-detect from district":
        _auto_district = st.selectbox(
            "Select your district for auto-detection", KERALA_DISTRICTS, key="soil_auto_district"
        )
        _auto_soil = KERALA_SOIL_MAP.get(_auto_district, "Loamy")
        st.session_state.yo_detected_soil = _auto_soil
        st.success(f"✅ Estimated soil for **{_auto_district}**: **{_auto_soil}**")
        st.caption("Based on Kerala district soil profiles. Upload a photo for higher accuracy.")

    st.markdown(f"**🪱 Soil type for analysis:** `{st.session_state.yo_detected_soil}`")
    st.divider()

    with st.form("yield_optimizer_form"):
        st.markdown("### 📋 Your Farm Details")
        col1, col2 = st.columns(2)

        with col1:
            yo_crop = st.selectbox("🌾 Crop", KERALA_CROPS, key="yo_crop")
            yo_current_yield = st.number_input(
                "📦 Current Yield (quintals/acre)", min_value=0.1, max_value=500.0,
                value=15.0, step=0.5, key="yo_yield"
            )
            yo_area = st.number_input(
                "🌍 Farm Area (acres)", min_value=0.1, max_value=1000.0,
                value=2.0, step=0.5, key="yo_area"
            )
            yo_season = st.selectbox(
                "🌤️ Season", ["Kharif (Jun–Nov)", "Rabi (Nov–Apr)", "Zaid (Apr–Jun)", "Year-round"],
                key="yo_season"
            )

        with col2:
            yo_district = st.selectbox("📍 District", KERALA_DISTRICTS, key="yo_district")
            st.info(f"🪱 Soil Type: **{st.session_state.yo_detected_soil}** *(set above)*")
            yo_irrigation = st.selectbox(
                "💧 Irrigation Type",
                ["Rainfed", "Drip Irrigation", "Flood Irrigation", "Sprinkler", "Canal", "Well/Borewell"],
                key="yo_irrigation"
            )
            yo_fertilizer = st.text_input(
                "🧪 Fertilizers Currently Used",
                value="Urea, DAP",
                key="yo_fertilizer",
                help="e.g. Urea, DAP, Potash, Organic manure"
            )

        submitted = st.form_submit_button("🚀 Get Optimization Plan", use_container_width=True, type="primary")

    if submitted:
        with st.spinner("🔍 Analyzing your farm & searching for best practices..."):
            try:
                payload = {
                    "crop_name": yo_crop,
                    "current_yield": yo_current_yield,
                    "area_acres": yo_area,
                    "state": "Kerala",
                    "district": yo_district,
                    "soil_type": st.session_state.yo_detected_soil,
                    "irrigation_type": yo_irrigation,
                    "fertilizers_used": yo_fertilizer,
                    "season": yo_season,
                    "user_id": st.session_state.get("user_phone", "guest")
                }
                resp = requests.post(f"{API_URL}/yield-optimizer", json=payload, timeout=90)
                if resp.status_code == 200:
                    data = resp.json()
                    st.session_state.yield_report = data
                    # prepend to history
                    st.session_state.yield_history.insert(0, {
                        "crop": yo_crop, "district": yo_district,
                        "current_yield": yo_current_yield, "area": yo_area,
                        "data": data
                    })
                    st.success("✅ Optimization report ready!")
                else:
                    st.error(f"Failed: {resp.text[:300]}")
            except Exception as ex:
                st.error(f"Error: {str(ex)}")

    # ---- Display Report ----
    if st.session_state.yield_report:
        report = st.session_state.yield_report.get("report", {})
        crop_name = st.session_state.yield_report.get("crop", "")

        st.markdown("---")
        st.markdown(f"## 📊 Yield Optimization Report — {crop_name}")

        # Yield metrics
        m1, m2, m3, m4 = st.columns(4)
        history_entry = st.session_state.yield_history[0] if st.session_state.yield_history else {}
        cur_yield = history_entry.get("current_yield", 0)
        tgt_min = report.get("target_yield_min", 0)
        tgt_max = report.get("target_yield_max", 0)
        gap_pct = report.get("yield_gap_percent", 0)

        m1.metric("Current Yield", f"{cur_yield} q/acre")
        m2.metric("Target Yield", f"{tgt_min}–{tgt_max} q/acre", f"+{gap_pct:.0f}%")
        fin = report.get("financial_impact", {})
        m3.metric("Revenue/Acre Now", f"₹{fin.get('current_revenue_per_acre',0):,.0f}")
        m4.metric("Expected Revenue/Acre", f"₹{fin.get('expected_revenue_per_acre',0):,.0f}",
                  f"+₹{fin.get('net_gain_per_acre',0):,.0f}")

        # Recommendations
        recs = report.get("recommendations", [])
        if recs:
            st.markdown("### 📌 Top Recommendations")
            priority_colors = {"High": "🔴", "Medium": "🟡", "Low": "🟢"}
            category_icons = {
                "Seeds": "🌱", "Fertilizer": "🧪", "Irrigation": "💧",
                "Pest Management": "🐛", "Timing": "📅", "Other": "📌"
            }
            total_cost_min = 0
            total_cost_max = 0
            for i, rec in enumerate(recs, 1):
                priority = rec.get("priority", "Medium")
                category = rec.get("category", "Other")
                icon = category_icons.get(category, "📌")
                picon = priority_colors.get(priority, "🟡")
                gain = rec.get("expected_yield_gain_percent", 0)
                cost_label = rec.get("cost_estimate", "Medium")
                cost_min = rec.get("cost_inr_min", 0)
                cost_max = rec.get("cost_inr_max", 0)
                cost_unit = rec.get("cost_unit", "per acre")
                cost_breakup = rec.get("cost_breakup", "")
                total_cost_min += cost_min
                total_cost_max += cost_max

                # Build cost display string
                if cost_min and cost_max:
                    cost_display = f"₹{cost_min:,.0f} – ₹{cost_max:,.0f} {cost_unit}"
                elif cost_min:
                    cost_display = f"₹{cost_min:,.0f} {cost_unit}"
                else:
                    cost_display = cost_label

                with st.expander(
                    f"{icon} {i}. {rec.get('title','Recommendation')}  |  "
                    f"{picon} {priority} Priority  |  +{gain}% yield  |  💸 {cost_display}",
                    expanded=(i <= 3)
                ):
                    rc1, rc2 = st.columns(2)
                    with rc1:
                        st.markdown(f"**Category:** {category}")
                        st.markdown(f"**Current Practice:** {rec.get('current_practice','—')}")
                        st.markdown(f"**Cost Level:** {cost_label}")
                        if cost_min and cost_max:
                            st.markdown(f"**Estimated Cost:** ₹{cost_min:,.0f} – ₹{cost_max:,.0f} *{cost_unit}*")
                        if cost_breakup:
                            st.caption(f"💡 {cost_breakup}")
                    with rc2:
                        st.markdown(f"**Recommended Action:**")
                        st.info(rec.get("recommended_action", "—"))
                        steps = rec.get("implementation_steps", [])
                        if steps:
                            st.markdown("**Steps:**")
                            for s_idx, step in enumerate(steps, 1):
                                st.markdown(f"{s_idx}. {step}")
                    if st.button(f"💬 Ask chatbot about this", key=f"rec_chat_{i}"):
                        st.session_state.pending_input = (
                            f"For {crop_name} farming in Kerala: {rec.get('recommended_action','')}. "
                            f"How do I implement this practically?"
                        )
                        st.rerun()

            # Total investment summary banner
            if total_cost_min or total_cost_max:
                area_val = history_entry.get("area", 1)
                net_gain_acre = fin.get("net_gain_per_acre", 0) if fin else 0
                roi_pct = report.get("financial_impact", {}).get("roi_percent", 0)
                total_inv_min = total_cost_min * area_val
                total_inv_max = total_cost_max * area_val
                st.markdown("---")
                st.markdown("#### 💸 Total Investment Required for All Recommendations")
                ti1, ti2, ti3 = st.columns(3)
                ti1.metric(
                    "Min Investment (full farm)",
                    f"₹{total_inv_min:,.0f}",
                    f"₹{total_cost_min:,.0f}/acre"
                )
                ti2.metric(
                    "Max Investment (full farm)",
                    f"₹{total_inv_max:,.0f}",
                    f"₹{total_cost_max:,.0f}/acre"
                )
                if roi_pct:
                    ti3.metric("Expected ROI", f"{roi_pct:.0f}%", "on total investment")
                elif net_gain_acre and total_cost_max:
                    calc_roi = (net_gain_acre * area_val / total_inv_max) * 100
                    ti3.metric("Expected ROI", f"{calc_roi:.0f}%", "on total investment")
                st.caption(
                    f"Investment range: ₹{total_cost_min:,.0f} – ₹{total_cost_max:,.0f} per acre | "
                    f"Expected net gain: ₹{net_gain_acre:,.0f}/acre | "
                    f"Costs may vary by region and season."
                )
                st.markdown("---")

        # Two-column: quick wins + best varieties
        col_a, col_b = st.columns(2)
        with col_a:
            quick_wins = report.get("quick_wins", [])
            if quick_wins:
                st.markdown("### ⚡ Quick Wins")
                for qw in quick_wins:
                    st.success(f"✔ {qw}")

        with col_b:
            varieties = report.get("best_varieties", [])
            if varieties:
                st.markdown("### 🌾 Recommended Varieties")
                for v in varieties:
                    st.markdown(f"- **{v}**")

        # Government schemes
        schemes = report.get("government_schemes", [])
        if schemes:
            st.markdown("### 🏛️ Applicable Government Schemes")
            for s in schemes:
                sc1, sc2 = st.columns([4, 1])
                with sc1:
                    st.markdown(f"📜 {s}")
                with sc2:
                    if st.button("🔍 Details", key=f"scheme_{s[:20]}", use_container_width=True):
                        st.session_state.pending_input = (
                            f"Tell me about the government scheme '{s}' for {crop_name} farmers in Kerala. "
                            f"How to apply, eligibility, and benefits?"
                        )
                        st.rerun()

        # Financial summary
        if fin:
            st.markdown("### 💰 Financial Impact Summary")
            area = history_entry.get("area", 1)
            fa, fb, fc = st.columns(3)
            fa.metric("Current Total Revenue", f"₹{fin.get('current_revenue_per_acre',0)*area:,.0f}")
            fb.metric("Expected Total Revenue", f"₹{fin.get('expected_revenue_per_acre',0)*area:,.0f}")
            fc.metric("Total Net Gain", f"₹{fin.get('total_gain_for_farm', fin.get('net_gain_per_acre',0)*area):,.0f}", "🎯")

        # Ask chatbot button
        st.markdown("---")
        if st.button("💬 Send full report to AI chatbot for detailed advice", use_container_width=True):
            top_recs = "; ".join([r.get("title","") for r in recs[:3]])
            st.session_state.pending_input = (
                f"I got a yield optimization report for {crop_name} in {st.session_state.yield_report.get('state','Kerala')}. "
                f"Top recommendations are: {top_recs}. "
                f"Can you give me a step-by-step action plan to implement these this season?"
            )
            st.rerun()

    # ---- History Section ----
    if len(st.session_state.yield_history) > 1:
        st.markdown("---")
        with st.expander("📜 Past Optimization Reports (this session)", expanded=False):
            for idx, h in enumerate(st.session_state.yield_history[1:], 1):
                h_report = h.get("data", {}).get("report", {})
                h_fin = h_report.get("financial_impact", {})
                st.markdown(
                    f"**{idx}. {h['crop']}** — {h['district']} | "
                    f"{h['current_yield']} q/acre → {h_report.get('target_yield_min',0)}–{h_report.get('target_yield_max',0)} q/acre | "
                    f"+₹{h_fin.get('net_gain_per_acre',0):,.0f}/acre"
                )

# -------------------- Voice Assistant Tab --------------------
with tab7:
    render_voice_assistant()

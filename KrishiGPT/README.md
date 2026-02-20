# 🌾 AgroAssist AI – AI-Powered Farmer Advisory System

AgroAssist AI is an AI-powered farmer advisory platform that helps farmers get real-time answers to agricultural queries, view mandi prices, receive weather-based crop recommendations, and even predict crop diseases — all in their native language with voice support.

---

## 🎥 Live Demo

## Application Video : https://www.youtube.com/watch?v=GMXjgJX-v4k&list=PLuJhajrkf0gATgS6V7coseaNCRKRtN3Hz&index=2

---

## 🚀 Features
- **🧠 AI-Powered Advisory** – Built using FastAPI, LangChain, and Pinecone for real-time, multilingual query resolution.
- **📈 Mandi Prices & Weather** – Fetches live mandi prices and gives weather-based crop suggestions.
- **🎙️ Voice Support** – Integrated speech-to-text for hands-free usage.
- **📊 Interactive Dashboard** – Streamlit UI with chat, voice input, and personalized recommendations.
- **📢 Feedback & Escalation System** – SQLite-powered feedback collection for continuous improvement.
- **🩺 Disease Prediction** – ML pipeline for early detection to help reduce crop losses.
- **📄 Soil Health Card OCR** – Upload soil health card images to automatically extract pH, Nitrogen, Phosphorus, and Potassium values for crop recommendations.

---

## 🖼️ Screenshots

### 🏠 Dashboard – Home Page and AI Chatbot – Real-time Query Resolution
![Dashboard Screenshot](https://github.com/user-attachments/assets/c0608fdb-1510-4cc1-a725-36820ca65e8f)


### 🩺 Disease Prediction
![Disease Prediction Screenshot](https://github.com/user-attachments/assets/c636f506-2a1e-4fc0-81e1-b7791acfca45)

### 📢 Find the Best Crop for Your Land
![Best Crop for Your Land](https://github.com/user-attachments/assets/4a26ba46-8ac8-48df-ac54-2171c81243d7)

### 📢 Crop Activity Planner (AI-Powered)
![Crop Activity Planner](https://github.com/user-attachments/assets/6e1357ef-9a47-4898-a0cc-7e6fe1191cfb)

### 📈 Mandi Price & Crop Recommendation
![Mandi Price Screenshot](https://github.com/user-attachments/assets/99e91c95-0e9c-479a-b547-ee1021c010c9).

---

## 🛠️ Tech Stack

- **Backend:** FastAPI, LangChain, Pinecone, SQLite
- **Frontend:** Streamlit
- **Machine Learning:** Scikit-learn, XGBoost, CatBoost
- **LLM & Embeddings:** OpenAI GPT-4/Groq, HuggingFace Transformers
- **APIs Integrated:** Data.gov.in Mandi Price API, Weather API
- **Voice Support:** OpenAI Whisper (STT), gTTS (TTS)

---

## ⚙️ Installation & Setup

```bash
# 1️⃣ Clone the Repository
git clone [https://github.com/vivek34561/AI-Powered-Farmer-Query-Support-and-Advisory-System-New.git](https://github.com/vivek34561/AI-Powered-Farmer-Query-Support-and-Advisory-System-New.git)
cd AI-Powered-Farmer-Query-Support-and-Advisory-System-New

# 2️⃣ Create Virtual Environment
python -m venv venv
source venv/bin/activate   # On Windows: venv\Scripts\activate

# 3️⃣ Install Dependencies
pip install -r requirements.txt

# 4️⃣ Setup Environment Variables
cp .env.example .env
# Fill in API keys (OpenAI, Pinecone, Weather API, etc.) in .env file

# 5️⃣ Install Tesseract OCR (for Soil Health Card feature)
# Windows:
# Download and install from: https://github.com/UB-Mannheim/tesseract/wiki
# Default path: C:\Program Files\Tesseract-OCR\tesseract.exe
# OR set TESSERACT_PATH in .env file

# macOS:
brew install tesseract

# Linux:
sudo apt-get install tesseract-ocr

# 6️⃣ Run the Application
streamlit run frontend.py  # Frontend
uvicorn backend:app --reload  # Backend (in separate terminal)

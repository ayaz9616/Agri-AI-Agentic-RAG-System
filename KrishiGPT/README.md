# 🌾 KrishiGpt – AI-Powered Farmer Advisory System

<p align="center">
  <img src="https://img.shields.io/badge/python-3.9+-blue.svg" alt="Python"/>
  <img src="https://img.shields.io/badge/FastAPI-backend-green.svg" alt="FastAPI"/>
  <img src="https://img.shields.io/badge/Streamlit-frontend-red.svg" alt="Streamlit"/>
  <img src="https://img.shields.io/badge/LangChain-RAG-orange.svg" alt="LangChain"/>
  <img src="https://img.shields.io/badge/ML-Scikit--learn%20%7C%20XGBoost-purple.svg" alt="ML"/>
  <img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License"/>
</p>

<p align="center">
  <strong>An AI-powered farmer advisory platform delivering real-time agricultural insights, disease prediction, and multilingual voice-enabled assistance.</strong>
</p>

<p align="center">
  <a href="https://www.youtube.com/watch?v=GMXjgJX-v4k">🎥 Demo Video</a> •
  <a href="#-features">✨ Features</a> •
  <a href="#-architecture">🏗️ Architecture</a> •
  <a href="#-tech-stack">🛠️ Tech Stack</a> •
  <a href="#-quick-start">🚀 Quick Start</a>
</p>

---

## 🎯 Overview

<p align="center">
  <img src="https://github.com/user-attachments/assets/c0608fdb-1510-4cc1-a725-36820ca65e8f" width="900"/>
</p>

AgroAssist AI is a **full-stack AI advisory system for farmers**, designed to bridge the information gap in agriculture.
It provides instant, localized, and multilingual guidance on crops, weather, mandi prices, and plant diseases — accessible via **text and voice**.

The system focuses on:

* Real-world usability for farmers
* Regional language support
* Actionable AI-driven recommendations
* End-to-end ML + GenAI integration

---

## ✨ Key Features

### 🧠 AI-Powered Farmer Advisory

* Real-time agricultural Q&A using:

  * FastAPI backend
  * LangChain-based RAG pipeline
  * Pinecone vector database
* Multilingual responses for native-language support.

### 📈 Mandi Prices & Weather Intelligence

* Live mandi price retrieval using government APIs
* Weather-based crop and activity recommendations
* Helps farmers make market-aware decisions.

### 🎙️ Voice-Enabled Assistance

* Speech-to-text for farmer queries
* Text-to-speech for AI responses
* Designed for hands-free and low-literacy usage.

### 📊 Interactive Farmer Dashboard

* Streamlit-based UI with:

  * AI chatbot
  * Voice input
  * Crop recommendations
  * Market and weather insights.

### 🩺 Crop Disease Prediction

* Machine learning pipeline for early disease detection
* Helps reduce crop loss with timely intervention
* Models trained using Scikit-learn, XGBoost, and CatBoost.

### 📢 Feedback & Escalation System

* SQLite-powered feedback storage
* Enables continuous improvement of advisory responses
* Supports escalation of unresolved farmer queries.

---

## 🏗️ Architecture

```
Farmer Input (Text / Voice)
          ↓
Speech-to-Text (Whisper)
          ↓
Query Understanding (LangChain)
          ↓
RAG Pipeline (Pinecone Vector DB)
          ↓
LLM Reasoning (GPT / Groq)
          ↓
Actionable Advice
  ├── Crop Recommendation
  ├── Mandi Price Insights
  ├── Weather Guidance
  ├── Disease Prediction
          ↓
Text + Voice Output (gTTS)
```

---

## 🛠️ Tech Stack

| Layer         | Technology                         |
| ------------- | ---------------------------------- |
| Language      | Python 3.9+                        |
| Backend       | FastAPI                            |
| Frontend      | Streamlit                          |
| RAG Framework | LangChain                          |
| Vector DB     | Pinecone                           |
| ML Models     | Scikit-learn, XGBoost, CatBoost    |
| LLMs          | OpenAI GPT-4, Groq                 |
| Embeddings    | HuggingFace Transformers           |
| Voice         | Whisper (STT), gTTS (TTS)          |
| Database      | SQLite                             |
| External APIs | Data.gov.in Mandi API, Weather API |

---

## 🚀 Quick Start

### Prerequisites

* Python 3.9+
* API keys for:

  * OpenAI or Groq
  * Pinecone
  * Weather API

### Installation

```bash
# Clone repository
git clone https://github.com/vivek34561/AI-Powered-Farmer-Query-Support-and-Advisory-System-New.git
cd AI-Powered-Farmer-Query-Support-and-Advisory-System-New

# Create virtual environment
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Environment Variables

```bash
cp .env.example .env
```

Fill in:

```
OPENAI_API_KEY=
GROQ_API_KEY=
PINECONE_API_KEY=
OPENWEATHER_API_KEY=
DATA_GOV_API_KEY=
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=
```

### Run the Application

```bash
streamlit run app.py
```

---

## 🖼️ Screenshots

### 🏠 AI Dashboard & Chatbot

![Dashboard](https://github.com/user-attachments/assets/c0608fdb-1510-4cc1-a725-36820ca65e8f)

### 🩺 Crop Disease Prediction

![Disease](https://github.com/user-attachments/assets/c636f506-2a1e-4fc0-81e1-b7791acfca45)

### 🌱 Best Crop Recommendation

![Crop](https://github.com/user-attachments/assets/4a26ba46-8ac8-48df-ac54-2171c81243d7)

### 📅 AI Crop Activity Planner

![Planner](https://github.com/user-attachments/assets/6e1357ef-9a47-4898-a0cc-7e6fe1191cfb)

### 📈 Mandi Price & Weather Insights

![Mandi](https://github.com/user-attachments/assets/99e91c95-0e9c-479a-b547-ee1021c010c9)

---

## 📅 Development Timeline

* Requirement analysis and data sourcing
* ML model training for disease prediction
* RAG pipeline with LangChain + Pinecone
* Voice integration and multilingual support
* Streamlit UI and end-to-end deployment

---

## 🔮 Future Enhancements

* Offline-first mobile support
* Image-based disease detection
* Regional dialect optimization
* Government scheme recommendation engine
* Farmer profile personalization

---

## 👨‍💻 Author

Vivek Kumar Gupta
AI Engineering Student | Building AI systems for real-world impact

GitHub: [https://github.com/vivek34561](https://github.com/vivek34561)
LinkedIn: [https://linkedin.com/in/vivek-gupta-0400452b6](https://linkedin.com/in/vivek-gupta-0400452b6)
Portfolio: [https://resume-sepia-seven.vercel.app/](https://resume-sepia-seven.vercel.app/)

---

## 📄 License

MIT License © 2025 Vivek Kumar Gupta

---

If you want next, I can:

* Align this README perfectly with internship/job descriptions
* Add an “Impact & Outcomes” section (very strong for recruiters)
* Convert this into a one-page project case study
* Create a comparison table showing why this beats traditional farmer helplines

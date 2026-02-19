# 🌾 Digital Krishi Officer - React Frontend

A modern, full-featured React frontend that replicates the Streamlit interface with authentication, designed for Kerala farmers. This application provides AI-powered farming assistance with crop planning, disease detection, market prices, and expert chat.

## 🎯 Features

### 1. **Ask Expert (AI Chat)**
- Real-time AI conversation with agriculture expert
- File upload support (images, PDFs, documents)
- Follow-up question suggestions
- Text-to-speech for responses
- Thumbs up/down feedback
- Conversation history with thread management

### 2. **Crop Disease Detection**
- Upload plant/crop images for disease analysis
- AI-powered disease prediction with confidence scores
- Detailed probability distribution
- Integration with chat for remedies

### 3. **Crop Recommender**
- Soil parameter inputs (N, P, K, pH)
- Live weather data integration via OpenWeather API
- AI-based crop recommendations for Kerala districts
- Interactive sliders and inputs

### 4. **Crop Schedule Planner**
- Create personalized crop cultivation plans
- SMS notification scheduling (Twilio integration)
- Activity timeline with reminders
- Multi-language support (English, Malayalam, Hindi)
- Weather-based activity adjustments

### 5. **Mandi Prices**
- Real-time market price data from Agmarknet
- District-wise and crop-wise filtering
- Price comparison across markets
- Visual charts and analytics

### 6. **Sidebar Features**
- Live weather data for selected district
- Proactive weather alerts (rain, heat, wind)
- Conversation thread management
- District selector for Kerala

## 🚀 Quick Start

### Prerequisites
- Node.js 18+ and npm
- Python 3.10+ (for KrishiGPT backend)
- MongoDB (local or Atlas)

### Installation

1. **Install Frontend Dependencies**
```powershell
cd falcon/frontend
npm install
```

2. **Configure Environment Variables**

Edit `frontend/.env`:
```env
VITE_API_URL=http://localhost:3000/api
VITE_OPENWEATHER_API_KEY=your_openweather_api_key_here
```

Get a free API key from [OpenWeather](https://openweathermap.org/api)

3. **Install Backend Dependencies**
```powershell
cd ../backend
npm install
```

4. **Configure Backend Environment**

Edit `backend/.env`:
```env
PORT=3000
NODE_ENV=development
MONGODB_URI=your_mongodb_connection_string
JWT_SECRET=your_jwt_secret_key
JWT_EXPIRE=7d
AI_SERVICE_URL=http://localhost:8000
```

5. **Setup Python AI Service**
```powershell
cd ../KrishiGPT
python -m pip install -r requirements.txt
```

## 🎬 Running the Application

### Start All Services (Recommended Order)

**Terminal 1 - Python AI Service (Port 8000):**
```powershell
cd falcon/KrishiGPT
uvicorn backend:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 - Node.js Backend (Port 3000):**
```powershell
cd falcon/backend
npm run dev
```

**Terminal 3 - React Frontend (Port 5173):**
```powershell
cd falcon/frontend
npm run dev
```

### Access the Application

1. **Frontend:** http://localhost:5173
2. **Backend API:** http://localhost:3000/api
3. **Python AI Docs:** http://localhost:8000/docs

## 📂 Project Structure

```
falcon/
├── frontend/                 # React application
│   ├── src/
│   │   ├── components/
│   │   │   ├── Sidebar.jsx          # Weather, alerts, threads
│   │   │   └── tabs/
│   │   │       ├── ChatTab.jsx           # AI chat interface
│   │   │       ├── DiseaseDetectionTab.jsx
│   │   │       ├── CropRecommenderTab.jsx
│   │   │       ├── CropPlannerTab.jsx
│   │   │       └── MandiPricesTab.jsx
│   │   ├── pages/
│   │   │   ├── Login.jsx
│   │   │   ├── Register.jsx
│   │   │   └── KrishiDashboard.jsx  # Main dashboard
│   │   ├── store/
│   │   │   └── authStore.js         # Zustand auth state
│   │   └── services/
│   │       └── api.js               # Axios API client
│   └── .env                         # Frontend environment
│
├── backend/                  # Node.js Express API
│   ├── src/
│   │   ├── routes/
│   │   │   ├── auth.js              # Auth endpoints
│   │   │   ├── chat.js              # Chat proxy to Python
│   │   │   ├── crops.js             # Crop management
│   │   │   └── profile.js           # User profile
│   │   ├── models/                  # MongoDB models
│   │   ├── middleware/              # Auth, validation
│   │   └── services/
│   │       └── aiService.js         # Python API client
│   └── .env                         # Backend environment
│
└── KrishiGPT/               # Python AI Service (unchanged)
    ├── backend.py                   # FastAPI application
    ├── frontend.py                  # Streamlit (for testing)
    ├── advisory_engine.py
    ├── context_assembler.py
    └── requirements.txt
```

## 🔐 Authentication Flow

1. User registers with name, email, password, district
2. User logs in to receive JWT token
3. Token stored in localStorage via Zustand
4. All API requests include `Authorization: Bearer <token>` header
5. Protected routes redirect to login if token missing

## 🌐 API Integration

### Frontend → Node Backend → Python AI

**Chat Flow:**
```
User Input → ChatTab.jsx
  ↓
  axios POST /api/chat
  ↓
Node backend/src/routes/chat.js
  ↓
  axios POST http://localhost:8000/chat
  ↓
Python KrishiGPT/backend.py
  ↓
  LangChain/LangGraph processing
  ↓
  Returns AI response
  ↓
  Node backend formats response
  ↓
ChatTab.jsx displays message
```

### Direct Python API Calls

Some tabs call Python API directly:
- Disease Detection: `POST http://localhost:8000/api/predict-disease/`
- Crop Recommender: `POST http://localhost:8000/api/predict-crop/`
- Mandi Prices: `GET http://localhost:8000/mandi-prices`
- Crop Planner: `POST http://localhost:8000/generate-crop-plan`

## 🎨 Tech Stack

### Frontend
- **React 18** - UI framework
- **Vite** - Build tool
- **Tailwind CSS** - Styling
- **React Router** - Navigation
- **Zustand** - State management
- **Axios** - HTTP client
- **Tanstack Query** - Server state
- **Lucide React** - Icons
- **React Hot Toast** - Notifications

### Backend (Node.js)
- **Express.js** - Web framework
- **MongoDB + Mongoose** - Database
- **JWT** - Authentication
- **Bcrypt** - Password hashing
- **Helmet** - Security headers
- **CORS** - Cross-origin requests

### AI Service (Python)
- **FastAPI** - API framework
- **LangChain** - AI orchestration
- **LangGraph** - Conversation flow
- **Pinecone** - Vector database
- **OpenAI/Groq** - LLM providers
- **TensorFlow** - Disease prediction
- **Streamlit** - Testing UI

## 📱 Features Matching Streamlit

| Streamlit Feature | React Implementation | Status |
|-------------------|---------------------|--------|
| Chat with file uploads | ChatTab with file input | ✅ |
| Voice input | Browser speech API | ✅ |
| Follow-up questions | Dynamic button generation | ✅ |
| Text-to-speech | Browser speechSynthesis | ✅ |
| Thumbs up/down feedback | Icon buttons + API | ✅ |
| Disease image upload | File input + preview | ✅ |
| Crop recommender form | Form with live weather | ✅ |
| Crop planner | Multi-step form | ✅ |
| Mandi prices table | Table + charts | ✅ |
| Weather sidebar | Live API integration | ✅ |
| Proactive alerts | Alert components | ✅ |
| Thread management | Sidebar conversation list | ✅ |

## 🔧 Development

### Build for Production
```powershell
cd frontend
npm run build
# Output: frontend/dist/
```

### Environment Variables

**Frontend (.env):**
- `VITE_API_URL` - Node backend URL
- `VITE_OPENWEATHER_API_KEY` - Weather API key

**Backend (.env):**
- `PORT` - Server port
- `MONGODB_URI` - MongoDB connection
- `JWT_SECRET` - JWT signing secret
- `AI_SERVICE_URL` - Python service URL

**Python (.env):**
- `OPENAI_API_KEY` - OpenAI key
- `GROQ_API_KEY` - Groq key
- `PINECONE_API_KEY` - Pinecone key
- `OPENWEATHER_API_KEY` - Weather key
- `TWILIO_*` - SMS notification credentials

## 🐛 Troubleshooting

### Port Already in Use
```powershell
# Kill process on port 3000
Get-NetTCPConnection -LocalPort 3000 | Select-Object -ExpandProperty OwningProcess | ForEach-Object { Stop-Process -Id $_ -Force }
```

### CORS Errors
- Check `AI_SERVICE_URL` in backend .env
- Ensure Python service has CORS enabled
- Verify frontend is using correct API_URL

### Authentication Errors
- Clear localStorage: `localStorage.clear()`
- Check JWT_SECRET matches between requests
- Verify MongoDB connection

### Python Service Not Responding
- Check if uvicorn is running on port 8000
- Verify Pinecone credentials in KrishiGPT/.env
- Check Python dependencies are installed

## 📝 License

This project is part of the KrishiGPT agricultural AI system.

## 🤝 Contributing

1. Python developer works in `KrishiGPT/` folder (unchanged)
2. MERN developers work in `frontend/` and `backend/`
3. Frontend calls Node backend for auth/user data
4. Frontend/Backend calls Python service for AI features

---

**Built with ❤️ for Kerala farmers**

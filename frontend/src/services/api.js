import axios from 'axios';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:3000/api';
const PYTHON_API_URL = 'http://127.0.0.1:8000';

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json'
  },
  timeout: 30000
});

const pythonAPI = axios.create({
  baseURL: PYTHON_API_URL,
  timeout: 60000
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

export const authAPI = {
  register: (data) => api.post('/auth/register', data),
  login: (data) => api.post('/auth/login', data),
  getMe: () => api.get('/auth/me')
};

export const chatAPI = {
  sendMessage: (message) => api.post('/chat', { message }),
  analyzeDisease: (data) => api.post('/chat/analyze-disease', data),
  // Human-in-the-loop: dislike → summary → officer
  submitDislike: (data) => api.post('/chat/dislike', data),
  getFeedbackReports: () => api.get('/chat/feedback-reports'),
  getFeedbackReportById: (id) => api.get(`/chat/feedback-reports/${id}`),
  respondToReport: (id, response) => api.post(`/chat/feedback-reports/${id}/respond`, { response }),
  getMyOfficerResponses: () => api.get('/chat/my-officer-responses')
};

export const cropAPI = {
  getAll: () => api.get('/crops'),
  getById: (id) => api.get(`/crops/${id}`),
  create: (data) => api.post('/crops', data),
  update: (id, data) => api.put(`/crops/${id}`, data),
  delete: (id) => api.delete(`/crops/${id}`)
};

export const profileAPI = {
  get: () => api.get('/profile'),
  update: (data) => api.put('/profile', data)
};

// Python API endpoints for Streamlit features
export const pythonAPI_endpoints = {
  // Chat & Thread Management
  loadThread: (threadId) => pythonAPI.get(`/load_thread/${threadId}`),
  logFeedback: (data) => pythonAPI.post('/log-feedback', data),
  
  // Disease Detection
  predictDisease: (formData) => pythonAPI.post('/api/predict-disease/', formData),
  
  // Crop Recommendation
  predictCrop: (data) => pythonAPI.post('/api/predict-crop/', data),
  
  // Mandi Prices
  getMandiPrices: (params) => pythonAPI.get('/mandi-prices', { params }),
  
  // Crop Planning
  createCropPlan: (data) => pythonAPI.post('/create-crop-plan', data),
  getCropPlan: (phone) => pythonAPI.get(`/get-crop-plan/${phone}`),
  updateActivityStatus: (data) => pythonAPI.post('/update-activity-status', data),
  cancelPlan: (planId) => pythonAPI.delete(`/cancel-plan/${planId}`),
  getPlanAnalytics: (planId) => pythonAPI.get(`/plan-analytics/${planId}`),
  
  // Yield Optimizer
  getYieldOptimization: (data) => pythonAPI.post('/yield-optimizer', data),
  detectSoil: (formData) => pythonAPI.post('/detect-soil', formData),
  getYieldHistory: (params) => pythonAPI.get('/yield-optimizer-history', { params }),
  
  // Voice Assistant
  voiceSpeechToText: (formData) => pythonAPI.post('/voice-stt', formData),
  voiceChat: (data) => pythonAPI.post('/voice-chat', data),
  voiceTextToSpeech: (data) => pythonAPI.post('/voice-tts', data),
  
  // File Processing
  processFileUpload: (formData) => pythonAPI.post('/process-file-upload', formData),
  
  // Notifications
  scheduleNotification: (data) => pythonAPI.post('/schedule-notification', data),
};

export default api;

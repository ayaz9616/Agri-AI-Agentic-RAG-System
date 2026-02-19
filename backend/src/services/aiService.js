import axios from 'axios';

const AI_SERVICE_URL = process.env.AI_SERVICE_URL || 'http://127.0.0.1:8000';

const aiClient = axios.create({
  baseURL: AI_SERVICE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json'
  }
});

export const sendChatMessage = async (message, userId, userProfile = {}) => {
  // Generate a thread_id for the user's conversation (could be stored in DB per user)
  const thread_id = `user_${userId}`;
  
  const { data } = await aiClient.post('/chat', {
    thread_id,
    messages: [
      {
        role: 'user',
        content: message
      }
    ],
    language: 'English',
    user_id: userId
  });
  return data;
};

export const getDiseaseAnalysis = async (imageData, cropName) => {
  const { data } = await aiClient.post('/analyze_disease', {
    image: imageData,
    crop: cropName
  });
  return data;
};

export const getCropPlan = async (cropName, plantingDate, district) => {
  const { data } = await aiClient.post('/generate_plan', {
    crop_name: cropName,
    planting_date: plantingDate,
    district
  });
  return data;
};

export const getAdvisory = async (userId) => {
  const { data } = await aiClient.get(`/advisory/${userId}`);
  return data;
};

export default {
  sendChatMessage,
  getDiseaseAnalysis,
  getCropPlan,
  getAdvisory
};

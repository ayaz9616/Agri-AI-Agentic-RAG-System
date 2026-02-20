import express from 'express';
import multer from 'multer';
import axios from 'axios';
import FormData from 'form-data';
import { protect } from '../middleware/auth.js';

const router = express.Router();
const upload = multer({ storage: multer.memoryStorage() });

const AI_SERVICE_URL = process.env.AI_SERVICE_URL || 'http://127.0.0.1:8000';

// Yield Optimizer Endpoint
router.post('/yield-optimizer', protect, async (req, res, next) => {
  try {
    const {
      crop_name,
      current_yield,
      area_acres,
      state,
      district,
      soil_type,
      irrigation_type,
      fertilizers_used,
      season,
      user_id
    } = req.body;

    // Forward request to Python AI service
    const response = await axios.post(`${AI_SERVICE_URL}/yield-optimizer`, {
      crop_name,
      current_yield: parseFloat(current_yield),
      area_acres: parseFloat(area_acres),
      state: state || 'Kerala',
      district,
      soil_type,
      irrigation_type,
      fertilizers_used,
      season,
      user_id: user_id || req.user.id
    }, {
      timeout: 90000
    });

    res.json(response.data);
  } catch (error) {
    console.error('Yield optimizer error:', error.response?.data || error.message);
    res.status(error.response?.status || 500).json({
      error: 'Failed to generate yield optimization report',
      details: error.response?.data?.detail || error.message
    });
  }
});

// Soil Detection from Image
router.post('/detect-soil', protect, upload.single('image'), async (req, res, next) => {
  try {
    if (!req.file) {
      return res.status(400).json({ error: 'No image file provided' });
    }

    const formData = new FormData();
    formData.append('image', req.file.buffer, {
      filename: req.file.originalname,
      contentType: req.file.mimetype
    });

    const response = await axios.post(`${AI_SERVICE_URL}/detect-soil`, formData, {
      headers: formData.getHeaders(),
      timeout: 30000
    });

    res.json(response.data);
  } catch (error) {
    console.error('Soil detection error:', error.response?.data || error.message);
    res.status(error.response?.status || 500).json({
      error: 'Failed to detect soil type',
      details: error.response?.data?.detail || error.message
    });
  }
});

// Yield Optimizer History
router.get('/yield-optimizer-history', protect, async (req, res, next) => {
  try {
    const { limit = 5 } = req.query;
    const user_id = req.user.id;

    const response = await axios.get(`${AI_SERVICE_URL}/yield-optimizer-history`, {
      params: { user_id, limit },
      timeout: 10000
    });

    res.json(response.data);
  } catch (error) {
    console.error('Yield optimizer history error:', error.response?.data || error.message);
    res.status(error.response?.status || 500).json({
      error: 'Failed to fetch yield optimizer history',
      details: error.response?.data?.detail || error.message
    });
  }
});

// Voice Speech-to-Text
router.post('/voice-stt', protect, upload.single('audio'), async (req, res, next) => {
  try {
    if (!req.file) {
      return res.status(400).json({ error: 'No audio file provided' });
    }

    const { language_name } = req.body;

    const formData = new FormData();
    formData.append('audio', req.file.buffer, {
      filename: 'audio.wav',
      contentType: 'audio/wav'
    });
    formData.append('language_name', language_name || 'Hindi');

    const response = await axios.post(`${AI_SERVICE_URL}/voice-stt`, formData, {
      headers: formData.getHeaders(),
      timeout: 30000
    });

    res.json(response.data);
  } catch (error) {
    console.error('Voice STT error:', error.response?.data || error.message);
    res.status(error.response?.status || 500).json({
      error: 'Failed to transcribe audio',
      details: error.response?.data?.detail || error.message
    });
  }
});

// Voice Chat (RAG-powered response)
router.post('/voice-chat', protect, async (req, res, next) => {
  try {
    const {
      text,
      conversation_history,
      language_name,
      user_id
    } = req.body;

    const response = await axios.post(`${AI_SERVICE_URL}/voice-chat`, {
      text,
      conversation_history: conversation_history || [],
      language_name: language_name || 'Hindi',
      user_id: user_id || req.user.id
    }, {
      timeout: 30000
    });

    res.json(response.data);
  } catch (error) {
    console.error('Voice chat error:', error.response?.data || error.message);
    res.status(error.response?.status || 500).json({
      error: 'Failed to get voice chat response',
      details: error.response?.data?.detail || error.message
    });
  }
});

// Voice Text-to-Speech
router.post('/voice-tts', protect, async (req, res, next) => {
  try {
    const { text, language_name } = req.body;

    const response = await axios.post(`${AI_SERVICE_URL}/voice-tts`, {
      text,
      language_name: language_name || 'Hindi'
    }, {
      timeout: 30000
    });

    res.json(response.data);
  } catch (error) {
    console.error('Voice TTS error:', error.response?.data || error.message);
    res.status(error.response?.status || 500).json({
      error: 'Failed to generate speech',
      details: error.response?.data?.detail || error.message
    });
  }
});

export default router;

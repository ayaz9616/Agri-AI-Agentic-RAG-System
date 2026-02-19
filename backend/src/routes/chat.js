import express from 'express';
import { protect } from '../middleware/auth.js';
import { sendChatMessage, getDiseaseAnalysis } from '../services/aiService.js';
import User from '../models/User.js';
import Profile from '../models/Profile.js';

const router = express.Router();

router.post('/', protect, async (req, res) => {
  try {
    const { message } = req.body;

    if (!message) {
      return res.status(400).json({ error: 'Message is required' });
    }

    const profile = await Profile.findOne({ userId: req.user._id });
    
    const userProfile = {
      district: req.user.district,
      crops: profile?.primaryCrops || [],
      farmSize: profile?.farmSize,
      soilType: profile?.soilType
    };

    const response = await sendChatMessage(message, req.user._id.toString(), userProfile);

    // Python backend returns array with single message object
    const aiMessage = Array.isArray(response) ? response[0] : response;
    
    res.json({
      success: true,
      message: aiMessage.content || aiMessage.message,
      followUpQuestions: aiMessage.follow_up_questions,
      role: aiMessage.role
    });
  } catch (error) {
    console.error('Chat error:', error.message);
    res.status(500).json({ 
      error: 'Failed to process chat message', 
      message: error.message 
    });
  }
});

router.post('/analyze-disease', protect, async (req, res) => {
  try {
    const { image, cropName } = req.body;

    if (!image || !cropName) {
      return res.status(400).json({ error: 'Image and crop name are required' });
    }

    const response = await getDiseaseAnalysis(image, cropName);

    res.json({
      success: true,
      ...response
    });
  } catch (error) {
    console.error('Disease analysis error:', error.message);
    res.status(500).json({ 
      error: 'Failed to analyze disease', 
      message: error.message 
    });
  }
});

export default router;

import express from 'express';
import axios from 'axios';
import { protect, authorize } from '../middleware/auth.js';
import { sendChatMessage, getDiseaseAnalysis } from '../services/aiService.js';
import User from '../models/User.js';
import Profile from '../models/Profile.js';
import FeedbackReport from '../models/FeedbackReport.js';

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

// POST /api/chat/dislike - Farmer dislikes a response → generate summary → store for officer
router.post('/dislike', protect, async (req, res) => {
  try {
    const { messages, dislikedMessageIndex } = req.body;
    if (!messages || !Array.isArray(messages) || dislikedMessageIndex == null) {
      return res.status(400).json({ error: 'messages and dislikedMessageIndex are required' });
    }

    const dislikedMessage = messages[dislikedMessageIndex]?.content || '';
    const PYTHON_API = process.env.AI_SERVICE_URL || 'http://127.0.0.1:8000';

    // Generate AI summary of the conversation
    let summary = 'Summary unavailable.';
    try {
      const summaryRes = await axios.post(`${PYTHON_API}/generate-conversation-summary`, {
        messages,
        disliked_message: dislikedMessage,
        farmer_name: req.user.name,
        farmer_district: req.user.district || ''
      }, { timeout: 30000 });
      summary = summaryRes.data.summary || summary;
    } catch (summaryErr) {
      console.error('Summary generation failed:', summaryErr.message);
    }

    // Save report to MongoDB
    const report = await FeedbackReport.create({
      farmerId:            req.user._id,
      farmerName:          req.user.name,
      farmerDistrict:      req.user.district || '',
      farmerPhone:         req.user.phone || '',
      messages,
      dislikedMessageIndex,
      dislikedMessage,
      summary,
      status: 'pending'
    });

    res.json({ success: true, reportId: report._id, summary });
  } catch (error) {
    console.error('Dislike route error:', error.message);
    res.status(500).json({ error: error.message });
  }
});

// GET /api/chat/feedback-reports - Officer sees reports for their district
router.get('/feedback-reports', protect, authorize('officer', 'admin'), async (req, res) => {
  try {
    const filter = req.user.role === 'officer'
      ? { farmerDistrict: req.user.district }
      : {}; // admin sees all
    const reports = await FeedbackReport.find(filter)
      .sort({ createdAt: -1 })
      .limit(50)
      .select('-messages'); // exclude full messages from list view
    res.json({ success: true, data: reports });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

// GET /api/chat/feedback-reports/:id - Full detail of one report
router.get('/feedback-reports/:id', protect, authorize('officer', 'admin'), async (req, res) => {
  try {
    const report = await FeedbackReport.findById(req.params.id);
    if (!report) return res.status(404).json({ error: 'Report not found' });
    res.json({ success: true, data: report });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

// POST /api/chat/feedback-reports/:id/respond - Officer sends response to farmer
router.post('/feedback-reports/:id/respond', protect, authorize('officer', 'admin'), async (req, res) => {
  try {
    const { response } = req.body;
    if (!response?.trim()) return res.status(400).json({ error: 'Response text is required' });

    const report = await FeedbackReport.findByIdAndUpdate(
      req.params.id,
      {
        officerResponse: response,
        respondedBy:     req.user._id,
        respondedAt:     new Date(),
        status:          'responded'
      },
      { new: true }
    );
    if (!report) return res.status(404).json({ error: 'Report not found' });
    res.json({ success: true, data: report });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

// GET /api/chat/my-officer-responses - Farmer sees officer responses to their dislikes
router.get('/my-officer-responses', protect, async (req, res) => {
  try {
    const reports = await FeedbackReport.find({
      farmerId: req.user._id,
      status:   'responded'
    }).sort({ respondedAt: -1 }).select('dislikedMessage officerResponse respondedAt summary');
    res.json({ success: true, data: reports });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

export default router;

import express from 'express';
import { protect } from '../middleware/auth.js';
import Profile from '../models/Profile.js';

const router = express.Router();

router.get('/', protect, async (req, res) => {
  try {
    const profile = await Profile.findOne({ userId: req.user._id });
    
    if (!profile) {
      return res.status(404).json({ error: 'Profile not found' });
    }

    res.json({ success: true, data: profile });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

router.put('/', protect, async (req, res) => {
  try {
    const {
      farmSize,
      farmingExperience,
      primaryCrops,
      irrigationType,
      soilType,
      farmingType,
      preferredLanguage,
      notifications
    } = req.body;

    let profile = await Profile.findOne({ userId: req.user._id });

    if (!profile) {
      profile = await Profile.create({
        userId: req.user._id,
        ...req.body
      });
    } else {
      profile = await Profile.findOneAndUpdate(
        { userId: req.user._id },
        {
          farmSize,
          farmingExperience,
          primaryCrops,
          irrigationType,
          soilType,
          farmingType,
          preferredLanguage,
          notifications
        },
        { new: true, runValidators: true }
      );
    }

    res.json({ success: true, data: profile });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

export default router;

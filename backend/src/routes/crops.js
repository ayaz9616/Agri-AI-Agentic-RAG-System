import express from 'express';
import { protect } from '../middleware/auth.js';
import { cropValidation } from '../middleware/validator.js';
import Crop from '../models/Crop.js';
import { getCropPlan } from '../services/aiService.js';

const router = express.Router();

router.get('/', protect, async (req, res) => {
  try {
    const crops = await Crop.find({ userId: req.user._id }).sort('-createdAt');
    res.json({ success: true, count: crops.length, data: crops });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

router.get('/:id', protect, async (req, res) => {
  try {
    const crop = await Crop.findById(req.params.id);

    if (!crop) {
      return res.status(404).json({ error: 'Crop not found' });
    }

    if (crop.userId.toString() !== req.user._id.toString()) {
      return res.status(403).json({ error: 'Not authorized' });
    }

    res.json({ success: true, data: crop });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

router.post('/', protect, cropValidation, async (req, res) => {
  try {
    const cropData = {
      ...req.body,
      userId: req.user._id,
      location: {
        district: req.user.district,
        ...req.body.location
      }
    };

    const crop = await Crop.create(cropData);

    try {
      const plan = await getCropPlan(
        crop.cropName,
        crop.plantingDate,
        req.user.district
      );
      crop.notes = plan.summary || '';
      await crop.save();
    } catch (aiError) {
      console.error('Failed to get crop plan:', aiError.message);
    }

    res.status(201).json({ success: true, data: crop });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

router.put('/:id', protect, async (req, res) => {
  try {
    const crop = await Crop.findById(req.params.id);

    if (!crop) {
      return res.status(404).json({ error: 'Crop not found' });
    }

    if (crop.userId.toString() !== req.user._id.toString()) {
      return res.status(403).json({ error: 'Not authorized' });
    }

    const updatedCrop = await Crop.findByIdAndUpdate(
      req.params.id,
      req.body,
      { new: true, runValidators: true }
    );

    res.json({ success: true, data: updatedCrop });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

router.delete('/:id', protect, async (req, res) => {
  try {
    const crop = await Crop.findById(req.params.id);

    if (!crop) {
      return res.status(404).json({ error: 'Crop not found' });
    }

    if (crop.userId.toString() !== req.user._id.toString()) {
      return res.status(403).json({ error: 'Not authorized' });
    }

    await crop.deleteOne();
    res.json({ success: true, message: 'Crop deleted' });
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

export default router;

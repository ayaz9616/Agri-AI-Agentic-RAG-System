import mongoose from 'mongoose';

const profileSchema = new mongoose.Schema({
  userId: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'User',
    required: true,
    unique: true
  },
  farmSize: {
    type: Number,
    min: 0
  },
  farmingExperience: {
    type: Number,
    min: 0
  },
  primaryCrops: [{
    type: String
  }],
  irrigationType: {
    type: String,
    enum: ['rainfed', 'drip', 'sprinkler', 'flood', 'mixed']
  },
  soilType: {
    type: String,
    enum: ['clay', 'loam', 'sandy', 'laterite', 'alluvial', 'mixed']
  },
  farmingType: {
    type: String,
    enum: ['organic', 'conventional', 'mixed'],
    default: 'conventional'
  },
  preferredLanguage: {
    type: String,
    enum: ['en', 'ml', 'hi'],
    default: 'en'
  },
  notifications: {
    email: { type: Boolean, default: true },
    sms: { type: Boolean, default: false },
    push: { type: Boolean, default: true }
  }
}, {
  timestamps: true
});

export default mongoose.model('Profile', profileSchema);

import mongoose from 'mongoose';

const cropSchema = new mongoose.Schema({
  userId: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'User',
    required: true
  },
  cropName: {
    type: String,
    required: true,
    trim: true
  },
  variety: {
    type: String,
    trim: true
  },
  plantingDate: {
    type: Date,
    required: true
  },
  expectedHarvestDate: {
    type: Date
  },
  currentStage: {
    type: String,
    enum: ['land_preparation', 'sowing', 'vegetative', 'flowering', 'fruiting', 'harvesting', 'completed'],
    default: 'land_preparation'
  },
  areaAcres: {
    type: Number,
    required: true,
    min: 0
  },
  location: {
    district: String,
    village: String,
    coordinates: {
      lat: Number,
      lng: Number
    }
  },
  status: {
    type: String,
    enum: ['active', 'harvested', 'failed'],
    default: 'active'
  },
  notes: String
}, {
  timestamps: true
});

export default mongoose.model('Crop', cropSchema);

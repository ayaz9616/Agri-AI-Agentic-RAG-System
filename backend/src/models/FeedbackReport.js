import mongoose from 'mongoose';

const feedbackReportSchema = new mongoose.Schema({
  farmerId:        { type: mongoose.Schema.Types.ObjectId, ref: 'User', required: true },
  farmerName:      { type: String },
  farmerDistrict:  { type: String },
  farmerPhone:     { type: String },

  messages: [{
    role:    { type: String, enum: ['user', 'assistant'] },
    content: { type: String }
  }],

  dislikedMessageIndex: { type: Number },
  dislikedMessage:      { type: String },

  summary:      { type: String },   // AI-generated conversation summary sent to officer

  officerResponse: { type: String }, // Officer's reply to farmer
  respondedBy:     { type: mongoose.Schema.Types.ObjectId, ref: 'User' },
  respondedAt:     { type: Date },

  status: {
    type: String,
    enum: ['pending', 'responded'],
    default: 'pending'
  }
}, { timestamps: true });

export default mongoose.model('FeedbackReport', feedbackReportSchema);

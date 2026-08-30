const mongoose = require('mongoose');
const { Schema } = mongoose;

const reportSchema = new mongoose.Schema({
  filename: String,
  fileSize: Number,
  status: { type: String, enum: ['processing', 'complete', 'error'], default: 'processing' },
  currentStep: { type: String, default: 'parsing' },
  searchProgress: {
    done: { type: Number, default: 0 },
    total: { type: Number, default: 0 }
  },
  trustScore: Number,
  summary: {
    verified: { type: Number, default: 0 },
    inaccurate: { type: Number, default: 0 },
    false: { type: Number, default: 0 },
    insufficient: { type: Number, default: 0 },
    total: { type: Number, default: 0 }
  },
  claims: { type: Array, default: [] },
  error: {
    code: String,
    message: String,
    details: String
  },
  createdAt: { type: Date, default: Date.now }
});

module.exports = mongoose.model('Report', reportSchema);

const mongoose = require('mongoose');
const reportStore = require('../services/reportStore');

exports.getReport = async (req, res) => {
  try {
    if (!mongoose.Types.ObjectId.isValid(req.params.id)) {
      return res.status(404).json({ error: 'Report not found' });
    }
    const report = await reportStore.getReport(req.params.id);
    if (!report) {
      return res.status(404).json({ error: 'Report not found' });
    }

    res.json(report);
  } catch (error) {
    console.error('getReport error:', error);
    res.status(500).json({ error: 'Server error fetching report' });
  }
};

exports.getStatus = async (req, res) => {
  try {
    if (!mongoose.Types.ObjectId.isValid(req.params.id)) {
      return res.status(404).json({ error: 'Report not found' });
    }
    const report = await reportStore.getReport(req.params.id);
    if (!report) {
      return res.status(404).json({ error: 'Report not found' });
    }
    const response = {
      status: report.status,
      currentStep: report.currentStep,
      error: report.error || null,
      persistence: report.persistence || null
    };
    response.progress = report.searchProgress; // Keep for safety if frontend expects it
    res.json(response);
  } catch (error) {
    console.error('getStatus error:', error);
    res.status(500).json({ error: 'Server error fetching status' });
  }
};

exports.updateStatus = async (req, res) => {
  try {
    if (!mongoose.Types.ObjectId.isValid(req.params.id)) {
      return res.status(404).json({ error: 'Report not found' });
    }
    const { step, progress, error, status } = req.body;
    const updateData = {};
    if (step) {
      updateData.currentStep = step;
    }
    if (progress) {
      updateData.searchProgress = progress;
    }
    if (status) {
      updateData.status = status;
    }
    if (Object.prototype.hasOwnProperty.call(req.body, 'error')) {
      updateData.error = error;
    }
    await reportStore.updateReport(req.params.id, updateData);
    res.json({ success: true });
  } catch (error) {
    console.error('updateStatus error:', error);
    res.status(500).json({ error: 'Server error updating status' });
  }
};

exports.getAllReports = async (req, res) => {
  try {
    const reports = await reportStore.listReports();
    res.json(reports);
  } catch (error) {
    console.error('getAllReports error:', error);
    res.status(500).json({ error: 'Server error fetching reports' });
  }
};

exports.deleteReport = async (req, res) => {
  try {
    if (!mongoose.Types.ObjectId.isValid(req.params.id)) {
      return res.status(404).json({ error: 'Report not found' });
    }
    const deleted = await reportStore.deleteReport(req.params.id);
    if (!deleted) {
      return res.status(404).json({ error: 'Report not found' });
    }
    res.json({ success: true, message: 'Report deleted successfully' });
  } catch (error) {
    console.error('deleteReport error:', error);
    res.status(500).json({ error: 'Server error deleting report' });
  }
};

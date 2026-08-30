const aiConnector = require('../services/aiConnector');
const reportStore = require('../services/reportStore');

exports.upload = async (req, res) => {
  try {
    console.log('Upload endpoint hit');
    if (!req.file) {
      console.log('No file uploaded');
      return res.status(400).json({ error: 'No file uploaded' });
    }

    const { originalname, size, path: filePath } = req.file;
    console.log('File details:', { originalname, size, filePath });

    const report = await reportStore.createReport({
      filename: originalname,
      fileSize: size,
      status: 'processing',
      currentStep: 'parsing',
      searchProgress: { done: 0, total: 0 }
    });

    console.log('Report created with ID:', report.id);

    console.log('Starting analysis for reportId:', report.id);
    // Call AI connector in background (fire and forget)
    aiConnector.analyzeInBackground(report.id, filePath);
    console.log('Started analyzeInBackground for reportId:', report.id);

    res.status(202).json({
      reportId: report.id,
      persistence: report.persistence
    });
    console.log('Sent response');
  } catch (error) {
    console.error('Upload error:', error);
    res.status(500).json({ error: 'Server error during upload' });
  }
};

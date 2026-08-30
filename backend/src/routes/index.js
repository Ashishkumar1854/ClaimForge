const express = require('express');
const multer = require('multer');
const path = require('path');
const uploadController = require('../controllers/uploadController');
const reportController = require('../controllers/reportController');

const router = express.Router();

const storage = multer.diskStorage({
  destination: function (req, file, cb) {
    cb(null, path.join(__dirname, '../../uploads'));
  },
  filename: function (req, file, cb) {
    const uniqueSuffix = Date.now() + '-' + Math.round(Math.random() * 1E9);
    cb(null, uniqueSuffix + '-' + file.originalname);
  }
});
const upload = multer({
  storage,
  limits: {
    fileSize: 20 * 1024 * 1024
  },
  fileFilter: function (req, file, cb) {
    const isPdfMime = file.mimetype === 'application/pdf';
    const isPdfExt = path.extname(file.originalname || '').toLowerCase() === '.pdf';

    if (isPdfMime || isPdfExt) {
      return cb(null, true);
    }

    const error = new Error('Only PDF files are supported');
    error.code = 'INVALID_FILE_TYPE';
    return cb(error);
  }
});

router.post('/upload', upload.single('file'), uploadController.upload);
router.get('/ping', (req, res) => res.send('pong'));
router.get('/report/:id', reportController.getReport);
router.get('/report/:id/status', reportController.getStatus);
router.post('/report/:id/status', reportController.updateStatus);
router.get('/reports', reportController.getAllReports);
router.delete('/report/:id', reportController.deleteReport);

router.use((err, req, res, next) => {
  if (err instanceof multer.MulterError) {
    if (err.code === 'LIMIT_FILE_SIZE') {
      return res.status(413).json({ error: 'PDF is too large. Maximum size is 20MB.' });
    }

    return res.status(400).json({ error: 'File upload failed', code: err.code });
  }

  if (err && err.code === 'INVALID_FILE_TYPE') {
    return res.status(400).json({ error: 'Only PDF files are supported.', code: err.code });
  }

  return next(err);
});

module.exports = router;

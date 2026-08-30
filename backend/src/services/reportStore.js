const mongoose = require('mongoose');
const Report = require('../models/Report');

const memoryReports = new Map();
const persistenceState = {
  available: false,
  mode: 'memory',
  message: 'MongoDB connection has not been established yet'
};

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function normalizeClaim(claim) {
  const normalized = { ...claim };
  if (normalized._id) {
    normalized.id = normalized._id.toString();
    delete normalized._id;
  }
  return normalized;
}

function normalizeReport(report, includeClaims = true) {
  if (!report) {
    return null;
  }

  const raw = typeof report.toObject === 'function' ? report.toObject() : clone(report);
  const normalized = { ...raw };

  normalized.id = normalized.id || (normalized._id ? normalized._id.toString() : undefined);
  delete normalized._id;
  delete normalized.__v;

  if (Array.isArray(normalized.claims)) {
    normalized.claims = includeClaims
      ? normalized.claims.map(normalizeClaim)
      : [];
  }

  normalized.summary = normalized.summary || {
    verified: 0,
    inaccurate: 0,
    false: 0,
    insufficient: 0,
    total: 0
  };

  normalized.searchProgress = normalized.searchProgress || {
    done: 0,
    total: 0
  };

  normalized.persistence = getPersistenceState();

  return normalized;
}

function mirrorReport(report) {
  if (!report || !report.id) {
    return;
  }
  memoryReports.set(report.id, clone(report));
}

function mergeNestedReport(existing, updates = {}) {
  const merged = { ...existing, ...updates };

  if (updates.searchProgress) {
    merged.searchProgress = {
      ...(existing.searchProgress || {}),
      ...updates.searchProgress
    };
  }

  if (updates.summary) {
    merged.summary = {
      ...(existing.summary || {}),
      ...updates.summary
    };
  }

  if (Object.prototype.hasOwnProperty.call(updates, 'error')) {
    merged.error = updates.error;
  }

  if (Array.isArray(updates.claims)) {
    merged.claims = updates.claims;
  }

  merged.persistence = getPersistenceState();
  return merged;
}

function getPersistenceState() {
  return { ...persistenceState };
}

async function initializePersistence(mongoUri) {
  if (!mongoUri) {
    persistenceState.available = false;
    persistenceState.mode = 'memory';
    persistenceState.message = 'MONGODB_URI is not configured';
    return getPersistenceState();
  }

  try {
    await mongoose.connect(mongoUri, {
      serverSelectionTimeoutMS: 5000,
      connectTimeoutMS: 5000
    });
    persistenceState.available = true;
    persistenceState.mode = 'mongo';
    persistenceState.message = 'MongoDB connected';
    return getPersistenceState();
  } catch (error) {
    persistenceState.available = false;
    persistenceState.mode = 'memory';
    persistenceState.message = error.message;
    console.warn('MongoDB unavailable; running in memory mode:', error.message);
    return getPersistenceState();
  }
}

async function createReport(initialData = {}) {
  const id = initialData.id || new mongoose.Types.ObjectId().toHexString();
  const report = normalizeReport({
    _id: id,
    filename: initialData.filename || '',
    fileSize: initialData.fileSize || 0,
    status: initialData.status || 'processing',
    currentStep: initialData.currentStep || 'parsing',
    searchProgress: initialData.searchProgress || { done: 0, total: 0 },
    trustScore: initialData.trustScore || 0,
    summary: initialData.summary || {
      verified: 0,
      inaccurate: 0,
      false: 0,
      total: 0
    },
    claims: initialData.claims || [],
    error: initialData.error || null,
    createdAt: initialData.createdAt || new Date()
  });

  mirrorReport(report);

  if (persistenceState.available && persistenceState.mode === 'mongo') {
    try {
      const mongoReport = new Report({
        _id: id,
        filename: report.filename,
        fileSize: report.fileSize,
        status: report.status,
        currentStep: report.currentStep,
        searchProgress: report.searchProgress,
        trustScore: report.trustScore,
        summary: report.summary,
        claims: report.claims,
        error: report.error,
        createdAt: report.createdAt
      });
      await mongoReport.save();
      const saved = normalizeReport(mongoReport);
      mirrorReport(saved);
      return saved;
    } catch (error) {
      persistenceState.available = false;
      persistenceState.mode = 'memory';
      persistenceState.message = error.message;
      console.warn('MongoDB create failed; switching to memory mode:', error.message);
    }
  }

  return clone(report);
}

async function updateReport(id, updates = {}) {
  const existing = await getReport(id);
  if (!existing) {
    return null;
  }

  const merged = normalizeReport(mergeNestedReport(existing, updates));
  mirrorReport(merged);

  if (persistenceState.available && persistenceState.mode === 'mongo') {
    try {
      const updated = await Report.findByIdAndUpdate(id, {
        ...updates,
        error: Object.prototype.hasOwnProperty.call(updates, 'error') ? updates.error : existing.error
      }, {
        returnDocument: 'after',
        runValidators: true
      });

      if (updated) {
        const saved = normalizeReport(updated);
        mirrorReport(saved);
        return saved;
      }
    } catch (error) {
      persistenceState.available = false;
      persistenceState.mode = 'memory';
      persistenceState.message = error.message;
      console.warn('MongoDB update failed; switching to memory mode:', error.message);
    }
  }

  return clone(merged);
}

async function getReport(id) {
  if (memoryReports.has(id)) {
    const memReport = memoryReports.get(id);
    if (Array.isArray(memReport.claims) && memReport.claims.length > 0) {
      return clone(memReport);
    }
  }

  if (persistenceState.available && persistenceState.mode === 'mongo') {
    try {
      const report = await Report.findById(id);
      if (!report) {
        return null;
      }
      const normalized = normalizeReport(report, true);
      mirrorReport(normalized);
      return clone(normalized);
    } catch (error) {
      persistenceState.available = false;
      persistenceState.mode = 'memory';
      persistenceState.message = error.message;
      console.warn('MongoDB read failed; switching to memory mode:', error.message);
    }
  }

  if (memoryReports.has(id)) {
    return clone(memoryReports.get(id));
  }

  return null;
}

async function listReports() {
  if (persistenceState.available && persistenceState.mode === 'mongo') {
    try {
      const reports = await Report.find({}, '-claims').sort({ createdAt: -1 });
      const normalized = reports.map(report => normalizeReport(report, false));
      // Do NOT overwrite full claims reports in memoryReports with stripped list items
      return normalized.map(clone);
    } catch (error) {
      persistenceState.available = false;
      persistenceState.mode = 'memory';
      persistenceState.message = error.message;
      console.warn('MongoDB list failed; switching to memory mode:', error.message);
    }
  }

  return Array.from(memoryReports.values())
    .map(clone)
    .filter(report => report)
    .sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt))
    .map(report => {
      const copy = { ...report };
      delete copy.claims;
      return copy;
    });
}

async function deleteReport(id) {
  let deleted = false;

  if (memoryReports.has(id)) {
    memoryReports.delete(id);
    deleted = true;
  }

  if (persistenceState.available && persistenceState.mode === 'mongo') {
    try {
      const result = await Report.findByIdAndDelete(id);
      if (result) {
        deleted = true;
      }
    } catch (error) {
      persistenceState.available = false;
      persistenceState.mode = 'memory';
      persistenceState.message = error.message;
      console.warn('MongoDB delete failed; switching to memory mode:', error.message);
    }
  }

  return deleted;
}

module.exports = {
  initializePersistence,
  getPersistenceState,
  createReport,
  updateReport,
  getReport,
  listReports,
  deleteReport
};

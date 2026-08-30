const axios = require('axios');
const reportStore = require('./reportStore');

function buildErrorPayload(error, fallbackCode, fallbackMessage) {
  if (error && error.response && error.response.data && error.response.data.error) {
    const serviceError = error.response.data.error;
    if (typeof serviceError === 'string') {
      return {
        code: fallbackCode,
        message: serviceError
      };
    }
    return {
      code: serviceError.code || fallbackCode,
      message: serviceError.message || fallbackMessage,
      details: serviceError.details || ''
    };
  }

  if (error && error.response && error.response.data && error.response.data.detail) {
    const detail = error.response.data.detail;
    return {
      code: fallbackCode,
      message: Array.isArray(detail) ? JSON.stringify(detail) : String(detail)
    };
  }

  return {
    code: fallbackCode,
    message: error && error.message ? error.message : fallbackMessage
  };
}

exports.analyzeInBackground = async (reportId, filePath) => {
  try {
    const backendPort = process.env.PORT || 3001;
    const aiServiceUrl = process.env.AI_SERVICE_URL || 'http://localhost:8000';
    const backendUrl = process.env.BACKEND_URL || `http://localhost:${backendPort}`;
    const callbackUrl = `${backendUrl}/api/report/${reportId}/status`;
    
    const fs = require('fs');
    console.log("Calling AI service at:", aiServiceUrl);
    
    // Read the file and convert to base64 to send across servers
    const fileBuffer = fs.readFileSync(filePath);
    const fileBase64 = fileBuffer.toString('base64');

    // POST to AI service
    const response = await axios.post(`${aiServiceUrl}/analyze`, { 
      fileData: fileBase64, 
      reportId: reportId.toString(),
      callback_url: callbackUrl
    }, {
      timeout: 300000, // 5 minutes timeout to prevent connection drop during long AI processing
      validateStatus: () => true
    });
    
    console.log("AI service response:", JSON.stringify(response.data).substring(0, 200) + '...');
    
    const results = response.data;
    if (response.status >= 400 || results.error) {
      const errorInfo = results.error || {
        code: 'AI_SERVICE_ERROR',
        message: 'AI service returned an error'
      };
      await reportStore.updateReport(reportId, {
        status: 'error',
        currentStep: 'parsing',
        error: errorInfo
      });
      return;
    }

    if (!Array.isArray(results.claims)) {
      await reportStore.updateReport(reportId, {
        status: 'error',
        currentStep: 'extracting',
        error: {
          code: 'MALFORMED_AI_RESPONSE',
          message: 'AI service returned an invalid response'
        }
      });
      return;
    }

    const claims = results.claims;
    
    let verified = 0, inaccurate = 0, falseCount = 0, insufficient = 0;
    
    for (let c of claims) {
      if (c.status === 'VERIFIED') verified++;
      else if (c.status === 'INACCURATE') inaccurate++;
      else if (c.status === 'FALSE') falseCount++;
      else if (c.status === 'INSUFFICIENT_EVIDENCE') insufficient++;
      else insufficient++;
    }
    
    const total = verified + inaccurate + falseCount + insufficient;
    let trustScore = 0;
    if (total > 0) {
      // Documented policy: VERIFIED = 1.0, INACCURATE = 0.5, INSUFFICIENT = 0.25, FALSE = 0.0
      trustScore = Math.round(((verified * 1.0 + inaccurate * 0.5 + insufficient * 0.25) / total) * 100);
    }
    
    // Update MongoDB report with results
    await reportStore.updateReport(reportId, {
      status: 'complete',
      currentStep: 'building',
      trustScore,
      summary: { verified, inaccurate, false: falseCount, insufficient, total },
      claims,
      searchProgress: { done: total, total },
      error: null
    });

  } catch (error) {
    const isTimeout = error.code === 'ECONNABORTED' || (error.message && error.message.includes('timeout'));
    if (isTimeout) {
      console.error(`[BACKEND][TIMEOUT] reportId=${reportId} timeout=300000ms layer=AI_SERVICE_HTTP_POST message="${error.message}"`);
    } else {
      console.error(`[BACKEND][ERROR] reportId=${reportId} layer=AI_SERVICE_HTTP_POST message="${error.message}"`);
    }
    const errorInfo = buildErrorPayload(
      error,
      isTimeout ? 'AI_SERVICE_TIMEOUT' : 'AI_ANALYSIS_FAILED',
      isTimeout ? 'AI service HTTP post timed out after 300000ms' : 'AI analysis failed'
    );
    console.error(`AI analysis failed for report ${reportId}:`, errorInfo.message);
    await reportStore.updateReport(reportId, {
      status: 'error',
      currentStep: 'parsing',
      error: errorInfo
    });
  }
};

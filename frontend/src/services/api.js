import axios from 'axios';

const apiKey = import.meta.env.VITE_API_KEY;
if (!apiKey) {
  console.error("VITE_API_KEY is missing in environment variables. API requests will fail authentication.");
}

const defaultHeaders = {
  'Content-Type': 'application/json',
};
if (apiKey) {
  defaultHeaders['X-API-Key'] = apiKey;
}

const api = axios.create({
  baseURL: '/api/v1',
  headers: defaultHeaders,
});

// ── Nodes ──────────────────────────────────────────────────
export const getNodes = () => api.get('/nodes');
export const getNode = (nodeId) => api.get(`/nodes/${nodeId}`);
export const getNodeHistory = (nodeId, limit = 50, offset = 0) =>
  api.get(`/nodes/${nodeId}/history`, { params: { limit, offset } });
export const createNode = (data) => api.post('/nodes', data);
export const updateNode = (nodeId, data) => api.patch(`/nodes/${nodeId}`, data);

// ── Scenarios ──────────────────────────────────────────────
export const getScenario = () => api.get('/nodes/scenario');
export const setScenario = (scenario) => api.post(`/nodes/scenario?scenario=${encodeURIComponent(scenario)}`);

// ── Alerts ─────────────────────────────────────────────────
export const getAlerts = (limit = 50, offset = 0) =>
  api.get('/alerts', { params: { limit, offset } });
export const createAlert = (data) => api.post('/alerts', data);
export const updateAlert = (alertId, data) => api.patch(`/alerts/${alertId}`, data);
export const acknowledgeAlert = (alertId, acknowledgedBy = 'Operator') =>
  api.post(`/alerts/${alertId}/acknowledge?acknowledged_by=${encodeURIComponent(acknowledgedBy)}`);
export const getAlertNotifications = (alertId) => api.get(`/alerts/${alertId}/notifications`);

// ── Recipients (Notification Directory) ────────────────────
export const getRecipients = (apiKey) =>
  api.get('/recipients', { headers: apiKey ? { 'X-API-Key': apiKey } : {} });
export const createRecipient = (data, apiKey) =>
  api.post('/recipients', data, { headers: apiKey ? { 'X-API-Key': apiKey } : {} });
export const deleteRecipient = (recipientId, apiKey) =>
  api.delete(`/recipients/${recipientId}`, { headers: apiKey ? { 'X-API-Key': apiKey } : {} });

// ── Detections (CV) ────────────────────────────────────────
export const getDetections = (limit = 50, offset = 0) =>
  api.get('/detections', { params: { limit, offset } });

export const uploadImage = (file, detector = 'yolo', nodeId = 'manual-upload') => {
  const formData = new FormData();
  formData.append('file', file);
  return api.post(`/detections/upload-image?detector=${detector}&node_id=${nodeId}`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
};

export const uploadVideo = (file, detector = 'yolo', nodeId = 'manual-upload') => {
  const formData = new FormData();
  formData.append('file', file);
  return api.post(`/detections/upload-video?detector=${detector}&node_id=${nodeId}`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
};

export const startCamera = (detector = 'yolo') =>
  api.post(`/detections/start-camera?detector=${detector}`);

export const stopCamera = () => api.post('/detections/stop-camera');

// ── Propagation ────────────────────────────────────────────
export const getPropagationHistory = (limit = 50, offset = 0) =>
  api.get('/propagation/history', { params: { limit, offset } });

export default api;

import apiClient from './client';

export const startCamera = async (cameraIndex = 0) => {
  const { data } = await apiClient.post('/camera/start', null, {
    params: { camera_index: cameraIndex },
  });
  return data;
};

export const stopCamera = async () => {
  const { data } = await apiClient.post('/camera/stop');
  return data;
};

export const getCameraStatus = async () => {
  const { data } = await apiClient.get('/camera/status');
  return data;
};

export const getCameraStreamUrl = (timestamp) => {
  return `/api/camera/stream?t=${timestamp}`;
};

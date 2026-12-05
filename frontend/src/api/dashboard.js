import apiClient from './client';

export const fetchHealth = async () => {
  const { data } = await apiClient.get('/health');
  return data;
};

export const fetchCameraStatus = async () => {
  const { data } = await apiClient.get('/camera/status');
  return data;
};

export const fetchVolunteers = async () => {
  const { data } = await apiClient.get('/volunteers');
  return data;
};

export const fetchStudents = async (limit = 100) => {
  const { data } = await apiClient.get('/students', { params: { limit } });
  return data;
};

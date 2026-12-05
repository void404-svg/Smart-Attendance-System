import apiClient from './client';

export const listStudents = async (limit = 100) => {
  const { data } = await apiClient.get('/students', { params: { limit } });
  return data;
};

export const getStudentById = async (studentId) => {
  const { data } = await apiClient.get(`/students/${encodeURIComponent(studentId)}`);
  return data;
};

export const createStudent = async (payload) => {
  const { data } = await apiClient.post('/students', payload);
  return data;
};

export const updateStudent = async (studentId, payload) => {
  const { data } = await apiClient.put(`/students/${encodeURIComponent(studentId)}`, payload);
  return data;
};

export const deleteStudent = async (studentId) => {
  const { data } = await apiClient.delete(`/students/${encodeURIComponent(studentId)}`);
  return data;
};

import apiClient from './client';

export const listVolunteers = async () => {
  const { data } = await apiClient.get('/volunteers');
  return data;
};

/**
 * Enrolls a consenting volunteer into temporary backend RAM.
 * Setting Content-Type to undefined lets the browser attach the multipart boundary.
 */
export const enrollVolunteer = async (name, file) => {
  const formData = new FormData();
  formData.append('name', name);
  formData.append('file', file);

  const { data } = await apiClient.post('/volunteers/enroll', formData, {
    headers: { 'Content-Type': undefined },
  });
  return data;
};

export const deleteVolunteer = async (name) => {
  const { data } = await apiClient.delete(`/volunteers/${encodeURIComponent(name)}`);
  return data;
};

import apiClient from './client';

/**
 * Sends an image to POST /api/recognize/image as multipart/form-data.
 * Setting Content-Type to undefined lets the browser attach the multipart boundary.
 */
export const recognizeImage = async (file, threshold = 0.363) => {
  const formData = new FormData();
  formData.append('file', file);

  const { data } = await apiClient.post('/recognize/image', formData, {
    params: { threshold },
    headers: { 'Content-Type': undefined },
  });
  return data;
};

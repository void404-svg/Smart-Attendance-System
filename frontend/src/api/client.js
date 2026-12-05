import axios from 'axios';

/**
 * Centralized Axios API client.
 * Uses relative '/api' baseURL, forwarded by Vite's dev proxy to http://127.0.0.1:8000.
 */
const apiClient = axios.create({
  baseURL: '/api',
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export default apiClient;

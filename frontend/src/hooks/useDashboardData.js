import { useCallback, useEffect, useState } from 'react';
import {
  fetchCameraStatus,
  fetchHealth,
  fetchStudents,
  fetchVolunteers,
} from '../api/dashboard';

const POLL_INTERVAL_MS = 10000;

/**
 * Polls dashboard endpoints in parallel using Promise.allSettled so partial
 * service errors (e.g., Firestore 503) do not break healthy sections.
 */
export function useDashboardData() {
  const [data, setData] = useState({
    health: null,
    cameraStatus: null,
    volunteers: null,
    students: null,
    studentsError: null,
  });
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [backendOffline, setBackendOffline] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);

  const fetchAndApply = useCallback(async () => {
    const [healthRes, cameraRes, volunteersRes, studentsRes] =
      await Promise.allSettled([
        fetchHealth(),
        fetchCameraStatus(),
        fetchVolunteers(),
        fetchStudents(100),
      ]);

    // If health, camera, and volunteers all failed with network/5xx errors, backend is offline
    const coreFailed =
      healthRes.status === 'rejected' &&
      cameraRes.status === 'rejected' &&
      volunteersRes.status === 'rejected';

    if (coreFailed) {
      const reason = healthRes.reason;
      const msg =
        reason?.response?.data?.detail ||
        reason?.message ||
        'Unable to reach FastAPI backend at http://127.0.0.1:8000.';
      setBackendOffline(true);
      setErrorMessage(msg);
      setLoading(false);
      setRefreshing(false);
      return;
    }

    setBackendOffline(false);
    setErrorMessage(null);

    let studentsError = null;
    if (studentsRes.status === 'rejected') {
      studentsError =
        studentsRes.reason?.response?.data?.detail ||
        studentsRes.reason?.message ||
        'Failed to load Firestore students.';
    }

    setData({
      health: healthRes.status === 'fulfilled' ? healthRes.value : null,
      cameraStatus: cameraRes.status === 'fulfilled' ? cameraRes.value : null,
      volunteers: volunteersRes.status === 'fulfilled' ? volunteersRes.value : null,
      students: studentsRes.status === 'fulfilled' ? studentsRes.value : null,
      studentsError,
    });
    setLastUpdated(new Date());
    setLoading(false);
    setRefreshing(false);
  }, []);

  const refresh = useCallback(async () => {
    setRefreshing(true);
    await fetchAndApply();
  }, [fetchAndApply]);

  useEffect(() => {
    let active = true;

    const poll = async () => {
      if (!active) return;
      await fetchAndApply();
    };

    poll();
    const intervalId = setInterval(poll, POLL_INTERVAL_MS);

    return () => {
      active = false;
      clearInterval(intervalId);
    };
  }, [fetchAndApply]);

  return {
    ...data,
    loading,
    refreshing,
    backendOffline,
    errorMessage,
    lastUpdated,
    refresh,
  };
}

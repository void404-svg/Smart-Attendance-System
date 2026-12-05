import { useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Calendar,
  Camera,
  Database,
  RefreshCw,
  ScanFace,
  Server,
  ShieldCheck,
  UserCheck,
  Users,
} from 'lucide-react';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import { useDashboardData } from '../hooks/useDashboardData';
import './DashboardPage.css';

export default function DashboardPage() {
  const {
    health,
    cameraStatus,
    volunteers,
    students,
    studentsError,
    loading,
    refreshing,
    backendOffline,
    errorMessage,
    lastUpdated,
    refresh,
  } = useDashboardData();

  const [formattedDate] = useState(() =>
    new Date().toLocaleDateString('en-US', {
      weekday: 'long',
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    })
  );

  // Derive system status indicator
  let overallLabel = 'Checking...';
  let overallTone = 'neutral';
  if (!loading) {
    if (backendOffline) {
      overallLabel = 'Backend Offline';
      overallTone = 'danger';
    } else if (health?.status === 'healthy') {
      overallLabel = 'System Healthy';
      overallTone = 'success';
    } else {
      overallLabel = 'System Degraded';
      overallTone = 'warning';
    }
  }

  const yunetLoaded = Boolean(health?.models?.yunet_loaded);
  const sfaceLoaded = Boolean(health?.models?.sface_loaded);
  const fbInitialized = Boolean(health?.firebase?.firebase_sdk_initialized);
  const firestoreConnected = Boolean(health?.firebase?.firestore_connected);
  const cameraActive = Boolean(
    cameraStatus?.camera_session_active ?? health?.camera?.camera_session_active
  );

  const volunteerCount =
    volunteers?.total_enrolled ?? health?.models?.active_enrolled_volunteers_count;

  const fbBadge = (() => {
    if (backendOffline) return { label: 'Unknown', tone: 'danger' };
    if (fbInitialized && firestoreConnected) return { label: 'Connected', tone: 'success' };
    if (fbInitialized && !firestoreConnected) return { label: 'Disconnected', tone: 'warning' };
    return { label: 'Not Configured', tone: 'danger' };
  })();

  return (
    <div className="dashboard">
      {/* Header */}
      <header className="dashboard__header">
        <div>
          <h1 className="dashboard__title">Welcome back</h1>
          <div className="dashboard__meta">
            <span className="dashboard__date">
              <Calendar size={15} />
              {formattedDate}
            </span>
            {lastUpdated && (
              <span className="dashboard__updated">
                Last synced {lastUpdated.toLocaleTimeString()}
              </span>
            )}
          </div>
        </div>

        <div className="dashboard__actions">
          <StatusBadge tone={overallTone} label={overallLabel} />
          <button
            type="button"
            className="dashboard__refresh-btn"
            onClick={refresh}
            disabled={refreshing}
          >
            <RefreshCw size={15} className={refreshing ? 'spin' : ''} />
            <span>{refreshing ? 'Refreshing...' : 'Refresh'}</span>
          </button>
        </div>
      </header>

      {/* Backend Disconnection Banner */}
      {backendOffline && (
        <div className="dashboard__alert" role="alert">
          <div className="dashboard__alert-content">
            <AlertTriangle size={20} color="#F87171" />
            <div>
              <div className="dashboard__alert-title">FastAPI Backend Disconnected</div>
              <div className="dashboard__alert-desc">
                {errorMessage || 'Ensure uvicorn is running on http://127.0.0.1:8000.'}
              </div>
            </div>
          </div>
          <button type="button" className="dashboard__retry-btn" onClick={refresh}>
            Retry Connection
          </button>
        </div>
      )}

      {/* 6 Overview Cards */}
      <section className="dashboard__grid" aria-label="System Overview Metrics">
        <StatCard
          title="Total Registered Students"
          value={
            backendOffline || studentsError
              ? '—'
              : (students?.total ?? 0)
          }
          subtitle={
            studentsError
              ? studentsError
              : 'Persistent metadata records in Cloud Firestore'
          }
          icon={Users}
          badgeLabel={
            backendOffline
              ? 'Offline'
              : studentsError
              ? 'Unavailable'
              : 'Firestore'
          }
          badgeTone={
            backendOffline || studentsError ? 'danger' : 'success'
          }
          loading={loading}
        />

        <StatCard
          title="Active Enrolled Volunteers"
          value={backendOffline ? '—' : (volunteerCount ?? 0)}
          subtitle="Temporary biometric embeddings in backend RAM only"
          icon={UserCheck}
          badgeLabel={backendOffline ? 'Offline' : 'RAM Session'}
          badgeTone={backendOffline ? 'danger' : 'neutral'}
          loading={loading}
        />

        <StatCard
          title="Face Detection Model (YuNet)"
          value={backendOffline ? '—' : yunetLoaded ? 'Ready' : 'Not Loaded'}
          subtitle="OpenCV FaceDetectorYN (face_detection_yunet_2023mar)"
          icon={ScanFace}
          badgeLabel={backendOffline ? 'Offline' : yunetLoaded ? 'Loaded' : 'Error'}
          badgeTone={backendOffline || !yunetLoaded ? 'danger' : 'success'}
          loading={loading}
        />

        <StatCard
          title="Face Recognition Model (SFace)"
          value={backendOffline ? '—' : sfaceLoaded ? 'Ready' : 'Not Loaded'}
          subtitle="OpenCV FaceRecognizerSF (face_recognition_sface_2021dec)"
          icon={ShieldCheck}
          badgeLabel={backendOffline ? 'Offline' : sfaceLoaded ? 'Loaded' : 'Error'}
          badgeTone={backendOffline || !sfaceLoaded ? 'danger' : 'success'}
          loading={loading}
        />

        <StatCard
          title="Firebase Connection"
          value={
            backendOffline
              ? '—'
              : firestoreConnected
              ? 'Live'
              : fbInitialized
              ? 'Degraded'
              : 'Offline'
          }
          subtitle={
            health?.firebase?.configuration_error ||
            health?.firebase?.connectivity_error ||
            'Firebase Admin SDK & Cloud Firestore RPC'
          }
          icon={Database}
          badgeLabel={fbBadge.label}
          badgeTone={fbBadge.tone}
          loading={loading}
        />

        <StatCard
          title="Camera Session Status"
          value={backendOffline ? '—' : cameraActive ? 'Active' : 'Idle'}
          subtitle={
            cameraActive
              ? 'Single-session webcam stream is running'
              : 'Webcam hardware released and available'
          }
          icon={Camera}
          badgeLabel={backendOffline ? 'Offline' : cameraActive ? 'Streaming' : 'Standby'}
          badgeTone={backendOffline ? 'danger' : cameraActive ? 'success' : 'neutral'}
          loading={loading}
        />
      </section>

      {/* Bottom Panels: System Health + Recent Activity */}
      <section className="dashboard__panels">
        {/* System Health Panel */}
        <div className="panel">
          <div className="panel__header">
            <div className="panel__title-group">
              <Server size={18} color="#A8FF3E" />
              <h2 className="panel__title">System Health & Connectivity</h2>
            </div>
            <StatusBadge tone={overallTone} label={overallLabel} />
          </div>

          <div className="health-list">
            <div className="health-row">
              <div>
                <div className="health-row__label">FastAPI Backend API</div>
                <div className="health-row__sub">http://127.0.0.1:8000 (proxied via /api)</div>
              </div>
              <StatusBadge
                tone={backendOffline ? 'danger' : 'success'}
                label={loading ? 'Checking...' : backendOffline ? 'Unreachable' : 'Online'}
              />
            </div>

            <div className="health-row">
              <div>
                <div className="health-row__label">Firebase Admin SDK</div>
                <div className="health-row__sub">Service account credential initialization</div>
              </div>
              <StatusBadge
                tone={backendOffline ? 'danger' : fbInitialized ? 'success' : 'danger'}
                label={
                  loading
                    ? 'Checking...'
                    : backendOffline
                    ? 'Unknown'
                    : fbInitialized
                    ? 'Initialized'
                    : 'Not Initialized'
                }
              />
            </div>

            <div className="health-row">
              <div>
                <div className="health-row__label">Cloud Firestore Database</div>
                <div className="health-row__sub">Live gRPC metadata connectivity check</div>
              </div>
              <StatusBadge
                tone={fbBadge.tone}
                label={loading ? 'Checking...' : fbBadge.label}
              />
            </div>

            <div className="health-row">
              <div>
                <div className="health-row__label">Vision Inference Pipeline</div>
                <div className="health-row__sub">YuNet detection + SFace 128-d feature extraction</div>
              </div>
              <StatusBadge
                tone={
                  backendOffline
                    ? 'danger'
                    : yunetLoaded && sfaceLoaded
                    ? 'success'
                    : 'warning'
                }
                label={
                  loading
                    ? 'Checking...'
                    : backendOffline
                    ? 'Unknown'
                    : yunetLoaded && sfaceLoaded
                    ? 'Operational'
                    : 'Partial'
                }
              />
            </div>

            {(health?.firebase?.configuration_error ||
              health?.firebase?.connectivity_error) && (
              <div className="health-error-box">
                <AlertTriangle size={16} color="#FACC15" />
                <span>
                  {health.firebase.configuration_error ||
                    health.firebase.connectivity_error}
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Recent Activity Panel (Honest Empty State) */}
        <div className="panel">
          <div className="panel__header">
            <div className="panel__title-group">
              <Activity size={18} color="#A8FF3E" />
              <h2 className="panel__title">Recent Activity</h2>
            </div>
            <StatusBadge tone="neutral" label="No Feed" />
          </div>

          <div className="empty-state">
            <div className="empty-state__icon">
              <Activity size={26} color="#9CA3AF" />
            </div>
            <h3 className="empty-state__title">No Attendance Activity Yet</h3>
            <p className="empty-state__desc">
              Attendance session logging and recognition event feeds are not yet enabled in
              the backend. Live recognition events and roll-call history will appear here once
              the attendance module is connected.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}

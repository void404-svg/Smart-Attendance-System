import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Info,
  Play,
  RefreshCw,
  ScanFace,
  ShieldAlert,
  Square,
  Trash2,
  Upload,
  UserPlus,
  Users,
  VideoOff,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import {
  getCameraStatus,
  getCameraStreamUrl,
  startCamera,
  stopCamera,
} from '../api/camera';
import { recognizeImage } from '../api/recognition';
import {
  deleteVolunteer,
  enrollVolunteer,
  listVolunteers,
} from '../api/volunteers';
import ConfirmVolunteerDeleteModal from '../components/ConfirmVolunteerDeleteModal';
import StatusBadge from '../components/StatusBadge';
import { extractApiError, validateImageFile } from '../utils/imageValidation';
import './CameraPage.css';

export default function CameraPage() {
  // --- Section 1: Live Camera State ---
  // 'loading' | 'idle' | 'starting' | 'active' | 'error'
  const [cameraState, setCameraState] = useState('loading');
  const [cameraBusy, setCameraBusy] = useState(false);
  const [cameraError, setCameraError] = useState(null);
  const [streamTimestamp, setStreamTimestamp] = useState(() => Date.now());

  // --- Section 2: Static Image Recognition State ---
  const [recFile, setRecFile] = useState(null);
  const [recPreview, setRecPreview] = useState(null);
  const [threshold, setThreshold] = useState('0.363');
  const [recognizing, setRecognizing] = useState(false);
  const [recError, setRecError] = useState(null);
  const [recResult, setRecResult] = useState(null);

  // --- Section 3: Volunteer Enrollment State ---
  const [volunteers, setVolunteers] = useState([]);
  const [volLoading, setVolLoading] = useState(true);
  const [volLoadError, setVolLoadError] = useState(null);
  const [volName, setVolName] = useState('');
  const [volFile, setVolFile] = useState(null);
  const [volPreview, setVolPreview] = useState(null);
  const [enrolling, setEnrolling] = useState(false);
  const [enrollStatus, setEnrollStatus] = useState(null); // { type: 'success'|'error', message }
  const [deleteTarget, setDeleteTarget] = useState(null);

  // Cleanup object URLs on change/unmount
  useEffect(() => {
    return () => {
      if (recPreview) URL.revokeObjectURL(recPreview);
    };
  }, [recPreview]);

  useEffect(() => {
    return () => {
      if (volPreview) URL.revokeObjectURL(volPreview);
    };
  }, [volPreview]);

  // Load initial camera status and volunteers list
  const refreshVolunteers = useCallback(async () => {
    try {
      const data = await listVolunteers();
      setVolunteers(Array.isArray(data?.volunteers) ? data.volunteers : []);
      setVolLoadError(null);
    } catch (err) {
      setVolLoadError(extractApiError(err, 'Unable to load enrolled volunteers.'));
    } finally {
      setVolLoading(false);
    }
  }, []);

  const syncCameraStatus = useCallback(async () => {
    try {
      const data = await getCameraStatus();
      const active = Boolean(data?.camera_session_active);
      setCameraState(active ? 'active' : 'idle');
      if (active) {
        setStreamTimestamp(Date.now());
      }
      setCameraError(null);
    } catch (err) {
      setCameraState('error');
      setCameraError(extractApiError(err, 'Unable to reach camera status endpoint.'));
    }
  }, []);

  useEffect(() => {
    let mounted = true;
    const init = async () => {
      if (!mounted) return;
      await Promise.allSettled([syncCameraStatus(), refreshVolunteers()]);
    };
    init();
    return () => {
      mounted = false;
    };
  }, [syncCameraStatus, refreshVolunteers]);

  // --- Camera Handlers ---
  const handleStartCamera = async () => {
    if (cameraBusy) return;
    setCameraBusy(true);
    setCameraState('starting');
    setCameraError(null);

    try {
      await startCamera(0);
      setStreamTimestamp(Date.now());
      setCameraState('active');
    } catch (err) {
      const status = err?.response?.status;
      if (status === 409) {
        // Session is already active on backend — sync to active with fresh stream key
        setStreamTimestamp(Date.now());
        setCameraState('active');
        setCameraError('A camera session is already active; attached to existing stream.');
      } else if (status === 503) {
        setCameraState('error');
        setCameraError(
          extractApiError(err, 'Webcam hardware unavailable or in use by another app.')
        );
      } else {
        setCameraState('error');
        setCameraError(extractApiError(err, 'Failed to start camera session.'));
      }
    } finally {
      setCameraBusy(false);
    }
  };

  const handleStopCamera = async () => {
    if (cameraBusy) return;
    setCameraBusy(true);
    setCameraError(null);

    try {
      await stopCamera();
      setCameraState('idle');
    } catch (err) {
      const status = err?.response?.status;
      if (status === 409) {
        setCameraState('idle');
      } else {
        setCameraState('error');
        setCameraError(extractApiError(err, 'Failed to stop camera session.'));
      }
    } finally {
      setCameraBusy(false);
    }
  };

  const cameraBadge = (() => {
    switch (cameraState) {
      case 'active':
        return { tone: 'success', label: 'Active' };
      case 'starting':
        return { tone: 'warning', label: 'Starting...' };
      case 'error':
        return { tone: 'danger', label: 'Error' };
      case 'loading':
        return { tone: 'neutral', label: 'Checking...' };
      default:
        return { tone: 'neutral', label: 'Idle' };
    }
  })();

  // --- Image Recognition Handlers ---
  const handleRecFileChange = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const validationError = validateImageFile(file);
    if (validationError) {
      setRecError(validationError);
      setRecFile(null);
      setRecPreview(null);
      return;
    }
    setRecError(null);
    setRecResult(null);
    setRecFile(file);
    setRecPreview(URL.createObjectURL(file));
  };

  const handleRecognize = async (e) => {
    e.preventDefault();
    if (recognizing) return;

    const validationError = validateImageFile(recFile);
    if (validationError) {
      setRecError(validationError);
      return;
    }

    const parsedThreshold = Number.parseFloat(threshold);
    if (Number.isNaN(parsedThreshold) || parsedThreshold < 0 || parsedThreshold > 1) {
      setRecError('Similarity threshold must be a number between 0.0 and 1.0.');
      return;
    }

    setRecognizing(true);
    setRecError(null);

    try {
      const data = await recognizeImage(recFile, parsedThreshold);
      setRecResult(data);
    } catch (err) {
      setRecError(extractApiError(err, 'Face recognition request failed.'));
      setRecResult(null);
    } finally {
      setRecognizing(false);
    }
  };

  // --- Volunteer Enrollment Handlers ---
  const handleVolFileChange = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const validationError = validateImageFile(file);
    if (validationError) {
      setEnrollStatus({ type: 'error', message: validationError });
      setVolFile(null);
      setVolPreview(null);
      return;
    }
    setEnrollStatus(null);
    setVolFile(file);
    setVolPreview(URL.createObjectURL(file));
  };

  const handleEnrollSubmit = async (e) => {
    e.preventDefault();
    if (enrolling) return;

    const cleanedName = volName.trim();
    if (!cleanedName) {
      setEnrollStatus({ type: 'error', message: 'Participant name is required.' });
      return;
    }

    const validationError = validateImageFile(volFile);
    if (validationError) {
      setEnrollStatus({ type: 'error', message: validationError });
      return;
    }

    setEnrolling(true);
    setEnrollStatus(null);

    try {
      const res = await enrollVolunteer(cleanedName, volFile);
      setEnrollStatus({
        type: 'success',
        message: res?.message || `Enrolled "${cleanedName}" in temporary RAM.`,
      });
      setVolName('');
      setVolFile(null);
      setVolPreview(null);
      await refreshVolunteers();
    } catch (err) {
      setEnrollStatus({
        type: 'error',
        message: extractApiError(err, 'Failed to enroll volunteer.'),
      });
    } finally {
      setEnrolling(false);
    }
  };

  const handleDeleteVolunteer = async (name) => {
    await deleteVolunteer(name);
    await refreshVolunteers();
    setEnrollStatus({
      type: 'success',
      message: `Removed "${name}" from temporary RAM.`,
    });
  };

  return (
    <div className="camera-page">
      {/* Page Header */}
      <header className="camera-page__header">
        <div>
          <h1 className="camera-page__title">Live Camera & Face Recognition</h1>
          <p className="camera-page__subtitle">
            Manage the single-session webcam stream, test image-based YuNet + SFace recognition,
            and enroll temporary RAM volunteers.
          </p>
        </div>
      </header>

      {/* SECTION 1: LIVE CAMERA */}
      <section className="cam-card" aria-label="Live Camera Stream">
        <div className="cam-card__header">
          <div className="cam-card__title-group">
            <Camera size={19} color="#A8FF3E" />
            <h2 className="cam-card__title">Live Camera Feed</h2>
          </div>

          <div className="cam-card__controls">
            <StatusBadge tone={cameraBadge.tone} label={cameraBadge.label} />
            <button
              type="button"
              className="cam-btn-secondary"
              onClick={syncCameraStatus}
              disabled={cameraBusy}
              title="Refresh camera status"
            >
              <RefreshCw size={14} />
              <span>Sync</span>
            </button>
            <button
              type="button"
              className="cam-btn-primary"
              onClick={handleStartCamera}
              disabled={cameraBusy || cameraState === 'active' || cameraState === 'starting'}
            >
              <Play size={14} />
              <span>{cameraState === 'starting' ? 'Starting...' : 'Start Camera'}</span>
            </button>
            <button
              type="button"
              className="cam-btn-danger"
              onClick={handleStopCamera}
              disabled={cameraBusy || cameraState !== 'active'}
            >
              <Square size={14} />
              <span>Stop Camera</span>
            </button>
          </div>
        </div>

        <div className="cam-notice">
          <Info size={16} color="#A8FF3E" style={{ flexShrink: 0, marginTop: '1px' }} />
          <span>
            This stream displays raw webcam frames from <code>/api/camera/stream</code>.
            Continuous live face recognition and bounding boxes are not enabled on the video stream;
            use Image-Based Recognition below to run YuNet + SFace inference.
          </span>
        </div>

        {cameraError && (
          <div className="cam-alert cam-alert--error" role="alert">
            <AlertTriangle size={16} style={{ flexShrink: 0 }} />
            <span>{cameraError}</span>
          </div>
        )}

        <div className="cam-viewport">
          {cameraState === 'active' ? (
            <img
              key={streamTimestamp}
              src={getCameraStreamUrl(streamTimestamp)}
              alt="Live webcam MJPEG stream"
              className="cam-viewport__img"
              onError={() => {
                setCameraState('error');
                setCameraError('Stream connection interrupted or camera session ended.');
              }}
            />
          ) : (
            <div className="cam-viewport__placeholder">
              <div className="cam-viewport__icon">
                <VideoOff size={28} color="#9CA3AF" />
              </div>
              <div className="cam-viewport__label">
                {cameraState === 'starting'
                  ? 'Initializing webcam hardware...'
                  : 'Camera session is idle'}
              </div>
              <div className="cam-viewport__hint">
                Click &ldquo;Start Camera&rdquo; to open the single-session webcam stream.
              </div>
            </div>
          )}
        </div>
      </section>

      {/* SECTION 2 & 3 GRID */}
      <div className="cam-split-grid">
        {/* SECTION 2: IMAGE-BASED FACE RECOGNITION */}
        <section className="cam-card" aria-label="Image-Based Face Recognition">
          <div className="cam-card__header">
            <div className="cam-card__title-group">
              <ScanFace size={19} color="#A8FF3E" />
              <h2 className="cam-card__title">Image-Based Face Recognition</h2>
            </div>
            <StatusBadge tone="neutral" label="YuNet + SFace" />
          </div>

          <form onSubmit={handleRecognize} className="cam-form">
            <label className="upload-dropzone" htmlFor="rec-file-input">
              <Upload size={22} color="#A8FF3E" />
              <span className="upload-dropzone__title">
                {recFile ? recFile.name : 'Choose an image to analyze'}
              </span>
              <span className="upload-dropzone__hint">JPEG, PNG, or WebP · Max 5 MB</span>
              <input
                id="rec-file-input"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handleRecFileChange}
                className="sr-only"
              />
            </label>

            {recPreview && (
              <div className="preview-box">
                <img src={recPreview} alt="Recognition upload preview" className="preview-box__img" />
              </div>
            )}

            <div className="cam-form__row">
              <div className="cam-field">
                <label className="cam-field__label" htmlFor="threshold-input">
                  Cosine Similarity Threshold (default 0.363)
                </label>
                <input
                  id="threshold-input"
                  type="number"
                  step="0.001"
                  min="0"
                  max="1"
                  value={threshold}
                  onChange={(e) => setThreshold(e.target.value)}
                  className="cam-input"
                />
              </div>

              <button
                type="submit"
                className="cam-btn-primary cam-btn-submit"
                disabled={recognizing || !recFile}
              >
                <ScanFace size={15} />
                <span>{recognizing ? 'Analyzing...' : 'Recognize Faces'}</span>
              </button>
            </div>
          </form>

          {recError && (
            <div className="cam-alert cam-alert--error" role="alert">
              <AlertTriangle size={16} style={{ flexShrink: 0 }} />
              <span>{recError}</span>
            </div>
          )}

          {recResult && (
            <div className="rec-results">
              <div className="rec-results__summary">
                <span>Total Faces Detected</span>
                <StatusBadge
                  tone={recResult.total_faces_detected > 0 ? 'success' : 'neutral'}
                  label={`${recResult.total_faces_detected} Face${
                    recResult.total_faces_detected === 1 ? '' : 's'
                  }`}
                />
              </div>

              {recResult.total_faces_detected === 0 ? (
                <div className="rec-empty">No faces were detected in this image.</div>
              ) : (
                <div className="rec-face-list">
                  {recResult.faces.map((face, idx) => (
                    <div key={idx} className="rec-face-item">
                      <div className="rec-face-item__top">
                        <strong>
                          Face #{idx + 1}: {face.matched ? face.volunteer_name : 'Unknown'}
                        </strong>
                        <StatusBadge
                          tone={face.matched ? 'success' : 'warning'}
                          label={face.matched ? 'Matched' : 'Unknown'}
                        />
                      </div>

                      <div className="rec-metrics">
                        <div className="rec-metric">
                          <span className="rec-metric__label">YuNet Detection Confidence</span>
                          <span className="rec-metric__value">
                            {(face.detection_confidence * 100).toFixed(1)}% ({face.detection_confidence})
                          </span>
                        </div>
                        <div className="rec-metric">
                          <span className="rec-metric__label">
                            SFace Cosine Similarity (Threshold {face.threshold_used})
                          </span>
                          <span className="rec-metric__value">{face.similarity_score}</span>
                        </div>
                        <div className="rec-metric rec-metric--full">
                          <span className="rec-metric__label">Bounding Box (px)</span>
                          <code className="rec-metric__code">
                            x: {face.bounding_box?.x}, y: {face.bounding_box?.y}, w:{' '}
                            {face.bounding_box?.width}, h: {face.bounding_box?.height}
                          </code>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </section>

        {/* SECTION 3: VOLUNTEER ENROLLMENT (RAM) */}
        <section className="cam-card" aria-label="Volunteer Enrollment">
          <div className="cam-card__header">
            <div className="cam-card__title-group">
              <UserPlus size={19} color="#A8FF3E" />
              <h2 className="cam-card__title">Volunteer Enrollment (RAM Only)</h2>
            </div>
            <StatusBadge
              tone="neutral"
              label={volLoading ? 'Loading...' : `${volunteers.length} Enrolled`}
            />
          </div>

          <div className="cam-notice cam-notice--warn">
            <ShieldAlert size={16} color="#FACC15" style={{ flexShrink: 0, marginTop: '1px' }} />
            <span>
              <strong>Consent &amp; Storage Notice:</strong> Only enroll participants who have
              given explicit informed consent. Embeddings are stored temporarily in{' '}
              <strong>backend RAM</strong>, cleared on server restart, and are{' '}
              <strong>not</strong> linked to Cloud Firestore student records.
            </span>
          </div>

          <form onSubmit={handleEnrollSubmit} className="cam-form">
            <div className="cam-field">
              <label className="cam-field__label" htmlFor="volunteer-name-input">
                Consenting Participant Name
              </label>
              <input
                id="volunteer-name-input"
                type="text"
                placeholder="e.g. Volunteer Alice"
                value={volName}
                onChange={(e) => setVolName(e.target.value)}
                disabled={enrolling}
                className="cam-input"
                required
              />
            </div>

            <label className="upload-dropzone" htmlFor="vol-file-input">
              <Upload size={22} color="#A8FF3E" />
              <span className="upload-dropzone__title">
                {volFile ? volFile.name : 'Choose a clear single-face portrait'}
              </span>
              <span className="upload-dropzone__hint">JPEG, PNG, or WebP · Exactly 1 face · Max 5 MB</span>
              <input
                id="vol-file-input"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handleVolFileChange}
                disabled={enrolling}
                className="sr-only"
              />
            </label>

            {volPreview && (
              <div className="preview-box">
                <img src={volPreview} alt="Volunteer portrait preview" className="preview-box__img" />
              </div>
            )}

            <button
              type="submit"
              className="cam-btn-primary"
              disabled={enrolling || !volName.trim() || !volFile}
            >
              <UserPlus size={15} />
              <span>{enrolling ? 'Enrolling...' : 'Enroll in RAM'}</span>
            </button>
          </form>

          {enrollStatus && (
            <div
              className={`cam-alert ${
                enrollStatus.type === 'success' ? 'cam-alert--success' : 'cam-alert--error'
              }`}
              role="status"
            >
              {enrollStatus.type === 'success' ? (
                <CheckCircle2 size={16} style={{ flexShrink: 0 }} />
              ) : (
                <AlertTriangle size={16} style={{ flexShrink: 0 }} />
              )}
              <span>{enrollStatus.message}</span>
            </div>
          )}

          {/* Enrolled Volunteers List */}
          <div className="vol-list-section">
            <div className="vol-list-section__header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
                <Users size={15} color="#9CA3AF" />
                <span>Active RAM Volunteers</span>
              </div>
              <button
                type="button"
                className="cam-btn-secondary cam-btn-xs"
                onClick={refreshVolunteers}
              >
                <RefreshCw size={12} />
                <span>Refresh</span>
              </button>
            </div>

            {volLoadError ? (
              <div className="cam-alert cam-alert--error">{volLoadError}</div>
            ) : volLoading ? (
              <div className="rec-empty">Loading volunteers...</div>
            ) : volunteers.length === 0 ? (
              <div className="rec-empty">No volunteers enrolled in RAM yet.</div>
            ) : (
              <ul className="vol-list">
                {volunteers.map((v) => (
                  <li key={v.name} className="vol-list__item">
                    <div>
                      <div className="vol-list__name">{v.name}</div>
                      <div className="vol-list__meta">
                        Enrolled {new Date(v.enrolled_at).toLocaleString()}
                      </div>
                    </div>
                    <button
                      type="button"
                      className="vol-delete-btn"
                      title={`Remove ${v.name}`}
                      aria-label={`Remove ${v.name}`}
                      onClick={() => setDeleteTarget(v.name)}
                    >
                      <Trash2 size={15} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </div>

      {deleteTarget && (
        <ConfirmVolunteerDeleteModal
          volunteerName={deleteTarget}
          onClose={() => setDeleteTarget(null)}
          onConfirm={handleDeleteVolunteer}
        />
      )}
    </div>
  );
}

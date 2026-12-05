import { AlertCircle, AlertTriangle, X } from 'lucide-react';
import { useState } from 'react';
import './Modal.css';

export default function ConfirmVolunteerDeleteModal({ volunteerName, onClose, onConfirm }) {
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState(null);

  const handleConfirm = async () => {
    if (deleting) return;
    setDeleting(true);
    setError(null);
    try {
      await onConfirm(volunteerName);
      onClose();
    } catch (err) {
      const detail =
        err?.response?.data?.detail ||
        err?.message ||
        'Failed to remove volunteer from RAM.';
      setError(typeof detail === 'string' ? detail : JSON.stringify(detail));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-volunteer-title"
    >
      <div className="modal-card modal-card--sm">
        <div className="modal-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem' }}>
            <AlertTriangle size={18} color="#F87171" />
            <h2 id="delete-volunteer-title" className="modal-title">
              Remove Volunteer
            </h2>
          </div>
          <button
            type="button"
            className="modal-close"
            onClick={onClose}
            disabled={deleting}
            aria-label="Close modal"
          >
            <X size={18} />
          </button>
        </div>

        <div className="modal-body">
          {error && (
            <div className="form-error-banner" role="alert">
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
              <span>{error}</span>
            </div>
          )}

          <p style={{ fontSize: '0.9rem', color: 'var(--text-primary)', lineHeight: 1.5 }}>
            Remove <strong>{volunteerName}</strong> from temporary backend RAM?
          </p>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', lineHeight: 1.45 }}>
            This immediately purges the in-memory 128-d face embedding. Firestore student
            records are not affected.
          </p>
        </div>

        <div className="modal-footer">
          <button
            type="button"
            className="btn-secondary"
            onClick={onClose}
            disabled={deleting}
          >
            Cancel
          </button>
          <button
            type="button"
            className="btn-danger"
            onClick={handleConfirm}
            disabled={deleting}
          >
            {deleting ? 'Removing...' : 'Remove Volunteer'}
          </button>
        </div>
      </div>
    </div>
  );
}

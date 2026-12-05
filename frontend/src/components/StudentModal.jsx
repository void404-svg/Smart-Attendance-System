import { AlertCircle, X } from 'lucide-react';
import { useState } from 'react';
import './Modal.css';

export default function StudentModal({
  mode = 'add',
  initialData = null,
  onClose,
  onSubmit,
}) {
  const isEdit = mode === 'edit';

  const [form, setForm] = useState(() => ({
    student_id: initialData?.student_id ?? '',
    roll_number: initialData?.roll_number ?? '',
    full_name: initialData?.full_name ?? '',
    class_id: initialData?.class_id ?? '',
    department: initialData?.department ?? '',
    is_active: initialData?.is_active ?? true,
  }));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleChange = (field) => (e) => {
    const value = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    setForm((prev) => ({ ...prev, [field]: value }));
    if (error) setError(null);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting) return;

    const trimmedName = form.full_name.trim();
    const trimmedClass = form.class_id.trim();
    const trimmedDept = form.department.trim();

    if (!isEdit) {
      if (!form.student_id.trim() || !form.roll_number.trim()) {
        setError('Student ID and Roll Number are required.');
        return;
      }
    }

    if (!trimmedName || !trimmedClass || !trimmedDept) {
      setError('Full Name, Class ID, and Department are required.');
      return;
    }

    setSubmitting(true);
    setError(null);

    try {
      if (isEdit) {
        await onSubmit({
          full_name: trimmedName,
          class_id: trimmedClass,
          department: trimmedDept,
          is_active: form.is_active,
        });
      } else {
        await onSubmit({
          student_id: form.student_id.trim(),
          roll_number: form.roll_number.trim(),
          full_name: trimmedName,
          class_id: trimmedClass,
          department: trimmedDept,
          is_active: form.is_active,
        });
      }
      onClose();
    } catch (err) {
      const detail =
        err?.response?.data?.detail ||
        err?.message ||
        'Failed to save student record.';
      setError(typeof detail === 'string' ? detail : JSON.stringify(detail));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="student-modal-title">
      <div className="modal-card">
        <div className="modal-header">
          <h2 id="student-modal-title" className="modal-title">
            {isEdit ? 'Edit Student' : 'Add New Student'}
          </h2>
          <button
            type="button"
            className="modal-close"
            onClick={onClose}
            disabled={submitting}
            aria-label="Close modal"
          >
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="modal-body">
            {error && (
              <div className="form-error-banner" role="alert">
                <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '1px' }} />
                <span>{error}</span>
              </div>
            )}

            <div className="form-grid">
              <div className="form-field">
                <label className="form-label" htmlFor="student_id">
                  Student ID
                </label>
                <input
                  id="student_id"
                  type="text"
                  className="form-input"
                  placeholder="e.g. STU_2026_001"
                  value={form.student_id}
                  onChange={handleChange('student_id')}
                  disabled={isEdit || submitting}
                  maxLength={50}
                  required
                />
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="roll_number">
                  Roll Number
                </label>
                <input
                  id="roll_number"
                  type="text"
                  className="form-input"
                  placeholder="e.g. CS2026-001"
                  value={form.roll_number}
                  onChange={handleChange('roll_number')}
                  disabled={isEdit || submitting}
                  maxLength={50}
                  required
                />
              </div>

              <div className="form-field form-field--full">
                <label className="form-label" htmlFor="full_name">
                  Full Name
                </label>
                <input
                  id="full_name"
                  type="text"
                  className="form-input"
                  placeholder="e.g. Jane Doe"
                  value={form.full_name}
                  onChange={handleChange('full_name')}
                  disabled={submitting}
                  maxLength={100}
                  required
                />
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="class_id">
                  Class ID
                </label>
                <input
                  id="class_id"
                  type="text"
                  className="form-input"
                  placeholder="e.g. CS-Year3-A"
                  value={form.class_id}
                  onChange={handleChange('class_id')}
                  disabled={submitting}
                  maxLength={50}
                  required
                />
              </div>

              <div className="form-field">
                <label className="form-label" htmlFor="department">
                  Department
                </label>
                <input
                  id="department"
                  type="text"
                  className="form-input"
                  placeholder="e.g. Computer Science"
                  value={form.department}
                  onChange={handleChange('department')}
                  disabled={submitting}
                  maxLength={100}
                  required
                />
              </div>

              <div className="form-field form-field--full">
                <label className="form-checkbox-row" htmlFor="is_active">
                  <input
                    id="is_active"
                    type="checkbox"
                    className="form-checkbox"
                    checked={form.is_active}
                    onChange={handleChange('is_active')}
                    disabled={submitting}
                  />
                  <span style={{ fontSize: '0.86rem', color: 'var(--text-primary)' }}>
                    Active enrollment status
                  </span>
                </label>
              </div>
            </div>
          </div>

          <div className="modal-footer">
            <button
              type="button"
              className="btn-secondary"
              onClick={onClose}
              disabled={submitting}
            >
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={submitting}>
              {submitting
                ? isEdit
                  ? 'Saving...'
                  : 'Creating...'
                : isEdit
                ? 'Save Changes'
                : 'Add Student'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

import {
  AlertTriangle,
  CheckCircle2,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  Users,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  createStudent,
  deleteStudent,
  listStudents,
  updateStudent,
} from '../api/students';
import ConfirmDeleteModal from '../components/ConfirmDeleteModal';
import StatusBadge from '../components/StatusBadge';
import StudentModal from '../components/StudentModal';
import './StudentsPage.css';

export default function StudentsPage() {
  const [students, setStudents] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [loadError, setLoadError] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');

  // Modal states
  const [modalMode, setModalMode] = useState(null); // 'add' | 'edit' | null
  const [selectedStudent, setSelectedStudent] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);

  // Notification banner
  const [notification, setNotification] = useState(null); // { type: 'success' | 'error', message: string }

  const showNotification = useCallback((type, message) => {
    setNotification({ type, message });
  }, []);

  const fetchStudentsList = useCallback(async () => {
    try {
      const data = await listStudents(100);
      setStudents(Array.isArray(data?.students) ? data.students : []);
      setTotalCount(typeof data?.total === 'number' ? data.total : 0);
      setLoadError(null);
    } catch (err) {
      const detail =
        err?.response?.data?.detail ||
        err?.message ||
        'Unable to load students from FastAPI backend.';
      setLoadError(typeof detail === 'string' ? detail : JSON.stringify(detail));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    const init = async () => {
      if (!active) return;
      await fetchStudentsList();
    };
    init();
    return () => {
      active = false;
    };
  }, [fetchStudentsList]);

  const handleManualRefresh = async () => {
    setRefreshing(true);
    await fetchStudentsList();
  };

  const handleCreate = async (payload) => {
    await createStudent(payload);
    await fetchStudentsList();
    showNotification('success', `Student "${payload.full_name}" (${payload.student_id}) created.`);
  };

  const handleUpdate = async (payload) => {
    if (!selectedStudent) return;
    await updateStudent(selectedStudent.student_id, payload);
    await fetchStudentsList();
    showNotification('success', `Student "${payload.full_name}" updated.`);
  };

  const handleDelete = async (studentId) => {
    await deleteStudent(studentId);
    await fetchStudentsList();
    showNotification('success', `Student "${studentId}" permanently deleted.`);
  };

  const filteredStudents = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return students;
    return students.filter(
      (s) =>
        (s.full_name || '').toLowerCase().includes(q) ||
        (s.student_id || '').toLowerCase().includes(q) ||
        (s.roll_number || '').toLowerCase().includes(q)
    );
  }, [students, searchQuery]);

  return (
    <div className="students-page">
      {/* Header */}
      <header className="students-page__header">
        <div>
          <div className="students-page__title-row">
            <h1 className="students-page__title">Students</h1>
            <StatusBadge
              tone="neutral"
              label={loading ? 'Loading...' : `${totalCount} Total`}
            />
          </div>
          <p className="students-page__subtitle">
            Manage registered student metadata in Cloud Firestore (no face embeddings stored here).
          </p>
        </div>

        <div className="students-page__actions">
          <button
            type="button"
            className="students-btn-secondary"
            onClick={handleManualRefresh}
            disabled={refreshing}
          >
            <RefreshCw size={15} className={refreshing ? 'spin' : ''} />
            <span>{refreshing ? 'Refreshing...' : 'Refresh'}</span>
          </button>

          <button
            type="button"
            className="students-btn-primary"
            onClick={() => {
              setSelectedStudent(null);
              setModalMode('add');
            }}
          >
            <Plus size={16} strokeWidth={2.3} />
            <span>Add Student</span>
          </button>
        </div>
      </header>

      {/* Notification Banner */}
      {notification && (
        <div
          className={`students-toast ${
            notification.type === 'success' ? 'students-toast--success' : 'students-toast--error'
          }`}
          role="status"
        >
          <div className="students-toast__content">
            {notification.type === 'success' ? (
              <CheckCircle2 size={17} color="#A8FF3E" />
            ) : (
              <AlertTriangle size={17} color="#F87171" />
            )}
            <span>{notification.message}</span>
          </div>
          <button
            type="button"
            className="students-toast__close"
            onClick={() => setNotification(null)}
            aria-label="Dismiss notification"
          >
            <X size={15} />
          </button>
        </div>
      )}

      {/* Backend Error Banner */}
      {loadError && (
        <div className="students-error-banner" role="alert">
          <div className="students-error-banner__content">
            <AlertTriangle size={19} color="#F87171" />
            <div>
              <div className="students-error-banner__title">Failed to Load Students</div>
              <div className="students-error-banner__desc">{loadError}</div>
            </div>
          </div>
          <button
            type="button"
            className="students-error-banner__retry"
            onClick={handleManualRefresh}
          >
            Retry
          </button>
        </div>
      )}

      {/* Search & Table Card */}
      <div className="students-card">
        <div className="students-toolbar">
          <div className="students-search">
            <Search size={16} className="students-search__icon" />
            <input
              type="text"
              className="students-search__input"
              placeholder="Search by full name, student ID, or roll number..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              aria-label="Search students"
            />
            {searchQuery && (
              <button
                type="button"
                className="students-search__clear"
                onClick={() => setSearchQuery('')}
                aria-label="Clear search"
              >
                <X size={14} />
              </button>
            )}
          </div>
          <div className="students-toolbar__meta">
            Showing {filteredStudents.length} of {students.length} records
          </div>
        </div>

        {/* Loading Skeleton */}
        {loading ? (
          <div className="students-skeleton-list" aria-label="Loading students">
            {[1, 2, 3, 4].map((row) => (
              <div key={row} className="students-skeleton-row" />
            ))}
          </div>
        ) : filteredStudents.length === 0 ? (
          <div className="students-empty">
            <div className="students-empty__icon">
              <Users size={26} color="#9CA3AF" />
            </div>
            <h2 className="students-empty__title">
              {students.length === 0 ? 'No Students Registered' : 'No Matching Students'}
            </h2>
            <p className="students-empty__desc">
              {students.length === 0
                ? 'Click "Add Student" to create your first fictional test student record in Cloud Firestore.'
                : `No student records match "${searchQuery}".`}
            </p>
          </div>
        ) : (
          <div className="students-table-wrap">
            <table className="students-table">
              <thead>
                <tr>
                  <th>Student ID</th>
                  <th>Roll Number</th>
                  <th>Full Name</th>
                  <th>Class ID</th>
                  <th>Department</th>
                  <th>Status</th>
                  <th style={{ textAlign: 'right' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredStudents.map((student) => (
                  <tr key={student.student_id}>
                    <td>
                      <code className="students-code">{student.student_id}</code>
                    </td>
                    <td>
                      <code className="students-code">{student.roll_number}</code>
                    </td>
                    <td className="students-name">{student.full_name}</td>
                    <td>{student.class_id}</td>
                    <td>{student.department}</td>
                    <td>
                      <StatusBadge
                        tone={student.is_active ? 'success' : 'neutral'}
                        label={student.is_active ? 'Active' : 'Inactive'}
                      />
                    </td>
                    <td>
                      <div className="students-row-actions">
                        <button
                          type="button"
                          className="students-icon-btn"
                          title="Edit student"
                          aria-label={`Edit ${student.full_name}`}
                          onClick={() => {
                            setSelectedStudent(student);
                            setModalMode('edit');
                          }}
                        >
                          <Pencil size={15} />
                        </button>
                        <button
                          type="button"
                          className="students-icon-btn students-icon-btn--danger"
                          title="Delete student"
                          aria-label={`Delete ${student.full_name}`}
                          onClick={() => setDeleteTarget(student)}
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add / Edit Modal */}
      {modalMode && (
        <StudentModal
          mode={modalMode}
          initialData={selectedStudent}
          onClose={() => {
            setModalMode(null);
            setSelectedStudent(null);
          }}
          onSubmit={modalMode === 'edit' ? handleUpdate : handleCreate}
        />
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <ConfirmDeleteModal
          student={deleteTarget}
          onClose={() => setDeleteTarget(null)}
          onConfirm={handleDelete}
        />
      )}
    </div>
  );
}

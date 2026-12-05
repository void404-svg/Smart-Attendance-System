export default function PlaceholderPage({ title, description }) {
  return (
    <div style={{ padding: '2rem' }}>
      <div
        style={{
          backgroundColor: 'var(--bg-card)',
          border: '1px solid var(--border-subtle)',
          borderRadius: 'var(--radius-card)',
          padding: '1.5rem',
        }}
      >
        <h1 style={{ fontSize: '1.5rem', marginBottom: '0.5rem', color: 'var(--text-primary)' }}>
          {title}
        </h1>
        <p style={{ color: 'var(--text-secondary)', fontSize: '0.95rem' }}>
          {description}
        </p>
      </div>
    </div>
  );
}

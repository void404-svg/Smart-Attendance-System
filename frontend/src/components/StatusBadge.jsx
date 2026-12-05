export default function StatusBadge({ tone = 'neutral', label }) {
  const styles = {
    success: {
      bg: 'rgba(168, 255, 62, 0.14)',
      color: '#A8FF3E',
      border: 'rgba(168, 255, 62, 0.32)',
      dot: '#A8FF3E',
    },
    warning: {
      bg: 'rgba(250, 204, 21, 0.14)',
      color: '#FACC15',
      border: 'rgba(250, 204, 21, 0.32)',
      dot: '#FACC15',
    },
    danger: {
      bg: 'rgba(248, 113, 113, 0.14)',
      color: '#F87171',
      border: 'rgba(248, 113, 113, 0.32)',
      dot: '#F87171',
    },
    neutral: {
      bg: 'rgba(156, 163, 175, 0.14)',
      color: '#9CA3AF',
      border: 'rgba(156, 163, 175, 0.25)',
      dot: '#9CA3AF',
    },
  };

  const s = styles[tone] || styles.neutral;

  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '0.4rem',
        padding: '0.26rem 0.68rem',
        borderRadius: '999px',
        fontSize: '0.75rem',
        fontWeight: 600,
        backgroundColor: s.bg,
        color: s.color,
        border: `1px solid ${s.border}`,
        whiteSpace: 'nowrap',
      }}
    >
      <span
        style={{
          width: '6px',
          height: '6px',
          borderRadius: '999px',
          backgroundColor: s.dot,
        }}
      />
      {label}
    </span>
  );
}

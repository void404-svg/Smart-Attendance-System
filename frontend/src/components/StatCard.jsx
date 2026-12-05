import StatusBadge from './StatusBadge';
import './StatCard.css';

export default function StatCard({
  title,
  value,
  subtitle,
  icon: Icon,
  badgeLabel,
  badgeTone = 'neutral',
  loading = false,
}) {
  return (
    <div className="stat-card">
      <div className="stat-card__top">
        <div className="stat-card__icon">
          {Icon && <Icon size={20} strokeWidth={1.9} />}
        </div>
        {badgeLabel && <StatusBadge tone={badgeTone} label={loading ? 'Checking...' : badgeLabel} />}
      </div>

      <div className="stat-card__body">
        <div className="stat-card__title">{title}</div>
        {loading ? (
          <div className="stat-card__skeleton" aria-label="Loading" />
        ) : (
          <div className="stat-card__value">{value}</div>
        )}
        {subtitle && <div className="stat-card__subtitle">{subtitle}</div>}
      </div>
    </div>
  );
}

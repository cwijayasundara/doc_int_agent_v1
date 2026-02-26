import { getConfidenceLevel } from '../../types';

interface ConfidenceBadgeProps {
  score: number;
  size?: 'sm' | 'md' | 'lg';
}

const sizeClasses = {
  sm: 'text-xs px-2 py-0.5',
  md: 'text-sm px-2.5 py-1',
  lg: 'text-base px-3 py-1.5',
};

const barWidthClasses = {
  sm: 'h-1 w-12',
  md: 'h-1.5 w-16',
  lg: 'h-2 w-20',
};

export default function ConfidenceBadge({
  score,
  size = 'md',
}: ConfidenceBadgeProps) {
  const level = getConfidenceLevel(score);
  const percentage = Math.round(score * 100);

  const levelConfig = {
    high: { label: 'HIGH', badgeClass: 'confidence-high', barClass: 'confidence-bar-high' },
    medium: { label: 'MEDIUM', badgeClass: 'confidence-medium', barClass: 'confidence-bar-medium' },
    low: { label: 'LOW', badgeClass: 'confidence-low', barClass: 'confidence-bar-low' },
  };

  const config = levelConfig[level];

  return (
    <div className="flex items-center gap-2">
      <span
        className={`inline-flex items-center rounded-full font-semibold border ${config.badgeClass} ${sizeClasses[size]}`}
      >
        {percentage}% {config.label}
      </span>
      <div
        className={`${barWidthClasses[size]} bg-gray-200 rounded-full overflow-hidden`}
      >
        <div
          className={`h-full rounded-full ${config.barClass}`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}

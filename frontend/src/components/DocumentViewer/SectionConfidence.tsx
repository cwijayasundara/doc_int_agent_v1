import { getConfidenceLevel } from '../../types';

interface SectionConfidenceProps {
  sections: { name: string; confidence: number }[];
}

export default function SectionConfidence({
  sections,
}: SectionConfidenceProps) {
  if (sections.length === 0) return null;

  return (
    <div className="space-y-2">
      <h4 className="text-sm font-medium text-gray-700">
        Section Confidence Scores
      </h4>
      {sections.map((section) => {
        const level = getConfidenceLevel(section.confidence);
        const percentage = Math.round(section.confidence * 100);
        const barClass = {
          high: 'bg-green-500',
          medium: 'bg-yellow-500',
          low: 'bg-red-500',
        }[level];

        return (
          <div key={section.name} className="flex items-center gap-3">
            <span className="text-sm text-gray-600 w-32 truncate">
              {section.name}
            </span>
            <div className="flex-1 h-2 bg-gray-200 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full ${barClass}`}
                style={{ width: `${percentage}%` }}
              />
            </div>
            <span className="text-sm font-medium text-gray-700 w-12 text-right">
              {percentage}%
            </span>
          </div>
        );
      })}
    </div>
  );
}

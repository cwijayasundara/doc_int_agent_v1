import { format } from 'date-fns';
import { CheckCircle, XCircle, Edit, Clock } from 'lucide-react';

interface ReviewEvent {
  action: string;
  timestamp: string;
  notes?: string;
}

interface ReviewHistoryProps {
  events: ReviewEvent[];
}

const actionIcons: Record<string, React.ReactNode> = {
  approved: <CheckCircle size={16} className="text-green-500" />,
  rejected: <XCircle size={16} className="text-red-500" />,
  corrected: <Edit size={16} className="text-blue-500" />,
  submitted: <Clock size={16} className="text-gray-500" />,
};

export default function ReviewHistory({ events }: ReviewHistoryProps) {
  if (events.length === 0) {
    return (
      <p className="text-sm text-gray-500 py-4">No review history yet.</p>
    );
  }

  return (
    <div className="space-y-3">
      <h4 className="text-sm font-medium text-gray-700">Review History</h4>
      <div className="space-y-2">
        {events.map((event, i) => (
          <div
            key={i}
            className="flex items-start gap-3 bg-white border border-gray-200 rounded-lg p-3"
          >
            <div className="mt-0.5">
              {actionIcons[event.action] || (
                <Clock size={16} className="text-gray-400" />
              )}
            </div>
            <div className="flex-1">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-gray-800 capitalize">
                  {event.action}
                </span>
                <span className="text-xs text-gray-500">
                  {format(new Date(event.timestamp), 'MMM d, yyyy HH:mm')}
                </span>
              </div>
              {event.notes && (
                <p className="text-sm text-gray-600 mt-1">{event.notes}</p>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

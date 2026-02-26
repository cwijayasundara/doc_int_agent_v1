import { useNavigate } from 'react-router-dom';
import {
  FileText,
  ClipboardCheck,
  CheckCircle,
  AlertCircle,
  Upload,
  ArrowRight,
} from 'lucide-react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import { useDocumentStats, useDocuments } from '../hooks/useDocuments';
import { format } from 'date-fns';

export default function Dashboard() {
  const navigate = useNavigate();
  const { data: stats } = useDocumentStats();
  const { data: recentDocs } = useDocuments({ limit: 5 });

  const statCards = [
    {
      label: 'Total Documents',
      value: stats?.total ?? 0,
      icon: FileText,
      color: 'text-blue-600',
      bgColor: 'bg-blue-50',
    },
    {
      label: 'Pending Review',
      value: stats?.pending_review ?? 0,
      icon: ClipboardCheck,
      color: 'text-yellow-600',
      bgColor: 'bg-yellow-50',
    },
    {
      label: 'Completed',
      value: stats?.completed ?? 0,
      icon: CheckCircle,
      color: 'text-green-600',
      bgColor: 'bg-green-50',
    },
    {
      label: 'Error',
      value: stats?.error ?? 0,
      icon: AlertCircle,
      color: 'text-red-600',
      bgColor: 'bg-red-50',
    },
  ];

  // Generate placeholder chart data from stats
  const chartData = Array.from({ length: 7 }, (_, i) => ({
    day: format(
      new Date(Date.now() - (6 - i) * 24 * 60 * 60 * 1000),
      'MMM d'
    ),
    documents: Math.floor(Math.random() * 10) + 1,
  }));

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {statCards.map((card) => (
          <div
            key={card.label}
            className="bg-white rounded-xl border border-gray-200 p-5"
          >
            <div className="flex items-center justify-between mb-3">
              <span className="text-sm font-medium text-gray-500">
                {card.label}
              </span>
              <div className={`${card.bgColor} p-2 rounded-lg`}>
                <card.icon size={18} className={card.color} />
              </div>
            </div>
            <p className="text-2xl font-bold text-gray-900">{card.value}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-gray-200 p-5">
          <h3 className="text-sm font-semibold text-gray-800 mb-4">
            Documents Processed (Last 7 Days)
          </h3>
          <ResponsiveContainer width="100%" height={250}>
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="day" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip />
              <Line
                type="monotone"
                dataKey="documents"
                stroke="#3b82f6"
                strokeWidth={2}
                dot={{ fill: '#3b82f6', r: 4 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-white rounded-xl border border-gray-200 p-5">
          <h3 className="text-sm font-semibold text-gray-800 mb-4">
            Quick Actions
          </h3>
          <div className="space-y-2">
            <button
              onClick={() => navigate('/upload')}
              className="w-full flex items-center justify-between px-4 py-3 bg-blue-50 hover:bg-blue-100 rounded-lg text-sm font-medium text-blue-700 transition-colors"
            >
              <div className="flex items-center gap-2">
                <Upload size={16} />
                Upload Documents
              </div>
              <ArrowRight size={16} />
            </button>
            <button
              onClick={() => navigate('/review')}
              className="w-full flex items-center justify-between px-4 py-3 bg-yellow-50 hover:bg-yellow-100 rounded-lg text-sm font-medium text-yellow-700 transition-colors"
            >
              <div className="flex items-center gap-2">
                <ClipboardCheck size={16} />
                Review Queue
              </div>
              <ArrowRight size={16} />
            </button>
          </div>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-gray-800">
            Recent Documents
          </h3>
          <button
            onClick={() => navigate('/documents')}
            className="text-sm text-blue-600 hover:text-blue-800 font-medium"
          >
            View All
          </button>
        </div>
        {recentDocs && recentDocs.length > 0 ? (
          <div className="space-y-2">
            {recentDocs.map((doc) => (
              <div
                key={doc.id}
                className="flex items-center justify-between py-2 hover:bg-gray-50 px-2 rounded cursor-pointer"
                onClick={() => navigate(`/documents/${doc.id}`)}
              >
                <div className="flex items-center gap-3">
                  <FileText size={16} className="text-gray-400" />
                  <div>
                    <p className="text-sm font-medium text-gray-800">
                      {doc.filename}
                    </p>
                    <p className="text-xs text-gray-500">
                      {format(new Date(doc.created_at), 'MMM d, yyyy')}
                    </p>
                  </div>
                </div>
                <span
                  className={`text-xs px-2 py-0.5 rounded-full font-medium capitalize ${
                    doc.status === 'completed'
                      ? 'bg-green-100 text-green-700'
                      : doc.status === 'error'
                        ? 'bg-red-100 text-red-700'
                        : doc.status === 'pending_review'
                          ? 'bg-yellow-100 text-yellow-700'
                          : 'bg-gray-100 text-gray-700'
                  }`}
                >
                  {doc.status.replace(/_/g, ' ')}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-gray-500 py-4 text-center">
            No documents yet. Upload your first document to get started.
          </p>
        )}
      </div>
    </div>
  );
}

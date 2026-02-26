import { useNavigate } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';
import { usePendingReviews } from '../../hooks/useReview';
import ConfidenceBadge from '../DocumentViewer/ConfidenceBadge';
import { format } from 'date-fns';

export default function ReviewQueue() {
  const { data: documents, isLoading, refetch } = usePendingReviews();
  const navigate = useNavigate();

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-gray-500">Loading review queue...</p>
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-gray-800">
          Pending Review ({documents?.length ?? 0})
        </h3>
        <button
          onClick={() => refetch()}
          className="flex items-center gap-1.5 px-3 py-1.5 text-sm text-gray-600 hover:text-gray-800 border border-gray-300 rounded-lg hover:bg-gray-50"
        >
          <RefreshCw size={14} />
          Refresh
        </button>
      </div>

      {!documents || documents.length === 0 ? (
        <div className="text-center py-12 bg-white rounded-lg border border-gray-200">
          <p className="text-gray-500">No documents pending review</p>
        </div>
      ) : (
        <div className="bg-white rounded-lg border border-gray-200 overflow-hidden">
          <table className="w-full">
            <thead>
              <tr className="bg-gray-50 border-b border-gray-200">
                <th className="text-left px-4 py-3 text-sm font-medium text-gray-600">
                  Document Name
                </th>
                <th className="text-left px-4 py-3 text-sm font-medium text-gray-600">
                  Type
                </th>
                <th className="text-left px-4 py-3 text-sm font-medium text-gray-600">
                  Uploaded
                </th>
                <th className="text-left px-4 py-3 text-sm font-medium text-gray-600">
                  Confidence
                </th>
                <th className="text-left px-4 py-3 text-sm font-medium text-gray-600">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {documents.map((doc) => (
                <tr
                  key={doc.id}
                  className="hover:bg-gray-50 cursor-pointer"
                  onClick={() => navigate(`/review/${doc.id}`)}
                >
                  <td className="px-4 py-3 text-sm font-medium text-gray-800">
                    {doc.filename}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600 capitalize">
                    {doc.doc_type?.replace(/_/g, ' ') || 'Unknown'}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600">
                    {format(new Date(doc.created_at), 'MMM d, yyyy HH:mm')}
                  </td>
                  <td className="px-4 py-3">
                    {doc.confidence_score !== undefined ? (
                      <ConfidenceBadge score={doc.confidence_score} size="sm" />
                    ) : (
                      <span className="text-sm text-gray-400">N/A</span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        navigate(`/review/${doc.id}`);
                      }}
                      className="text-sm text-blue-600 hover:text-blue-800 font-medium"
                    >
                      Review
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

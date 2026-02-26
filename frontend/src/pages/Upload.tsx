import { useNavigate } from 'react-router-dom';
import { FileText } from 'lucide-react';
import FileUpload from '../components/upload/FileUpload';
import { useDocuments } from '../hooks/useDocuments';
import { format } from 'date-fns';

export default function Upload() {
  const navigate = useNavigate();
  const { data: recentDocs } = useDocuments({ limit: 10 });

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">
          Upload Document
        </h3>
        <FileUpload />
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">
          Recent Uploads
        </h3>
        {recentDocs && recentDocs.length > 0 ? (
          <div className="space-y-2">
            {recentDocs.map((doc) => (
              <div
                key={doc.id}
                className="flex items-center justify-between py-2.5 px-3 hover:bg-gray-50 rounded-lg cursor-pointer"
                onClick={() => navigate(`/documents/${doc.id}`)}
              >
                <div className="flex items-center gap-3">
                  <FileText size={16} className="text-gray-400" />
                  <div>
                    <p className="text-sm font-medium text-gray-800">
                      {doc.filename}
                    </p>
                    <p className="text-xs text-gray-500">
                      {(doc.file_size / 1024).toFixed(1)} KB &middot;{' '}
                      {format(new Date(doc.created_at), 'MMM d, yyyy HH:mm')}
                    </p>
                  </div>
                </div>
                <span
                  className={`text-xs px-2 py-0.5 rounded-full font-medium capitalize ${
                    doc.status === 'completed'
                      ? 'bg-green-100 text-green-700'
                      : doc.status === 'error'
                        ? 'bg-red-100 text-red-700'
                        : 'bg-blue-100 text-blue-700'
                  }`}
                >
                  {doc.status.replace(/_/g, ' ')}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-gray-500 text-center py-6">
            No documents uploaded yet.
          </p>
        )}
      </div>
    </div>
  );
}

import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, FileText } from 'lucide-react';
import { useDocument } from '../hooks/useDocuments';
import { useParsingResult } from '../hooks/useReview';
import ConfidenceBadge from '../components/DocumentViewer/ConfidenceBadge';
import MarkdownPreview from '../components/RichEditor/MarkdownPreview';
import { format } from 'date-fns';

type TabId = 'parsed' | 'classification' | 'extraction' | 'chunks';

export default function DocumentDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<TabId>('parsed');
  const { data: document, isLoading: docLoading } = useDocument(id);
  const { data: parsingResult } = useParsingResult(id);

  if (docLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-gray-500">Loading document...</p>
      </div>
    );
  }

  if (!document) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-500">Document not found</p>
      </div>
    );
  }

  const tabs: { id: TabId; label: string }[] = [
    { id: 'parsed', label: 'Parsed Content' },
    { id: 'classification', label: 'Classification' },
    { id: 'extraction', label: 'Extraction' },
    { id: 'chunks', label: 'Chunks' },
  ];

  return (
    <div className="space-y-4">
      <button
        onClick={() => navigate('/documents')}
        className="flex items-center gap-1 text-sm text-gray-600 hover:text-gray-800"
      >
        <ArrowLeft size={16} />
        Back to Documents
      </button>

      <div className="bg-white rounded-xl border border-gray-200 p-5">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-blue-50 rounded-lg flex items-center justify-center">
              <FileText size={20} className="text-blue-600" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-gray-800">
                {document.filename}
              </h2>
              <p className="text-sm text-gray-500">
                {document.file_type} &middot;{' '}
                {(document.file_size / 1024).toFixed(1)} KB &middot;{' '}
                {document.page_count ?? '?'} pages &middot; Uploaded{' '}
                {format(new Date(document.created_at), 'MMM d, yyyy HH:mm')}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span
              className={`text-xs px-2.5 py-1 rounded-full font-medium capitalize ${
                document.status === 'completed' || document.status === 'approved'
                  ? 'bg-green-100 text-green-700'
                  : document.status === 'error'
                    ? 'bg-red-100 text-red-700'
                    : document.status === 'pending_review'
                      ? 'bg-yellow-100 text-yellow-700'
                      : 'bg-blue-100 text-blue-700'
              }`}
            >
              {document.status.replace(/_/g, ' ')}
            </span>
            {document.confidence_score !== undefined && (
              <ConfidenceBadge score={document.confidence_score} />
            )}
          </div>
        </div>
        {document.customer_id && (
          <p className="text-sm text-gray-500 mt-2">
            Customer: {document.customer_id}
          </p>
        )}
        {document.error_message && (
          <div className="mt-3 bg-red-50 border border-red-200 rounded-lg p-3">
            <p className="text-sm text-red-700">{document.error_message}</p>
          </div>
        )}
      </div>

      <div className="bg-white rounded-xl border border-gray-200">
        <div className="border-b border-gray-200">
          <div className="flex">
            {tabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`px-5 py-3 text-sm font-medium border-b-2 transition-colors ${
                  activeTab === tab.id
                    ? 'border-blue-600 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="p-5">
          {activeTab === 'parsed' && (
            <div>
              {parsingResult ? (
                <div className="space-y-4">
                  <div className="flex items-center justify-between text-sm text-gray-500">
                    <span>Provider: {parsingResult.provider}</span>
                    <span>
                      Processing time:{' '}
                      {parsingResult.processing_time.toFixed(2)}s
                    </span>
                  </div>
                  <MarkdownPreview
                    content={
                      parsingResult.corrected_content ||
                      parsingResult.parsed_content.full_text
                    }
                  />
                </div>
              ) : (
                <p className="text-sm text-gray-500 py-4 text-center">
                  No parsing result available yet.
                </p>
              )}
            </div>
          )}

          {activeTab === 'classification' && (
            <div className="space-y-3">
              {document.doc_type ? (
                <div className="space-y-3">
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="text-xs text-gray-500">
                        Document Type
                      </label>
                      <p className="text-sm font-medium text-gray-800 capitalize">
                        {document.doc_type.replace(/_/g, ' ')}
                      </p>
                    </div>
                    {document.confidence_score !== undefined && (
                      <div>
                        <label className="text-xs text-gray-500">
                          Confidence
                        </label>
                        <div className="mt-1">
                          <ConfidenceBadge
                            score={document.confidence_score}
                            size="sm"
                          />
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                <p className="text-sm text-gray-500 py-4 text-center">
                  No classification result available yet.
                </p>
              )}
            </div>
          )}

          {activeTab === 'extraction' && (
            <div>
              <p className="text-sm text-gray-500 py-4 text-center">
                Extraction results will appear here once processing is complete.
              </p>
            </div>
          )}

          {activeTab === 'chunks' && (
            <div>
              <p className="text-sm text-gray-500 py-4 text-center">
                Document chunks will appear here once chunking is complete.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

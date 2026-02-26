import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useDocument } from '../hooks/useDocuments';
import {
  useParsingResult,
  useSubmitCorrection,
  useApproveDocument,
  useRejectDocument,
} from '../hooks/useReview';
import { getDocumentFile } from '../api/documents';
import DocumentViewer from '../components/DocumentViewer/DocumentViewer';
import ReviewActions from '../components/ReviewWorkflow/ReviewActions';
import ReviewQueue from '../components/ReviewWorkflow/ReviewQueue';

export default function ReviewPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [fileUrl, setFileUrl] = useState<string | null>(null);
  const [editedContent, setEditedContent] = useState<string>('');

  const { data: document } = useDocument(id);
  const { data: parsingResult } = useParsingResult(id);
  const correctionMutation = useSubmitCorrection();
  const approveMutation = useApproveDocument();
  const rejectMutation = useRejectDocument();

  useEffect(() => {
    if (id) {
      getDocumentFile(id).then(setFileUrl).catch(() => setFileUrl(null));
    }
    return () => {
      if (fileUrl) URL.revokeObjectURL(fileUrl);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  if (!id) {
    return <ReviewQueue />;
  }

  if (!document || !parsingResult) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-gray-500">Loading document for review...</p>
      </div>
    );
  }

  const handleSaveDraft = () => {
    if (editedContent) {
      correctionMutation.mutate({ id, content: editedContent });
    }
  };

  const handleApprove = () => {
    if (editedContent) {
      correctionMutation.mutate(
        { id, content: editedContent },
        {
          onSuccess: () => {
            approveMutation.mutate(id, {
              onSuccess: () => navigate('/review'),
            });
          },
        }
      );
    } else {
      approveMutation.mutate(id, {
        onSuccess: () => navigate('/review'),
      });
    }
  };

  const handleReject = (reason: string) => {
    rejectMutation.mutate(
      { id, reason },
      { onSuccess: () => navigate('/review') }
    );
  };

  const isLoading =
    correctionMutation.isPending ||
    approveMutation.isPending ||
    rejectMutation.isPending;

  return (
    <div className="flex flex-col h-[calc(100vh-8rem)]">
      <div className="flex-1 min-h-0">
        {fileUrl ? (
          <DocumentViewer
            documentName={document.filename}
            status={document.status}
            parsingResult={parsingResult}
            fileUrl={fileUrl}
            editable={true}
            onContentChange={setEditedContent}
          />
        ) : (
          <div className="flex items-center justify-center h-full bg-gray-50 rounded-lg">
            <p className="text-gray-500">
              PDF preview not available. Review the parsed content on the right.
            </p>
          </div>
        )}
      </div>
      <div className="shrink-0 bg-white border-t border-gray-200 px-4 py-3">
        <ReviewActions
          documentId={id}
          onApprove={handleApprove}
          onReject={handleReject}
          onSaveDraft={handleSaveDraft}
          isLoading={isLoading}
        />
      </div>
    </div>
  );
}

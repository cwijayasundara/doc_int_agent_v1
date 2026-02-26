import { useState } from 'react';
import PdfPanel from './PdfPanel';
import ParsedContentPanel from './ParsedContentPanel';
import ConfidenceBadge from './ConfidenceBadge';
import type { ParsingResult } from '../../types';

interface DocumentViewerProps {
  documentName: string;
  status: string;
  parsingResult: ParsingResult;
  fileUrl: string;
  editable?: boolean;
  onContentChange?: (html: string) => void;
}

export default function DocumentViewer({
  documentName,
  status,
  parsingResult,
  fileUrl,
  editable = false,
  onContentChange,
}: DocumentViewerProps) {
  const [splitPercent] = useState(50);

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between px-4 py-3 bg-white border-b border-gray-200">
        <div className="flex items-center gap-3">
          <h3 className="font-semibold text-gray-800">{documentName}</h3>
          <span className="px-2 py-0.5 text-xs font-medium rounded-full bg-gray-100 text-gray-700 capitalize">
            {status}
          </span>
        </div>
        <ConfidenceBadge score={parsingResult.confidence_score} />
      </div>
      <div className="flex-1 flex min-h-0">
        <div style={{ width: `${splitPercent}%` }} className="border-r border-gray-200">
          <PdfPanel fileUrl={fileUrl} />
        </div>
        <div style={{ width: `${100 - splitPercent}%` }}>
          <ParsedContentPanel
            parsingResult={parsingResult}
            editable={editable}
            onContentChange={onContentChange}
          />
        </div>
      </div>
    </div>
  );
}

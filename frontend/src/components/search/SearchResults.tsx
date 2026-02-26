import { useNavigate } from 'react-router-dom';
import { FileText } from 'lucide-react';
import type { SearchResult } from '../../types';

interface SearchResultsProps {
  results: SearchResult[];
}

export default function SearchResults({ results }: SearchResultsProps) {
  const navigate = useNavigate();

  if (results.length === 0) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-500">No results found</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {results.map((result, i) => (
        <div
          key={`${result.document_id}-${i}`}
          className="bg-white border border-gray-200 rounded-lg p-4 hover:border-blue-300 transition-colors cursor-pointer"
          onClick={() => navigate(`/documents/${result.document_id}`)}
        >
          <div className="flex items-start justify-between mb-2">
            <div className="flex items-center gap-2">
              <FileText size={16} className="text-blue-500" />
              <span className="font-medium text-gray-800">
                {result.document_name}
              </span>
            </div>
            <span className="text-xs bg-blue-50 text-blue-700 px-2 py-0.5 rounded-full">
              Score: {(result.relevance_score * 100).toFixed(1)}%
            </span>
          </div>
          <p className="text-sm text-gray-600 line-clamp-3">
            {result.chunk_content}
          </p>
          {result.page_numbers.length > 0 && (
            <p className="text-xs text-gray-400 mt-2">
              Pages: {result.page_numbers.join(', ')}
            </p>
          )}
        </div>
      ))}
    </div>
  );
}

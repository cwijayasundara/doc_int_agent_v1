import { useState } from 'react';
import SearchBar, {
  type SearchFilters,
} from '../components/search/SearchBar';
import SearchResults from '../components/search/SearchResults';
import ChatInterface from '../components/search/ChatInterface';
import { useHybridSearch } from '../hooks/useSearch';
import type { SearchResult } from '../types';

type TabId = 'search' | 'chat';

export default function Search() {
  const [activeTab, setActiveTab] = useState<TabId>('search');
  const [results, setResults] = useState<SearchResult[]>([]);
  const searchMutation = useHybridSearch();

  const handleSearch = (query: string, filters: SearchFilters) => {
    searchMutation.mutate(
      {
        query,
        options: {
          customer_id: filters.customer_id,
          doc_types: filters.doc_types,
        },
      },
      {
        onSuccess: (data) => setResults(data),
      }
    );
  };

  const tabs: { id: TabId; label: string }[] = [
    { id: 'search', label: 'Search Results' },
    { id: 'chat', label: 'Chat' },
  ];

  return (
    <div className="space-y-4">
      <SearchBar onSearch={handleSearch} isLoading={searchMutation.isPending} />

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

      {activeTab === 'search' && (
        <div>
          {searchMutation.isPending ? (
            <div className="flex items-center justify-center h-32">
              <p className="text-gray-500">Searching...</p>
            </div>
          ) : results.length > 0 ? (
            <SearchResults results={results} />
          ) : searchMutation.isSuccess ? (
            <div className="text-center py-12">
              <p className="text-gray-500">
                No results found. Try different search terms.
              </p>
            </div>
          ) : (
            <div className="text-center py-12">
              <p className="text-gray-500">
                Enter a search query to find relevant documents.
              </p>
            </div>
          )}
        </div>
      )}

      {activeTab === 'chat' && <ChatInterface />}
    </div>
  );
}

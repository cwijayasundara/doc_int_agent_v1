import { useState, useEffect } from 'react';
import { Save, Loader2 } from 'lucide-react';
import {
  getConfidenceThreshold,
  updateConfidenceThreshold,
} from '../api/review';

export default function Settings() {
  const [threshold, setThreshold] = useState(0.85);
  const [originalThreshold, setOriginalThreshold] = useState(0.85);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    getConfidenceThreshold()
      .then((val) => {
        setThreshold(val);
        setOriginalThreshold(val);
      })
      .catch(() => {
        // Use default
      })
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async () => {
    setSaving(true);
    setSaved(false);
    try {
      await updateConfidenceThreshold(threshold);
      setOriginalThreshold(threshold);
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch {
      // Error handled by interceptor
    } finally {
      setSaving(false);
    }
  };

  const hasChanges = threshold !== originalThreshold;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-gray-500">Loading settings...</p>
      </div>
    );
  }

  return (
    <div className="max-w-2xl space-y-6">
      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">
          Confidence Threshold
        </h3>
        <p className="text-sm text-gray-600 mb-4">
          Documents with a confidence score below this threshold will be
          automatically sent for human review.
        </p>
        <div className="space-y-3">
          <div className="flex items-center gap-4">
            <input
              type="range"
              min="0"
              max="1"
              step="0.01"
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
              className="flex-1 h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-blue-600"
            />
            <span className="text-lg font-semibold text-gray-800 min-w-[60px] text-right">
              {(threshold * 100).toFixed(0)}%
            </span>
          </div>
          <div className="flex justify-between text-xs text-gray-400">
            <span>0% (review all)</span>
            <span>100% (review none)</span>
          </div>
        </div>
        <div className="mt-4 flex items-center gap-3">
          <button
            onClick={handleSave}
            disabled={!hasChanges || saving}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {saving ? (
              <Loader2 size={16} className="animate-spin" />
            ) : (
              <Save size={16} />
            )}
            Save Changes
          </button>
          {saved && (
            <span className="text-sm text-green-600 font-medium">
              Settings saved successfully
            </span>
          )}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <h3 className="text-lg font-semibold text-gray-800 mb-4">
          Provider Configuration
        </h3>
        <p className="text-sm text-gray-500 mb-4">
          Current provider settings (configured via environment variables).
        </p>
        <div className="space-y-3">
          <div className="flex items-center justify-between py-2 border-b border-gray-100">
            <span className="text-sm text-gray-600">Parsing Provider</span>
            <span className="text-sm font-medium text-gray-800">
              Azure Document Intelligence
            </span>
          </div>
          <div className="flex items-center justify-between py-2 border-b border-gray-100">
            <span className="text-sm text-gray-600">Vector Store</span>
            <span className="text-sm font-medium text-gray-800">
              Qdrant
            </span>
          </div>
          <div className="flex items-center justify-between py-2 border-b border-gray-100">
            <span className="text-sm text-gray-600">LLM Provider</span>
            <span className="text-sm font-medium text-gray-800">
              Claude (Anthropic)
            </span>
          </div>
          <div className="flex items-center justify-between py-2">
            <span className="text-sm text-gray-600">Embedding Model</span>
            <span className="text-sm font-medium text-gray-800">
              text-embedding-3-large
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}

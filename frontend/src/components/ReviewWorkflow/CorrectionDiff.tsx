interface CorrectionDiffProps {
  original: string;
  corrected: string;
}

export default function CorrectionDiff({
  original,
  corrected,
}: CorrectionDiffProps) {
  const originalLines = original.split('\n');
  const correctedLines = corrected.split('\n');
  const maxLines = Math.max(originalLines.length, correctedLines.length);

  return (
    <div className="border border-gray-200 rounded-lg overflow-hidden">
      <div className="grid grid-cols-2 bg-gray-50 border-b border-gray-200">
        <div className="px-4 py-2 text-sm font-medium text-gray-600 border-r border-gray-200">
          Original
        </div>
        <div className="px-4 py-2 text-sm font-medium text-gray-600">
          Corrected
        </div>
      </div>
      <div className="max-h-96 overflow-auto">
        {Array.from({ length: maxLines }).map((_, i) => {
          const origLine = originalLines[i] || '';
          const corrLine = correctedLines[i] || '';
          const isDifferent = origLine !== corrLine;

          return (
            <div key={i} className="grid grid-cols-2 border-b border-gray-100">
              <div
                className={`px-4 py-1 text-sm font-mono border-r border-gray-200 ${
                  isDifferent && origLine ? 'bg-red-50 text-red-800' : ''
                }`}
              >
                <span className="text-gray-400 mr-2 select-none text-xs">
                  {i + 1}
                </span>
                {origLine}
              </div>
              <div
                className={`px-4 py-1 text-sm font-mono ${
                  isDifferent && corrLine ? 'bg-green-50 text-green-800' : ''
                }`}
              >
                <span className="text-gray-400 mr-2 select-none text-xs">
                  {i + 1}
                </span>
                {corrLine}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

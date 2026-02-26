import { useMemo } from 'react';
import RichEditor from '../RichEditor/RichEditor';
import SectionConfidence from './SectionConfidence';
import type { ParsingResult } from '../../types';

interface ParsedContentPanelProps {
  parsingResult: ParsingResult;
  editable: boolean;
  onContentChange?: (html: string) => void;
}

export default function ParsedContentPanel({
  parsingResult,
  editable,
  onContentChange,
}: ParsedContentPanelProps) {
  const content = parsingResult.corrected_content || parsingResult.parsed_content.full_text;

  const sectionConfidences = useMemo(() => {
    return Object.entries(parsingResult.section_confidences || {}).map(
      ([name, confidence]) => ({ name, confidence })
    );
  }, [parsingResult.section_confidences]);

  return (
    <div className="flex flex-col h-full bg-white">
      <div className="px-4 py-3 border-b border-gray-200 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-gray-700">
            Parsed Content
          </h3>
          <span className="text-xs text-gray-500">
            Provider: {parsingResult.provider}
          </span>
        </div>
        {sectionConfidences.length > 0 && (
          <SectionConfidence sections={sectionConfidences} />
        )}
      </div>
      <div className="flex-1 overflow-auto p-4">
        <RichEditor
          content={content}
          editable={editable}
          onChange={onContentChange}
        />
      </div>
    </div>
  );
}

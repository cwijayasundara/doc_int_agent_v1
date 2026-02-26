import RichEditor from './RichEditor';

interface MarkdownPreviewProps {
  content: string;
}

export default function MarkdownPreview({ content }: MarkdownPreviewProps) {
  return <RichEditor content={content} editable={false} />;
}

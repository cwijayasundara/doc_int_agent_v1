interface ParsedTable {
  headers: string[];
  rows: string[][];
}

export function parseMarkdownTable(markdown: string): ParsedTable | null {
  const lines = markdown.trim().split('\n');
  if (lines.length < 3) return null;

  const headerLine = lines[0];
  const separatorLine = lines[1];

  if (!separatorLine.includes('---')) return null;

  const headers = headerLine
    .split('|')
    .map((h) => h.trim())
    .filter(Boolean);

  const rows = lines.slice(2).map((line) =>
    line
      .split('|')
      .map((c) => c.trim())
      .filter(Boolean)
  );

  return { headers, rows };
}

interface TableRendererProps {
  markdown: string;
}

export default function TableRenderer({ markdown }: TableRendererProps) {
  const parsed = parseMarkdownTable(markdown);
  if (!parsed) return <pre className="text-sm text-gray-600">{markdown}</pre>;

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse border border-gray-300">
        <thead>
          <tr>
            {parsed.headers.map((header, i) => (
              <th
                key={i}
                className="bg-gray-100 border border-gray-300 px-3 py-2 text-left text-sm font-semibold"
              >
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {parsed.rows.map((row, ri) => (
            <tr key={ri} className="hover:bg-gray-50">
              {row.map((cell, ci) => (
                <td
                  key={ci}
                  className="border border-gray-300 px-3 py-2 text-sm"
                >
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

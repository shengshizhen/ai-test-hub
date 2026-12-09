import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export default function MarkdownReport({ content }) {
  if (!content?.trim()) return <div className="workflow-report-content">尚未生成报告</div>;
  return (
    <div className="markdown markdown-report" aria-label="报告内容">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={{
        table: ({ node: _node, ...props }) => <div className="table-wrap"><table {...props} /></div>,
        a: ({ node: _node, ...props }) => <a {...props} target="_blank" rel="noreferrer" />,
      }}>
        {content}
      </ReactMarkdown>
    </div>
  );
}

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

// react-markdown 渲染包装。assistant 输出多为 markdown（测试用例表格、代码块等）。
export default function Markdown({ children }) {
  return (
    <div className="markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          // 表格需要外层 overflow，避免溢出消息气泡
          table: ({ node, ...props }) => (
            <div className="table-wrap">
              <table {...props} />
            </div>
          ),
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}

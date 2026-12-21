import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export function Markdown({ children }: { children: string }) {
  return <div className="markdown"><ReactMarkdown remarkPlugins={[remarkGfm]} skipHtml components={{
    a: ({ children, ...props }) => <a {...props} target="_blank" rel="noopener noreferrer">{children}</a>,
    // Avoid remote tracking images in model-generated content.
    img: ({ alt }) => <span className="muted">{alt || "Image"}</span>,
  }}>{children}</ReactMarkdown></div>;
}

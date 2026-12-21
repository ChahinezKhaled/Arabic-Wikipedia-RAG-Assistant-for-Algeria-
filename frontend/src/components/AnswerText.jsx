import { Fragment } from "react";

const INLINE_RE = /(\*\*[^*\n]+\*\*|\[\d{1,2}\])/g;
const CITATION_RE = /^\[(\d{1,2})\]$/;

function renderInline(text, sourceCount, onOpenSource) {
  const parts = text.split(INLINE_RE).filter((part) => part !== "");
  return parts.map((part, index) => {
    const citation = part.match(CITATION_RE);
    if (citation) {
      const number = Number(citation[1]);
      if (number >= 1 && number <= sourceCount) {
        return (
          <button
            key={`${part}-${index}`}
            type="button"
            className="citation-chip"
            onClick={(event) => {
              event.stopPropagation();
              onOpenSource?.(number);
            }}
            aria-label={`عرض المصدر رقم ${number}`}
            title={`عرض المقطع من المصدر ${number}`}
          >
            {number}
          </button>
        );
      }
      return <Fragment key={`${part}-${index}`}>{part}</Fragment>;
    }
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={`${part}-${index}`}>{part.slice(2, -2)}</strong>;
    }
    return <Fragment key={`${part}-${index}`}>{part}</Fragment>;
  });
}

export default function AnswerText({ text = "", sources = [], onOpenSource, streaming = false }) {
  const lines = text.split(/\r?\n/);
  return (
    <div className="answer-text mt-3" dir="auto">
      {lines.map((line, index) => {
        const isLast = index === lines.length - 1;
        if (!line.trim()) return null;
        return (
          <p key={index} className="answer-line">
            {renderInline(line, sources.length, onOpenSource)}
            {streaming && isLast && (
              <span
                className="ml-1 inline-block h-[1.05em] w-[3px] translate-y-[0.18em] animate-blink rounded-full bg-clay-500"
                aria-hidden="true"
              />
            )}
          </p>
        );
      })}
    </div>
  );
}

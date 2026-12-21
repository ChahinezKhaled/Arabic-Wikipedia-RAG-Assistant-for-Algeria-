import { useState } from "react";
import {
  AlertCircle,
  Check,
  Copy,
  Layers,
  Search,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Timer,
} from "lucide-react";
import AnswerText from "./AnswerText.jsx";
import BrandMark from "./BrandMark.jsx";
import SourcesStrip from "./SourcesStrip.jsx";
import { copyToClipboard, formatLatency } from "../lib/format.js";

const MODE_INFO = {
  hybrid: { label: "بحث هجين", className: "bg-pine-100 text-pine-700" },
  vector: { label: "بحث دلالي", className: "bg-[#e6eef4] text-[#3f6480]" },
  bm25: { label: "بحث بالكلمات", className: "bg-gold-100 text-gold-600" },
  smalltalk: { label: "ترحيب", className: "bg-clay-100 text-clay-600" },
};

function normalizeForCompare(text) {
  return (text || "")
    .replace(/[\u064B-\u065F\u0640]/g, "")
    .replace(/[أإآٱ]/g, "ا")
    .replace(/ة/g, "ه")
    .replace(/ى/g, "ي")
    .replace(/[؟?،,.!؛:]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function ThinkingIndicator({ hasSources }) {
  return (
    <div className="mt-4" role="status" aria-live="polite">
      <div className="flex items-center gap-2.5">
        <span className="flex items-center gap-1 rounded-full bg-pine-50 px-2.5 py-1.5">
          {[0, 1, 2].map((dot) => (
            <span
              key={dot}
              className="h-1.5 w-1.5 animate-bounce-dot rounded-full bg-pine-600"
              style={{ animationDelay: `${dot * 0.16}s` }}
            />
          ))}
        </span>
        <span className="text-[11.5px] font-medium text-ink-500">
          {hasSources ? "أرتّب الإجابة من المقاطع المسترجعة…" : "أبحث في المقالات عن المقاطع الأكثر صلة…"}
        </span>
      </div>
      <div className="mt-4 animate-pulse space-y-2.5" aria-hidden="true">
        <div className="h-3 w-[94%] rounded-full bg-pine-900/8" />
        <div className="h-3 w-[82%] rounded-full bg-pine-900/6" />
        <div className="h-3 w-[58%] rounded-full bg-pine-900/5" />
      </div>
    </div>
  );
}

export default function MessageBubble({
  message,
  previousQuestion,
  onOpenSource,
  onFeedback,
}) {
  const [copied, setCopied] = useState(false);
  const [feedbackBusy, setFeedbackBusy] = useState(false);

  if (message.role === "user") {
    return (
      <div className="flex animate-rise justify-start">
        <div className="max-w-[90%] rounded-[22px] rounded-tr-md bg-pine-800 px-4 py-3 text-sand-50 shadow-[0_14px_30px_-20px_rgba(13,59,46,0.9)] sm:max-w-[78%] sm:px-5">
          <p dir="auto" className="whitespace-pre-wrap text-start text-[13.5px] font-medium leading-8">{message.content}</p>
        </div>
      </div>
    );
  }

  const pending = Boolean(message.pending);
  const failed = Boolean(message.failed);
  const sources = message.sources || [];
  const modeInfo = MODE_INFO[message.retrieval_mode] || MODE_INFO.hybrid;
  const showRewrite = Boolean(
    message.rewritten_question &&
      previousQuestion &&
      normalizeForCompare(message.rewritten_question) !== normalizeForCompare(previousQuestion),
  );
  const canInteract = Boolean(message.content) && !pending && !failed;
  const canFeedback = canInteract && !message.aborted && Boolean(message.id) && !String(message.id).startsWith("pending-");

  async function handleCopy() {
    if (!message.content) return;
    const ok = await copyToClipboard(message.content);
    if (ok) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    }
  }

  async function handleFeedback(rating) {
    if (!canFeedback || feedbackBusy) return;
    setFeedbackBusy(true);
    try {
      await onFeedback(message, rating);
    } finally {
      setFeedbackBusy(false);
    }
  }

  return (
    <article className="flex animate-rise gap-3 sm:gap-4" aria-label="إجابة معرفة">
      <div className="hidden sm:flex sm:flex-col sm:items-center">
        <BrandMark className="h-9 w-9 rounded-xl" decorative />
        <span className="mt-2 w-px flex-1 bg-gradient-to-b from-pine-900/15 to-transparent" aria-hidden="true" />
      </div>

      <div className="min-w-0 flex-1">
        <div
          className={`rounded-[24px] rounded-tr-md border p-4 shadow-[0_18px_46px_-32px_rgba(13,59,46,0.55)] sm:p-5 ${
            failed ? "border-clay-500/25 bg-clay-50/80" : "border-pine-900/10 bg-sand-25/95"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <BrandMark className="h-7 w-7 rounded-lg sm:hidden" decorative />
              <span className="text-[13px] font-bold text-pine-900">معرفة</span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[9.5px] font-semibold ${modeInfo.className}`}
              >
                {message.retrieval_mode === "hybrid" ? (
                  <Layers className="h-2.5 w-2.5" />
                ) : (
                  <Search className="h-2.5 w-2.5" />
                )}
                {modeInfo.label}
              </span>
            </div>
            {message.latency_ms != null && (
              <span className="inline-flex items-center gap-1 text-[9.5px] font-medium text-ink-400">
                <Timer className="h-3 w-3" />
                {formatLatency(message.latency_ms)}
              </span>
            )}
          </div>

          {showRewrite && (
            <div className="mt-3 flex items-start gap-2 rounded-xl border border-gold-500/15 bg-gold-100/55 px-3 py-2 text-[11px] leading-6 text-gold-600">
              <Sparkles className="mt-1 h-3.5 w-3.5 shrink-0" />
              <p>
                <span className="font-bold text-ink-700">فُهم السؤال في السياق: </span>
                <span className="font-serif text-[13px] font-semibold text-pine-900">
                  {message.rewritten_question}
                </span>
              </p>
            </div>
          )}

          {pending && !message.content ? (
            <ThinkingIndicator hasSources={sources.length > 0} />
          ) : failed ? (
            <div className="mt-4 flex items-start gap-2.5 text-[12.5px] leading-7 text-clay-700">
              <AlertCircle className="mt-1 h-4 w-4 shrink-0" />
              <p>{message.content || "تعذّر إكمال الإجابة. حاول مرة أخرى."}</p>
            </div>
          ) : (
            <AnswerText
              text={message.content || ""}
              sources={sources}
              streaming={pending}
              onOpenSource={(number) => {
                const source = sources.find((item) => item.number === number);
                if (source) onOpenSource?.(source, message);
              }}
            />
          )}

          <SourcesStrip sources={sources} onOpen={(source) => onOpenSource?.(source, message)} />

          {canInteract && (
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-pine-900/8 pt-3">
              <div className="flex flex-wrap items-center gap-1">
                <button
                  type="button"
                  onClick={handleCopy}
                  className="inline-flex h-8 items-center gap-1.5 rounded-xl px-2.5 text-[10px] font-semibold text-ink-500 transition hover:bg-pine-900/5 hover:text-pine-800"
                  aria-label="نسخ نص الإجابة"
                >
                  {copied ? <Check className="h-3.5 w-3.5 text-pine-600" /> : <Copy className="h-3.5 w-3.5" />}
                  {copied ? "نُسخ" : "نسخ"}
                </button>
                <span className="mx-1 h-4 w-px bg-pine-900/10" aria-hidden="true" />
                {canFeedback && (
                  <>
                    <button
                      type="button"
                      onClick={() => handleFeedback(1)}
                      disabled={feedbackBusy}
                      className={`inline-flex h-8 items-center gap-1.5 rounded-xl px-2.5 text-[10px] font-semibold transition disabled:opacity-50 ${
                        message.user_rating === 1
                          ? "bg-pine-700 text-white shadow-sm"
                          : "text-ink-500 hover:bg-pine-50 hover:text-pine-800"
                      }`}
                      aria-label="إجابة مفيدة"
                      aria-pressed={message.user_rating === 1}
                      title="إجابة مفيدة"
                    >
                      <ThumbsUp className={`h-3.5 w-3.5 ${feedbackBusy ? "animate-pulse" : ""}`} />
                      <span className="hidden sm:inline">مفيدة</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleFeedback(-1)}
                      disabled={feedbackBusy}
                      className={`inline-flex h-8 items-center gap-1.5 rounded-xl px-2.5 text-[10px] font-semibold transition disabled:opacity-50 ${
                        message.user_rating === -1
                          ? "bg-clay-500 text-white shadow-sm"
                          : "text-ink-500 hover:bg-clay-50 hover:text-clay-600"
                      }`}
                      aria-label="إجابة غير مفيدة"
                      aria-pressed={message.user_rating === -1}
                      title="إجابة غير مفيدة"
                    >
                      <ThumbsDown className={`h-3.5 w-3.5 ${feedbackBusy ? "animate-pulse" : ""}`} />
                      <span className="hidden sm:inline">غير مفيدة</span>
                    </button>
                    {message.user_rating && (
                      <span className="pr-1 text-[9.5px] font-medium text-ink-400">شكراً لملاحظتك</span>
                    )}
                  </>
                )}
              </div>

              <div className="flex items-center gap-2 text-[9.5px] font-medium text-ink-400">
                {message.aborted && <span className="text-gold-600">توقفت الإجابة</span>}
                {sources.length > 0 && <span>{sources.length} مصادر · موثقة بروابط ويكيبيديا</span>}
              </div>
            </div>
          )}
        </div>
      </div>
    </article>
  );
}

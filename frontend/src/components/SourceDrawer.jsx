import { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  Check,
  Copy,
  ExternalLink,
  Gauge,
  Info,
  Quote,
  X,
} from "lucide-react";
import { copyToClipboard } from "../lib/format.js";

export default function SourceDrawer({ source, onClose }) {
  const [copied, setCopied] = useState(false);
  const [imageFailed, setImageFailed] = useState(false);
  const closeRef = useRef(null);

  useEffect(() => {
    if (!source) return undefined;
    setCopied(false);
    setImageFailed(false);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const timer = window.setTimeout(() => closeRef.current?.focus(), 40);

    const handleKey = (event) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKey);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", handleKey);
      document.body.style.overflow = previousOverflow;
    };
  }, [source, onClose]);

  if (!source) return null;

  const hasImage = Boolean(source.thumbnail) && !imageFailed;
  const score = typeof source.score === "number" ? source.score.toFixed(2) : null;

  async function handleCopy() {
    const ok = await copyToClipboard(`${source.text}\n\nالمصدر: ${source.title} — ${source.url}`);
    if (ok) {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    }
  }

  return (
    <div className="fixed inset-0 z-50" role="dialog" aria-modal="true" aria-labelledby="source-drawer-title">
      <button
        type="button"
        className="absolute inset-0 animate-fade cursor-default bg-pine-950/45 backdrop-blur-[3px]"
        onClick={onClose}
        aria-label="إغلاق نافذة المصدر"
        tabIndex={-1}
      />

      <aside className="animate-drawer absolute inset-y-0 left-0 flex w-full max-w-[470px] flex-col bg-sand-25 shadow-[24px_0_70px_-30px_rgba(7,30,23,0.7)]">
        <div className="relative shrink-0 overflow-hidden bg-pine-900 text-sand-50">
          {hasImage ? (
            <img
              src={source.thumbnail}
              alt=""
              className="absolute inset-0 h-full w-full object-cover opacity-80"
              loading="lazy"
              referrerPolicy="no-referrer"
              onError={() => setImageFailed(true)}
            />
          ) : (
            <div className="zellige-pattern absolute inset-0 opacity-70" />
          )}
          <div className="absolute inset-0 bg-gradient-to-t from-pine-950 via-pine-950/70 to-pine-900/25" />
          <div className="dot-pattern absolute inset-x-0 bottom-0 h-24 opacity-60" />

          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            className="absolute left-4 top-4 z-20 grid h-10 w-10 place-items-center rounded-full border border-white/15 bg-pine-950/45 text-sand-50 backdrop-blur transition hover:bg-clay-500"
            aria-label="إغلاق"
          >
            <X className="h-5 w-5" />
          </button>

          <div className="relative z-10 flex min-h-[214px] flex-col justify-end p-5 pt-20 sm:p-6 sm:pt-24">
            <span className="inline-flex w-fit items-center gap-1.5 rounded-full border border-gold-400/25 bg-gold-400/15 px-2.5 py-1 text-[10px] font-semibold text-gold-200 backdrop-blur-sm">
              <BookOpen className="h-3 w-3" />
              المصدر {String(source.number).padStart(2, "0")} · ويكيبيديا العربية
            </span>
            <h2
              id="source-drawer-title"
              className="mt-3 font-display text-[27px] font-bold leading-[1.55] text-sand-25 sm:text-[31px]"
            >
              {source.title}
            </h2>
            <p className="mt-1.5 text-[10.5px] font-medium text-sand-100/70">
              مقتطف من مقالة موسوعية · رخصة CC BY-SA 4.0
            </p>
          </div>
        </div>

        <div className="thin-scroll flex-1 overflow-y-auto p-5 sm:p-6">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-pine-50 px-2.5 py-1 text-[10px] font-semibold text-pine-700">
              <Quote className="h-3 w-3" />
              المقطع {Number(source.chunk_index || 0) + 1}
            </span>
            {score && (
              <span
                className="inline-flex items-center gap-1.5 rounded-full bg-gold-100 px-2.5 py-1 text-[10px] font-semibold text-gold-600"
                title="درجة الصلة النهائية بعد الدمج وإعادة الترتيب"
              >
                <Gauge className="h-3 w-3" />
                درجة الصلة {score}
              </span>
            )}
            <span className="inline-flex items-center gap-1.5 rounded-full bg-sand-100 px-2.5 py-1 font-sans text-[10px] font-semibold text-ink-500">
              {Number(source.text?.length || 0).toLocaleString("ar-DZ")} حرفاً
            </span>
          </div>

          <div className="mb-2 mt-5 flex items-center justify-between">
            <h3 className="text-[11.5px] font-bold text-pine-900">النص المسترجع</h3>
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-[10px] font-semibold text-ink-500 transition hover:bg-pine-900/5 hover:text-pine-800"
            >
              {copied ? <Check className="h-3 w-3 text-pine-600" /> : <Copy className="h-3 w-3" />}
              {copied ? "نُسخ المقطع" : "نسخ المقطع"}
            </button>
          </div>

          <blockquote className="relative overflow-hidden rounded-[22px] border border-pine-900/10 bg-white p-5 pt-9 shadow-[0_14px_34px_-28px_rgba(13,59,46,0.5)]">
            <span
              className="pointer-events-none absolute right-4 top-1 select-none font-display text-[62px] leading-none text-gold-400/35"
              aria-hidden="true"
            >
              ”
            </span>
            <span className="absolute inset-y-5 right-0 w-1 rounded-l-full bg-gradient-to-b from-gold-400 via-clay-500 to-pine-600" aria-hidden="true" />
            <p className="whitespace-pre-line font-serif text-[17.5px] leading-[2.08] text-ink-900">
              {source.text}
            </p>
          </blockquote>

          <div className="mt-4 flex items-start gap-2.5 rounded-2xl border border-pine-900/8 bg-sand-100/70 px-3.5 py-3 text-[10.5px] leading-6 text-ink-500">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-pine-600" />
            <p>
              هذا المقطع جزء من مقالة أطول استُرجعت لأنها الأقرب لسؤالك. افتح المقالة الأصلية للاطلاع على
              السياق الكامل والتحديثات.
            </p>
          </div>

          <a
            href={source.url}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-4 flex w-full items-center justify-center gap-2 rounded-2xl bg-pine-800 px-4 py-3.5 text-[12.5px] font-semibold text-sand-50 shadow-[0_16px_30px_-18px_rgba(13,59,46,0.9)] transition hover:bg-pine-700 active:scale-[0.99]"
          >
            اقرأ المقالة كاملة على ويكيبيديا
            <ExternalLink className="h-4 w-4 text-gold-400" />
          </a>

          <p className="mt-3 text-center text-[9.5px] leading-5 text-ink-400">
            النص الأصلي من ويكيبيديا العربية · متاح برخصة المشاع الإبداعي{" "}
            <a
              href="https://creativecommons.org/licenses/by-sa/4.0/"
              target="_blank"
              rel="noopener noreferrer"
              className="font-semibold text-ink-500 underline underline-offset-2 hover:text-pine-700"
            >
              CC BY-SA 4.0
            </a>
          </p>
        </div>
      </aside>
    </div>
  );
}

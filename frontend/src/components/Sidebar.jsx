import {
  BookOpenText,
  Clock3,
  ExternalLink,
  MessageSquareText,
  Plus,
  Trash2,
  X,
} from "lucide-react";
import BrandMark from "./BrandMark.jsx";
import { formatNumber, formatRelativeTime, truncate } from "../lib/format.js";

function ConversationSkeleton() {
  return (
    <div className="space-y-2 px-1">
      {[0, 1, 2].map((item) => (
        <div key={item} className="animate-pulse rounded-2xl bg-white/55 p-3">
          <div className="h-3 w-2/3 rounded-full bg-pine-900/10" />
          <div className="mt-2 h-2.5 w-full rounded-full bg-pine-900/5" />
          <div className="mt-1.5 h-2.5 w-1/2 rounded-full bg-pine-900/5" />
        </div>
      ))}
    </div>
  );
}

export default function Sidebar({
  open,
  onClose,
  conversations,
  currentId,
  onSelect,
  onNew,
  onDelete,
  meta,
  loading,
  deletingId,
}) {
  const isMock = meta?.mock !== false;
  return (
    <aside
      className={`paper-panel fixed inset-y-0 right-0 z-40 flex w-[86vw] max-w-[318px] flex-col border-l border-pine-900/10 shadow-2xl transition-transform duration-300 ease-out lg:static lg:z-auto lg:w-[302px] lg:max-w-none lg:translate-x-0 lg:shadow-none ${
        open ? "translate-x-0" : "translate-x-full lg:translate-x-0"
      }`}
      aria-label="المحادثات السابقة"
    >
      <div className="flex items-center justify-between gap-3 px-5 pb-4 pt-5">
        <div className="flex items-center gap-3">
          <BrandMark className="h-11 w-11" />
          <div>
            <p className="font-display text-[26px] leading-none text-pine-900">معرفة</p>
            <p className="mt-1 text-[10.5px] font-medium tracking-wide text-ink-500">أرشيف الجزائر الرقمي</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="grid h-9 w-9 place-items-center rounded-full text-ink-600 transition hover:bg-pine-900/5 lg:hidden"
          aria-label="إغلاق القائمة"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="px-4">
        <button
          type="button"
          onClick={onNew}
          className="group flex w-full items-center justify-between rounded-2xl bg-pine-800 px-4 py-3.5 text-sm font-semibold text-sand-50 shadow-[0_12px_26px_-14px_rgba(13,59,46,0.9)] transition hover:bg-pine-700 active:scale-[0.985]"
        >
          <span className="flex items-center gap-2.5">
            <span className="grid h-7 w-7 place-items-center rounded-full bg-gold-400 text-pine-900 transition group-hover:rotate-90">
              <Plus className="h-4 w-4" strokeWidth={2.6} />
            </span>
            محادثة جديدة
          </span>
          <span className="rounded-lg border border-white/15 px-1.5 py-0.5 text-[10px] font-medium text-sand-100/70">
            جديد
          </span>
        </button>
      </div>

      <div className="mt-5 flex min-h-0 flex-1 flex-col px-4">
        <div className="mb-2 flex items-center justify-between px-2">
          <p className="flex items-center gap-1.5 text-[11px] font-semibold text-ink-500">
            <Clock3 className="h-3.5 w-3.5" />
            المحادثات السابقة
          </p>
          {conversations.length > 0 && (
            <span className="rounded-full bg-pine-900/5 px-2 py-0.5 text-[10px] font-semibold text-ink-600">
              {formatNumber(conversations.length)}
            </span>
          )}
        </div>

        <div className="thin-scroll -mx-1 min-h-0 flex-1 overflow-y-auto px-1 pb-3">
          {loading ? (
            <ConversationSkeleton />
          ) : conversations.length === 0 ? (
            <div className="mx-1 mt-2 rounded-2xl border border-dashed border-pine-900/15 bg-white/40 px-4 py-6 text-center">
              <span className="mx-auto grid h-10 w-10 place-items-center rounded-full bg-gold-100 text-gold-600">
                <MessageSquareText className="h-5 w-5" />
              </span>
              <p className="mt-3 text-xs font-semibold text-pine-900">لا توجد محادثات بعد</p>
              <p className="mt-1 text-[11px] leading-5 text-ink-500">
                ابدأ بسؤال عن الجزائر وستظهر محادثاتك هنا محفوظة على جهازك.
              </p>
            </div>
          ) : (
            <ul className="space-y-1.5">
              {conversations.map((conversation) => {
                const active = conversation.id === currentId;
                return (
                  <li key={conversation.id} className="group relative">
                    <button
                      type="button"
                      onClick={() => onSelect(conversation.id)}
                      className={`w-full rounded-2xl border px-3.5 py-3 text-right transition ${
                        active
                          ? "border-pine-900/10 bg-white shadow-[0_8px_22px_-16px_rgba(13,59,46,0.65)]"
                          : "border-transparent hover:border-pine-900/5 hover:bg-white/65"
                      }`}
                      aria-current={active ? "true" : undefined}
                    >
                      <span className="flex items-center gap-2">
                        <span
                          className={`h-1.5 w-1.5 shrink-0 rounded-full ${active ? "bg-clay-500" : "bg-pine-900/15"}`}
                        />
                        <span className="min-w-0 flex-1 truncate pl-7 text-[12.5px] font-semibold text-pine-900">
                          {conversation.title}
                        </span>
                      </span>
                      <span className="mt-1.5 block truncate pr-3.5 text-[11px] leading-5 text-ink-500">
                        {conversation.preview ? truncate(conversation.preview, 68) : "بانتظار أول إجابة…"}
                      </span>
                      <span className="mt-1 block pr-3.5 text-[10px] text-ink-400">
                        {formatRelativeTime(conversation.updated_at)}
                      </span>
                    </button>
                    <button
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation();
                        onDelete(conversation);
                      }}
                      disabled={deletingId === conversation.id}
                      className="absolute left-2.5 top-3 grid h-7 w-7 place-items-center rounded-lg text-ink-400 opacity-100 transition hover:bg-clay-50 hover:text-clay-600 focus-visible:opacity-100 sm:opacity-0 sm:group-hover:opacity-100"
                      aria-label={`حذف محادثة: ${conversation.title}`}
                      title="حذف المحادثة"
                    >
                      {deletingId === conversation.id ? (
                        <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-clay-500/30 border-t-clay-500" />
                      ) : (
                        <Trash2 className="h-3.5 w-3.5" />
                      )}
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>

      <div className="m-4 mt-0 rounded-2xl border border-pine-900/10 bg-white/55 p-4">
        <div className="flex items-center justify-between">
          <p className="flex items-center gap-1.5 text-[11px] font-bold text-pine-900">
            <BookOpenText className="h-3.5 w-3.5 text-gold-600" />
            داخل المحرك
          </p>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[9.5px] font-semibold ${
              isMock ? "bg-gold-100 text-gold-600" : "bg-pine-100 text-pine-700"
            }`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${isMock ? "bg-gold-500" : "bg-pine-600"}`} />
            {isMock ? "وضع محلي" : "نماذج حقيقية"}
          </span>
        </div>

        <div className="mt-3 grid grid-cols-3 gap-1.5 text-center">
          <div className="rounded-xl bg-sand-100/80 px-1 py-2">
            <p className="text-sm font-bold text-pine-800">{formatNumber(meta?.index?.articles)}</p>
            <p className="mt-0.5 text-[9px] text-ink-500">مقالة</p>
          </div>
          <div className="rounded-xl bg-sand-100/80 px-1 py-2">
            <p className="text-sm font-bold text-pine-800">{formatNumber(meta?.index?.chunks)}</p>
            <p className="mt-0.5 text-[9px] text-ink-500">مقطعاً</p>
          </div>
          <div className="rounded-xl bg-sand-100/80 px-1 py-2">
            <p className="text-sm font-bold text-pine-800">{formatNumber(meta?.retrieval?.top_k || 5)}</p>
            <p className="mt-0.5 text-[9px] text-ink-500">مصادر</p>
          </div>
        </div>

        <div className="mt-3 flex items-center gap-1 text-[9.5px] font-medium text-ink-500" dir="ltr">
          <span className="rounded-md bg-sand-100 px-1.5 py-0.5">BM25</span>
          <span className="text-ink-400">+</span>
          <span className="rounded-md bg-sand-100 px-1.5 py-0.5">BGE-M3</span>
          <span className="text-ink-400">→</span>
          <span className="rounded-md bg-sand-100 px-1.5 py-0.5">RRF</span>
          <span className="text-ink-400">→</span>
          <span className="rounded-md bg-sand-100 px-1.5 py-0.5">Rerank</span>
        </div>

        <p className="mt-3 border-t border-pine-900/8 pt-2.5 text-[9.5px] leading-4 text-ink-500">
          النصوص من{" "}
          <a
            href="https://ar.wikipedia.org"
            target="_blank"
            rel="noreferrer noopener"
            className="inline-flex items-center gap-0.5 font-semibold text-pine-700 underline decoration-pine-700/30 underline-offset-2 hover:decoration-pine-700"
          >
            ويكيبيديا العربية
            <ExternalLink className="h-2.5 w-2.5" />
          </a>{" "}
          برخصة CC BY-SA 4.0
        </p>
      </div>
    </aside>
  );
}

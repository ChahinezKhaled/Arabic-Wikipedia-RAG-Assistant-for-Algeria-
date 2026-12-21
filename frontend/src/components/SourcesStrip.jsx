import { BookOpen, ChevronLeft, LibraryBig } from "lucide-react";
import { truncate } from "../lib/format.js";

export default function SourcesStrip({ sources = [], onOpen }) {
  if (!sources.length) return null;
  return (
    <section className="mt-5 border-t border-pine-900/8 pt-4" aria-label="مصادر الإجابة">
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 text-[11.5px] font-bold text-pine-900">
          <LibraryBig className="h-4 w-4 text-gold-600" />
          المصادر المسترجعة
          <span className="rounded-full bg-pine-900/6 px-2 py-0.5 text-[9.5px] font-semibold text-ink-600">
            {sources.length}
          </span>
        </p>
        <p className="text-[9.5px] font-medium text-ink-400">اضغط على أي مصدر لعرض المقطع ورابط ويكيبيديا</p>
      </div>

      <div className="no-scrollbar -mx-1 flex gap-2.5 overflow-x-auto px-1 pb-1.5">
        {sources.map((source) => (
          <button
            key={`${source.chunk_id}-${source.number}`}
            type="button"
            onClick={() => onOpen?.(source)}
            className="group flex min-w-[228px] max-w-[286px] flex-1 shrink-0 items-start gap-2.5 rounded-2xl border border-pine-900/10 bg-sand-50/85 p-3 text-right transition duration-200 hover:-translate-y-0.5 hover:border-pine-600/30 hover:bg-white hover:shadow-card"
            aria-label={`فتح المصدر ${source.number}: ${source.title}`}
          >
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-pine-800 font-sans text-[10.5px] font-bold text-gold-400 transition group-hover:bg-clay-500 group-hover:text-white">
              {String(source.number).padStart(2, "0")}
            </span>
            <span className="min-w-0 flex-1">
              <span className="flex items-center gap-1">
                <BookOpen className="h-3 w-3 shrink-0 text-gold-600" />
                <span className="truncate text-[11.5px] font-semibold text-pine-900">{source.title}</span>
              </span>
              <span className="mt-1 line-clamp-2 block text-[10px] leading-[1.7] text-ink-500">
                {truncate(source.snippet || source.text, 96)}
              </span>
              <span className="mt-1.5 inline-flex items-center gap-0.5 text-[9.5px] font-semibold text-pine-600 transition group-hover:text-clay-600">
                اقرأ المقطع
                <ChevronLeft className="h-3 w-3 transition group-hover:-translate-x-0.5" />
              </span>
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}

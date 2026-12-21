import { Menu, Plus, ShieldCheck } from "lucide-react";
import BrandMark from "./BrandMark.jsx";

export default function Header({ onMenu, onNew, meta, currentTitle, isStreaming }) {
  const isMock = meta?.mock !== false;
  return (
    <header className="paper-panel sticky top-0 z-20 flex h-[62px] shrink-0 items-center justify-between gap-3 border-b border-pine-900/10 px-4 sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onMenu}
          className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-pine-900/10 bg-white/70 text-pine-900 transition hover:bg-white lg:hidden"
          aria-label="فتح قائمة المحادثات"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div className="flex items-center gap-2.5 lg:hidden">
          <BrandMark className="h-8 w-8" decorative />
          <span className="font-display text-xl leading-none text-pine-900">معرفة</span>
        </div>
        <div className="hidden min-w-0 lg:block">
          <p className="text-[10px] font-medium text-ink-400">
            معرفة <span className="mx-1 text-ink-400/60">/</span> {currentTitle ? "محادثة جارية" : "استكشاف الأرشيف"}
          </p>
          <p className="mt-0.5 max-w-[46vw] truncate text-[13px] font-semibold text-pine-900">
            {currentTitle || "اسأل عن الجزائر ودع المصادر تتكلّم"}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <span
          className={`hidden items-center gap-1.5 rounded-full border px-3 py-1.5 text-[10.5px] font-semibold sm:inline-flex ${
            isMock
              ? "border-gold-500/25 bg-gold-100/70 text-gold-600"
              : "border-pine-600/20 bg-pine-50 text-pine-700"
          }`}
          title={
            isMock
              ? "وضع تجريبي محلي: استرجاع هجين حقيقي مع مولّد استخلاصي بدون GPU"
              : "النماذج الحقيقية: BGE-M3 و bge-reranker و Qwen2.5-7B-Instruct"
          }
        >
          <span className={`relative flex h-2 w-2 ${isStreaming ? "" : ""}`}>
            <span
              className={`absolute inline-flex h-full w-full animate-ping rounded-full opacity-50 ${
                isMock ? "bg-gold-500" : "bg-pine-600"
              }`}
            />
            <span className={`relative inline-flex h-2 w-2 rounded-full ${isMock ? "bg-gold-500" : "bg-pine-600"}`} />
          </span>
          {isMock ? "وضع محلي · بدون GPU" : "نماذج حقيقية"}
        </span>

        <span className="hidden items-center gap-1.5 text-[10.5px] font-medium text-ink-500 xl:inline-flex">
          <ShieldCheck className="h-4 w-4 text-pine-600" />
          كل إجابة مرتبطة بمصادرها
        </span>

        <button
          type="button"
          onClick={onNew}
          className="inline-flex h-10 items-center gap-1.5 rounded-xl bg-pine-800 px-3.5 text-[11.5px] font-semibold text-sand-50 transition hover:bg-pine-700 lg:hidden"
        >
          <Plus className="h-4 w-4" strokeWidth={2.5} />
          جديد
        </button>
      </div>
    </header>
  );
}

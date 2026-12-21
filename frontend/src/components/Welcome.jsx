import {
  ArrowLeft,
  BookOpen,
  Compass,
  ExternalLink,
  Layers3,
  MessageCircleQuestion,
  MessagesSquare,
  Quote,
  Search,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { formatNumber } from "../lib/format.js";

const CATEGORY_STYLES = {
  "جغرافيا": { chip: "bg-pine-100 text-pine-700", dot: "bg-pine-600" },
  "تاريخ": { chip: "bg-clay-100 text-clay-600", dot: "bg-clay-500" },
  "شخصيات": { chip: "bg-gold-100 text-gold-600", dot: "bg-gold-500" },
  "ثقافة": { chip: "bg-[#efe6f6] text-[#6f4b8e]", dot: "bg-[#8b62ad]" },
  "آثار": { chip: "bg-[#e6eef4] text-[#3f6480]", dot: "bg-[#567f9d]" },
  "اقتصاد": { chip: "bg-pine-100 text-pine-700", dot: "bg-pine-600" },
  "مدن": { chip: "bg-gold-100 text-gold-600", dot: "bg-gold-500" },
};

function HeroAtlas({ meta }) {
  const articles = meta?.index?.articles;
  const chunks = meta?.index?.chunks;
  return (
    <div className="relative hidden lg:block" aria-hidden="true">
      <div className="absolute -inset-5 -z-10 rotate-2 rounded-[46px] border border-pine-800/10 bg-sand-25/40" />
      <div className="absolute -left-10 top-10 -z-10 h-48 w-48 rounded-full bg-gold-400/25 blur-3xl" />
      <div className="absolute -right-8 bottom-0 -z-10 h-44 w-44 rounded-full bg-clay-500/15 blur-3xl" />

      <div className="relative min-h-[548px] overflow-hidden rounded-[36px] bg-pine-800 p-6 text-sand-50 shadow-lift">
        <div className="zellige-pattern absolute inset-0 opacity-70" />
        <div className="absolute inset-0 bg-gradient-to-bl from-pine-700/40 via-transparent to-pine-950/80" />
        <div className="dot-pattern absolute bottom-0 left-0 h-40 w-40 opacity-80" />
        <span className="pointer-events-none absolute -bottom-8 -left-4 select-none font-display text-[130px] leading-none text-gold-400/10">
          الجزائر
        </span>

        <div className="relative z-10 flex items-center justify-between">
          <span className="inline-flex items-center gap-2 text-[11px] font-semibold tracking-wide text-sand-100/85">
            <Compass className="h-4 w-4 text-gold-400" />
            أطلس المعرفة
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-white/12 bg-white/8 px-2.5 py-1 text-[10px] font-medium text-sand-100/80">
            <Layers3 className="h-3 w-3 text-gold-400" />
            من السؤال إلى المصدر
          </span>
        </div>

        <div className="relative z-10 mt-5 flex flex-col gap-2.5">
          <div className="w-[88%] rotate-[1.2deg] self-start rounded-2xl bg-sand-25 p-4 text-ink-900 shadow-[0_18px_36px_-22px_rgba(0,0,0,0.55)]">
            <div className="flex items-center gap-1.5 text-[10px] font-semibold text-clay-600">
              <MessageCircleQuestion className="h-3.5 w-3.5" />
              سؤالك
            </div>
            <p className="mt-1.5 font-serif text-[20px] font-bold leading-8 text-pine-900">
              متى استقلّت الجزائر عن فرنسا؟
            </p>
            <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[10px]">
              <span className="rounded-full bg-gold-100 px-2 py-0.5 font-semibold text-gold-600">بالدارجة</span>
              <span className="font-serif text-[12px] text-ink-600">وقتاش استقلّت الجزائر؟</span>
            </div>
          </div>

          <div className="flex items-center justify-center gap-1.5 py-0.5">
            <span className="h-1 w-1 rounded-full bg-gold-400/80" />
            <span className="h-1 w-1 rounded-full bg-gold-400/50" />
            <span className="h-1 w-1 rounded-full bg-gold-400/30" />
          </div>

          <div className="w-[94%] -rotate-[0.8deg] self-center rounded-2xl border border-white/40 bg-white p-4 text-ink-900 shadow-[0_20px_40px_-24px_rgba(0,0,0,0.6)]">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-1.5 text-[10px] font-bold text-pine-800">
                <Search className="h-3.5 w-3.5" />
                المقاطع المسترجعة
              </span>
              <span className="text-[9.5px] font-medium text-ink-400">أفضل 3 من 5</span>
            </div>
            <div className="mt-3 space-y-2">
              {[
                { rank: "01", title: "الثورة التحريرية الجزائرية", width: "94%", color: "bg-clay-500" },
                { rank: "02", title: "استقلال الجزائر", width: "86%", color: "bg-pine-600" },
                { rank: "03", title: "اتفاقيات إيفيان", width: "74%", color: "bg-gold-500" },
              ].map((source) => (
                <div key={source.rank} className="flex items-center gap-2.5 rounded-xl bg-sand-50 px-2.5 py-2">
                  <span className="grid h-6 w-6 shrink-0 place-items-center rounded-lg bg-pine-800 text-[9px] font-bold text-sand-50">
                    {source.rank}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[11px] font-semibold text-pine-900">{source.title}</p>
                    <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-pine-900/8">
                      <div className={`h-full rounded-full ${source.color}`} style={{ width: source.width }} />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="w-[90%] rotate-[0.6deg] self-start rounded-2xl border border-gold-400/25 bg-pine-950/65 p-4 shadow-[0_16px_36px_-22px_rgba(0,0,0,0.7)] backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-[10px] font-semibold text-gold-400">
              <Sparkles className="h-3.5 w-3.5" />
              إجابة موثّقة
            </div>
            <p className="mt-1.5 font-serif text-[14.5px] leading-7 text-sand-50">
              استقلّت الجزائر عن فرنسا في <strong className="font-bold text-gold-200">5 يوليو 1962</strong> بعد
              توقيع اتفاقيات إيفيان.
              <span className="mx-1 inline-flex gap-1 align-middle">
                <span className="rounded-md bg-gold-400/20 px-1.5 py-0.5 font-sans text-[9px] font-bold text-gold-200">1</span>
                <span className="rounded-md bg-gold-400/20 px-1.5 py-0.5 font-sans text-[9px] font-bold text-gold-200">2</span>
              </span>
            </p>
          </div>
        </div>

        <div className="absolute -left-3 top-16 z-20 grid h-[86px] w-[86px] -rotate-[9deg] place-items-center rounded-full border-[5px] border-sand-25 bg-clay-500 text-center shadow-[0_14px_28px_-14px_rgba(0,0,0,0.55)]">
          <div>
            <ShieldCheck className="mx-auto h-5 w-5 text-sand-50" />
            <p className="mt-0.5 text-[11px] font-bold leading-4 text-white">موثّق</p>
            <p className="text-[8.5px] font-medium leading-3 text-sand-50/80">بالمصادر</p>
          </div>
        </div>
      </div>

      <div className="absolute -bottom-6 right-5 z-20 flex items-center gap-3 rounded-2xl border border-pine-900/10 bg-sand-25 px-4 py-3 shadow-lift">
        <span className="grid h-10 w-10 place-items-center rounded-xl bg-gold-100 text-gold-600">
          <BookOpen className="h-5 w-5" />
        </span>
        <div>
          <p className="text-sm font-bold leading-none text-pine-900">
            {articles ? formatNumber(articles) : "…"} مقالة
          </p>
          <p className="mt-1.5 text-[10px] font-medium text-ink-500">
            {chunks ? `${formatNumber(chunks)} مقطعاً مفهرساً` : "فهرس معرفي جاهز"}
          </p>
        </div>
        <span className="mr-2 flex items-center gap-1 rounded-full bg-pine-50 px-2 py-0.5 text-[9px] font-semibold text-pine-700">
          <span className="h-1.5 w-1.5 rounded-full bg-pine-600" />
          مباشر
        </span>
      </div>
    </div>
  );
}

export default function Welcome({ meta, suggestions, onAsk, composer }) {
  return (
    <div className="relative mx-auto w-full max-w-[1240px] px-4 pb-10 pt-6 sm:px-7 lg:pt-9">
      <div className="zellige-soft pointer-events-none absolute inset-x-0 top-0 -z-10 h-[420px] opacity-70 [mask-image:linear-gradient(to_bottom,black,transparent)]" />

      <section className="grid items-center gap-10 xl:grid-cols-[1.06fr_0.94fr] xl:gap-14">
        <div className="animate-rise">
          <span className="inline-flex items-center gap-2 rounded-full border border-pine-900/10 bg-sand-25/85 px-3.5 py-1.5 text-[10.5px] font-semibold text-pine-700 shadow-sm">
            <Sparkles className="h-3.5 w-3.5 text-clay-500" />
            أرشيف معرفي · ويكيبيديا العربية
            <span className="mr-1 h-1 w-1 rounded-full bg-gold-500" />
            الجزائر
          </span>

          <h1 className="mt-5 font-display text-[40px] font-bold leading-[1.38] text-pine-900 sm:text-[52px] xl:text-[62px]">
            اسأل عن{" "}
            <span className="relative inline-block text-clay-500">
              الجزائر
              <svg
                className="absolute -bottom-2 right-0 h-3 w-full text-gold-400"
                viewBox="0 0 220 12"
                preserveAspectRatio="none"
                aria-hidden="true"
              >
                <path
                  d="M3 8.5C45 2.5 95 2 150 6.5c25 2 48 1.5 67-1"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="4"
                  strokeLinecap="round"
                />
              </svg>
            </span>
            ،
            <br />
            <span className="text-pine-800">ودع المصادر تتكلّم.</span>
          </h1>

          <p className="mt-6 max-w-[560px] text-[13.5px] leading-8 text-ink-600 sm:text-[14.5px]">
            مساعد عربي يبحث في{" "}
            <strong className="font-bold text-pine-800">
              {meta?.index?.articles ? `${formatNumber(meta.index.articles)} مقالة` : "مقالات"}
            </strong>{" "}
            من ويكيبيديا العربية، يسترجع المقاطع الأقرب لسؤالك أياً كانت لغة كتابته (العربية، الدارجة،
            الإنجليزية، الفرنسية…)، ثم يجيبك بلغتك مع رابط كل مصدر. وإن لم تكفِ المقالات، سيقول لك ذلك
            بصراحة.
          </p>

          <div className="mt-5 flex flex-wrap gap-2">
            {[
              { icon: Search, label: "بحث هجين بالمعنى والكلمات" },
              { icon: Quote, label: "اقتباسات موثقة بروابط ويكيبيديا" },
              { icon: MessagesSquare, label: "يفهم المتابعة والدارجة وأي لغة" },
            ].map((item) => (
              <span
                key={item.label}
                className="inline-flex items-center gap-1.5 rounded-xl border border-pine-900/8 bg-white/55 px-2.5 py-1.5 text-[10.5px] font-medium text-ink-600"
              >
                <item.icon className="h-3.5 w-3.5 text-pine-600" />
                {item.label}
              </span>
            ))}
          </div>

          <div className="mt-7">{composer}</div>

          <p className="mt-3 flex items-center gap-1.5 px-1 text-[10.5px] text-ink-500">
            <ShieldCheck className="h-3.5 w-3.5 text-pine-600" />
            لا نختلق الأجوبة: إذا لم نجدها في المقاطع المسترجعة، نخبرك بذلك.
          </p>
        </div>

        <HeroAtlas meta={meta} />
      </section>

      <section className="mt-14 sm:mt-16">
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className="flex items-center gap-1.5 text-[10.5px] font-bold text-clay-500">
              <span className="h-px w-5 bg-clay-500/60" />
              جرّب أن تسأل
            </p>
            <h2 className="mt-1.5 font-display text-[26px] font-bold leading-tight text-pine-900 sm:text-[32px]">
              ثمانية أبواب إلى الجزائر
            </h2>
          </div>
          <p className="hidden pb-1 text-[11px] text-ink-500 md:block">
            اضغط على أي بطاقة لبدء المحادثة فوراً
          </p>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {suggestions.map((suggestion, index) => {
            const palette = CATEGORY_STYLES[suggestion.category] || CATEGORY_STYLES["جغرافيا"];
            return (
              <button
                key={suggestion.id || suggestion.question}
                type="button"
                onClick={() => onAsk(suggestion.question)}
                className="group relative flex flex-col overflow-hidden rounded-[22px] border border-pine-900/10 bg-sand-25/90 p-4 text-right shadow-[0_8px_24px_-20px_rgba(13,59,46,0.5)] transition duration-300 hover:-translate-y-1 hover:border-pine-600/30 hover:bg-sand-25 hover:shadow-lift"
                style={{ animationDelay: `${index * 45}ms` }}
              >
                <span className="pointer-events-none absolute -left-8 -top-8 h-24 w-24 rounded-full bg-gold-400/0 transition duration-300 group-hover:bg-gold-400/15" />
                <span className="flex items-center justify-between">
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[9.5px] font-bold ${palette.chip}`}
                  >
                    <span className={`h-1.5 w-1.5 rounded-full ${palette.dot}`} />
                    {suggestion.category}
                  </span>
                  <span className="font-sans text-[10px] font-semibold tracking-widest text-ink-400/70">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                </span>

                <span className="mt-3 min-h-[56px] font-serif text-[17px] font-bold leading-[1.75] text-pine-900">
                  {suggestion.question}
                </span>
                <span className="mt-1.5 text-[10.5px] leading-5 text-ink-500">{suggestion.hint}</span>

                <span className="mt-4 flex items-center justify-between border-t border-pine-900/8 pt-3">
                  <span className="text-[10px] font-semibold text-ink-500 transition group-hover:text-pine-700">
                    اسأل هذا السؤال
                  </span>
                  <span className="grid h-7 w-7 place-items-center rounded-full bg-sand-100 text-pine-700 transition duration-300 group-hover:bg-pine-800 group-hover:text-sand-50">
                    <ArrowLeft className="h-3.5 w-3.5 transition group-hover:-translate-x-0.5" />
                  </span>
                </span>
              </button>
            );
          })}
        </div>
      </section>

      <footer className="mt-12 flex flex-col items-center justify-between gap-2 border-t border-pine-900/10 pt-5 text-[10px] text-ink-500 sm:flex-row">
        <p className="flex items-center gap-1.5 text-center">
          <BookOpen className="h-3.5 w-3.5 text-pine-600" />
          النصوص من ويكيبيديا العربية، متاحة برخصة{" "}
          <a
            href="https://creativecommons.org/licenses/by-sa/4.0/"
            target="_blank"
            rel="noreferrer noopener"
            className="inline-flex items-center gap-0.5 font-semibold text-pine-700 underline decoration-pine-700/30 underline-offset-2 hover:decoration-pine-700"
          >
            CC BY-SA 4.0
            <ExternalLink className="h-2.5 w-2.5" />
          </a>
        </p>
        <p className="font-medium text-ink-400">معرفة · مشروع إجابة أسئلة عربية معزّزة بالاسترجاع</p>
      </footer>
    </div>
  );
}

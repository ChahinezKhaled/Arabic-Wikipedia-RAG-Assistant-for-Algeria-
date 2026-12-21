import { useEffect, useRef, useState } from "react";
import { AlertCircle, ArrowUp, Languages, Mic, MicOff, Square } from "lucide-react";

const MODES = [
  { id: "hybrid", label: "هجين", title: "بحث هجين: BM25 + متجهات، دمج RRF ثم إعادة ترتيب" },
  { id: "vector", label: "بالمعنى", title: "بحث دلالي بالمتجهات فقط" },
  { id: "bm25", label: "بالكلمات", title: "بحث بالكلمات المفتاحية مع تطبيع عربي" },
];

const SPEECH_LANGUAGES = [
  { id: "ar-DZ", label: "العربية (الجزائر)" },
  { id: "ar-SA", label: "العربية الفصحى" },
  { id: "en-US", label: "English" },
  { id: "fr-FR", label: "Français" },
  { id: "es-ES", label: "Español" },
  { id: "de-DE", label: "Deutsch" },
  { id: "it-IT", label: "Italiano" },
  { id: "tr-TR", label: "Türkçe" },
  { id: "pt-BR", label: "Português" },
  { id: "ru-RU", label: "Русский" },
];

function speechErrorMessage(code) {
  switch (code) {
    case "not-allowed":
    case "service-not-allowed":
      return "تم رفض إذن الميكروفون. اسمح للمتصفح باستخدام الميكروفون ثم أعد المحاولة.";
    case "audio-capture":
      return "لم يُعثر على ميكروفون متاح.";
    case "no-speech":
      return "لم يُسمع صوت. اضغط على الميكروفون وتحدّث مرة أخرى.";
    case "network":
      return "تعذّر الاتصال بخدمة التعرّف على الصوت.";
    case "language-not-supported":
      return "اللغة المختارة غير مدعومة في هذا المتصفح. جرّب لغة أخرى.";
    case "aborted":
      return "";
    default:
      return "تعذّر التعرّف على الصوت. حاول مرة أخرى.";
  }
}

export default function Composer({
  onSend,
  onStop,
  isStreaming,
  retrievalMode,
  onModeChange,
  variant = "docked",
  inputRef,
  vectorAvailable = true,
}) {
  const [value, setValue] = useState("");
  const [listening, setListening] = useState(false);
  const [speechError, setSpeechError] = useState("");
  const [speechLang, setSpeechLang] = useState(() => {
    try {
      return window.localStorage.getItem("maarifa_speech_lang") || "ar-DZ";
    } catch {
      return "ar-DZ";
    }
  });
  const recognitionRef = useRef(null);
  const prefixRef = useRef("");
  const valueRef = useRef("");
  const hero = variant === "hero";

  useEffect(() => {
    if (inputRef?.current) autoResize(inputRef.current);
  }, [inputRef]);

  useEffect(() => {
    return () => {
      const recognition = recognitionRef.current;
      recognitionRef.current = null;
      if (recognition) {
        recognition.onresult = null;
        recognition.onerror = null;
        recognition.onend = null;
        recognition.onstart = null;
        try {
          recognition.abort();
        } catch {
          // Recognition may already be stopped; nothing else to clean up.
        }
      }
    };
  }, []);

  function autoResize(element) {
    if (!element) return;
    element.style.height = "auto";
    element.style.height = `${Math.min(element.scrollHeight, 168)}px`;
  }

  function updateValue(nextValue) {
    const clipped = nextValue.slice(0, 1000);
    valueRef.current = clipped;
    setValue(clipped);
    requestAnimationFrame(() => autoResize(inputRef?.current));
  }

  function cancelListening() {
    const recognition = recognitionRef.current;
    recognitionRef.current = null;
    if (recognition) {
      recognition.onresult = null;
      recognition.onerror = null;
      recognition.onend = null;
      recognition.onstart = null;
      try {
        recognition.abort();
      } catch {
        // Already stopped.
      }
    }
    setListening(false);
  }

  function stopListening() {
    const recognition = recognitionRef.current;
    if (!recognition) {
      setListening(false);
      return;
    }
    try {
      recognition.stop();
    } catch {
      cancelListening();
    }
  }

  function startListening() {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) {
      setSpeechError("الإدخال الصوتي غير مدعوم في هذا المتصفح. جرّب Chrome أو Edge.");
      return;
    }
    if (recognitionRef.current) {
      cancelListening();
    }
    setSpeechError("");
    const recognition = new Recognition();
    recognition.lang = speechLang;
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;
    const current = valueRef.current.trim();
    prefixRef.current = current ? `${current} ` : "";

    recognition.onstart = () => {
      setListening(true);
      setSpeechError("");
    };
    recognition.onresult = (event) => {
      let finalText = "";
      let interimText = "";
      for (let index = 0; index < event.results.length; index += 1) {
        const result = event.results[index];
        const transcript = result[0]?.transcript || "";
        if (result.isFinal) finalText += `${transcript} `;
        else interimText += transcript;
      }
      const combined = `${prefixRef.current}${finalText}${interimText}`.replace(/\s+/g, " ").trimStart();
      updateValue(combined);
    };
    recognition.onerror = (event) => {
      const message = speechErrorMessage(event?.error || "");
      if (message) setSpeechError(message);
      setListening(false);
    };
    recognition.onend = () => {
      setListening(false);
      if (recognitionRef.current === recognition) recognitionRef.current = null;
      const element = inputRef?.current;
      if (element) {
        element.focus();
        autoResize(element);
      }
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
      setListening(true);
    } catch {
      recognitionRef.current = null;
      setListening(false);
      setSpeechError("تعذّر بدء الإدخال الصوتي. حاول مرة أخرى.");
    }
  }

  function handleSpeechLanguage(event) {
    const nextLanguage = event.target.value;
    setSpeechLang(nextLanguage);
    try {
      window.localStorage.setItem("maarifa_speech_lang", nextLanguage);
    } catch {
      // localStorage may be unavailable in private contexts; keep the in-memory selection.
    }
    if (listening || recognitionRef.current) {
      cancelListening();
    }
    setSpeechError("");
  }

  function submit() {
    const question = valueRef.current.trim();
    if (question.length < 2 || isStreaming) return;
    if (listening || recognitionRef.current) cancelListening();
    setSpeechError("");
    onSend(question);
    updateValue("");
    if (inputRef?.current) {
      inputRef.current.style.height = "auto";
      inputRef.current.focus();
    }
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  }

  const speechSupported =
    typeof window !== "undefined" && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
      className={`relative rounded-[26px] border border-pine-900/12 bg-sand-25 shadow-[0_24px_60px_-32px_rgba(13,59,46,0.55)] transition focus-within:border-pine-600/40 focus-within:shadow-[0_28px_70px_-34px_rgba(13,59,46,0.6)] ${
        hero ? "p-2.5 sm:p-3" : "p-2"
      }`}
    >
      {listening && (
        <div
          role="status"
          aria-live="polite"
          className="mx-1.5 mb-2 mt-1 flex items-center gap-2 rounded-xl border border-clay-500/20 bg-clay-100/70 px-2.5 py-1.5 text-[10.5px] font-medium text-clay-600"
        >
          <span className="relative flex h-2 w-2 shrink-0">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-clay-500 opacity-60" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-clay-500" />
          </span>
          <span>أستمع إليك الآن… تحدّث بلغتك ثم اضغط على زر الإرسال أو أوقف الميكروفون.</span>
        </div>
      )}
      {!listening && speechError && (
        <div
          role="alert"
          className="mx-1.5 mb-2 mt-1 flex items-center gap-2 rounded-xl border border-clay-500/20 bg-clay-100/60 px-2.5 py-1.5 text-[10.5px] font-medium text-clay-600"
        >
          <AlertCircle className="h-3.5 w-3.5 shrink-0" />
          <span>{speechError}</span>
        </div>
      )}

      <div className="flex items-end gap-2">
        <textarea
          ref={inputRef}
          value={value}
          onChange={(event) => {
            if (recognitionRef.current) cancelListening();
            if (speechError) setSpeechError("");
            updateValue(event.target.value);
          }}
          onKeyDown={handleKeyDown}
          rows={1}
          maxLength={1000}
          dir="auto"
          placeholder="اكتب سؤالك عن الجزائر بأي لغة… العربية، الدارجة، English, Français"
          className={`thin-scroll min-h-[52px] flex-1 resize-none bg-transparent px-3 py-3.5 text-start text-ink-900 outline-none placeholder:text-ink-400 ${
            hero ? "text-[15px] leading-7 sm:px-4 sm:text-base" : "text-[14.5px] leading-7"
          }`}
          aria-label="سؤالك عن الجزائر بأي لغة"
          disabled={false}
        />
        <button
          type="button"
          onClick={listening ? stopListening : startListening}
          aria-label={listening ? "إيقاف الإدخال الصوتي" : "التحدّث بسؤالك"}
          aria-pressed={listening}
          title={
            speechSupported
              ? listening
                ? "إيقاف الاستماع"
                : "اضغط وتحدّث بسؤالك بدلاً من الكتابة"
              : "الإدخال الصوتي غير مدعوم في هذا المتصفح"
          }
          className={`mb-0.5 grid h-12 w-12 shrink-0 place-items-center rounded-2xl border transition active:scale-95 ${
            listening
              ? "animate-pulse border-clay-500 bg-clay-500 text-white shadow-[0_10px_22px_-10px_rgba(201,75,50,0.9)] hover:bg-clay-600"
              : "border-pine-900/12 bg-sand-100 text-pine-800 hover:border-pine-600/30 hover:bg-pine-50"
          } ${!speechSupported ? "opacity-70" : ""}`}
        >
          {listening ? <MicOff className="h-5 w-5" strokeWidth={2.2} /> : <Mic className="h-5 w-5" strokeWidth={2.2} />}
        </button>
        {isStreaming ? (
          <button
            type="button"
            onClick={() => {
              if (listening || recognitionRef.current) cancelListening();
              onStop();
            }}
            className="mb-0.5 inline-flex h-12 shrink-0 items-center gap-2 rounded-2xl bg-ink-800 px-4 text-xs font-semibold text-sand-50 shadow-md transition hover:bg-ink-950 active:scale-95"
            aria-label="إيقاف توليد الإجابة"
          >
            <Square className="h-3.5 w-3.5 fill-current" />
            <span className="hidden sm:inline">إيقاف</span>
          </button>
        ) : (
          <button
            type="submit"
            disabled={value.trim().length < 2}
            className="mb-0.5 grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-clay-500 text-white shadow-[0_10px_22px_-10px_rgba(201,75,50,0.9)] transition hover:bg-clay-600 active:scale-95 disabled:bg-sand-300 disabled:text-sand-50 disabled:shadow-none"
            aria-label="إرسال السؤال"
          >
            <ArrowUp className="h-5 w-5" strokeWidth={2.5} />
          </button>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 px-1.5 pb-0.5 pt-1 sm:px-2.5">
        <div
          className="flex items-center gap-0.5 rounded-full border border-pine-900/8 bg-sand-100/75 p-0.5"
          role="group"
          aria-label="طريقة استرجاع المصادر"
        >
          {MODES.map((mode) => {
            const active = retrievalMode === mode.id;
            const disabled = mode.id === "vector" && !vectorAvailable;
            return (
              <button
                key={mode.id}
                type="button"
                title={disabled ? "فهرس المتجهات غير متوافق مع النموذج الحالي؛ أعد بناء الفهرس" : mode.title}
                disabled={disabled}
                onClick={() => onModeChange(mode.id)}
                className={`rounded-full px-2.5 py-1 text-[10px] font-semibold transition sm:text-[10.5px] ${
                  active
                    ? "bg-white text-pine-800 shadow-[0_2px_8px_-4px_rgba(13,59,46,0.5)]"
                    : "text-ink-500 hover:text-pine-800"
                } ${disabled ? "cursor-not-allowed opacity-40" : ""}`}
                aria-pressed={active}
              >
                {mode.label}
              </button>
            );
          })}
        </div>
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1 rounded-full border border-pine-900/8 bg-sand-100/75 px-2 py-1">
            <Languages className="h-3.5 w-3.5 shrink-0 text-pine-600" aria-hidden="true" />
            <select
              value={speechLang}
              onChange={handleSpeechLanguage}
              aria-label="لغة الإدخال الصوتي"
              title="لغة الإدخال الصوتي"
              className="max-w-[128px] cursor-pointer bg-transparent text-[10px] font-semibold text-pine-800 outline-none"
            >
              {SPEECH_LANGUAGES.map((language) => (
                <option key={language.id} value={language.id}>
                  {language.label}
                </option>
              ))}
            </select>
          </div>
          <p className="hidden text-[10px] font-medium text-ink-400 sm:block">
            <kbd className="font-sans font-semibold text-ink-500">Enter</kbd> للإرسال
            <span className="mx-1.5 text-ink-300">·</span>
            <kbd className="font-sans font-semibold text-ink-500">Shift + Enter</kbd> لسطر جديد
          </p>
        </div>
      </div>
    </form>
  );
}

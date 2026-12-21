import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertCircle, CheckCircle2, RefreshCw, X } from "lucide-react";
import { api, streamChat } from "./api.js";
import ChatView from "./components/ChatView.jsx";
import Composer from "./components/Composer.jsx";
import Header from "./components/Header.jsx";
import Sidebar from "./components/Sidebar.jsx";
import SourceDrawer from "./components/SourceDrawer.jsx";
import Welcome from "./components/Welcome.jsx";
import { truncate } from "./lib/format.js";

const FALLBACK_SUGGESTIONS = [
  { id: "capital", category: "جغرافيا", question: "ما هي عاصمة الجزائر؟", hint: "المدينة، الموقع والسكان" },
  { id: "independence", category: "تاريخ", question: "متى استقلت الجزائر عن فرنسا؟", hint: "من الثورة إلى 5 يوليو 1962" },
  { id: "emir", category: "شخصيات", question: "من هو الأمير عبد القادر؟", hint: "مؤسس الدولة الجزائرية الحديثة" },
  { id: "food", category: "ثقافة", question: "ما هي أشهر الأطباق في المطبخ الجزائري؟", hint: "من الكسكس إلى الشخشوخة" },
  { id: "timgad", category: "آثار", question: "أين تقع مدينة تيمقاد الأثرية؟", hint: "مدينة رومانية في الأوراس" },
  { id: "sonatrach", category: "اقتصاد", question: "ما هو دور سوناطراك في اقتصاد الجزائر؟", hint: "النفط والغاز والريع" },
  { id: "revolution", category: "تاريخ", question: "ما هي أهم محطات الثورة التحريرية؟", hint: "ثورة أول نوفمبر 1954" },
  { id: "cities", category: "مدن", question: "ما هي ثاني أكبر مدينة في الجزائر؟", hint: "بعد العاصمة: وهران، قسنطينة…" },
];

function Toast({ toast, onClose, onRetry }) {
  useEffect(() => {
    if (!toast) return undefined;
    const timer = window.setTimeout(onClose, toast.retry ? 9000 : 4800);
    return () => window.clearTimeout(timer);
  }, [toast, onClose]);

  if (!toast) return null;
  const success = toast.tone === "success";
  return (
    <div
      role={success ? "status" : "alert"}
      className={`absolute left-1/2 top-[74px] z-30 flex w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 animate-rise items-start gap-2.5 rounded-2xl border bg-sand-25/95 px-4 py-3 shadow-lift backdrop-blur ${
        success ? "border-pine-600/25" : "border-clay-500/25"
      }`}
    >
      {success ? (
        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-pine-600" />
      ) : (
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-clay-500" />
      )}
      <p className="flex-1 text-[11.5px] font-medium leading-6 text-ink-800">{toast.message}</p>
      {toast.retry && onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-pine-800 px-2.5 py-1.5 text-[10px] font-semibold text-sand-50 transition hover:bg-pine-700"
        >
          <RefreshCw className="h-3 w-3" />
          إعادة المحاولة
        </button>
      )}
      <button
        type="button"
        onClick={onClose}
        className="grid h-6 w-6 shrink-0 place-items-center rounded-lg text-ink-400 transition hover:bg-pine-900/5 hover:text-ink-700"
        aria-label="إغلاق التنبيه"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}

function ConversationSkeleton() {
  return (
    <div className="mx-auto w-full max-w-[920px] space-y-6 px-4 pb-8 pt-8 sm:px-7">
      <div className="flex animate-pulse justify-start">
        <div className="h-14 w-[52%] rounded-[22px] rounded-tr-md bg-pine-900/12" />
      </div>
      <div className="flex animate-pulse gap-4">
        <div className="hidden h-9 w-9 shrink-0 rounded-xl bg-pine-900/12 sm:block" />
        <div className="flex-1 space-y-3 rounded-[24px] border border-pine-900/8 bg-sand-25/70 p-5">
          <div className="h-3 w-28 rounded-full bg-pine-900/10" />
          <div className="h-3.5 w-full rounded-full bg-pine-900/8" />
          <div className="h-3.5 w-[92%] rounded-full bg-pine-900/8" />
          <div className="h-3.5 w-[74%] rounded-full bg-pine-900/8" />
          <div className="mt-4 grid grid-cols-2 gap-2">
            <div className="h-16 rounded-2xl bg-pine-900/6" />
            <div className="h-16 rounded-2xl bg-pine-900/6" />
          </div>
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [meta, setMeta] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [conversationsLoading, setConversationsLoading] = useState(true);
  const [currentId, setCurrentId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [activeSource, setActiveSource] = useState(null);
  const [toast, setToast] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [loadingConversation, setLoadingConversation] = useState(false);
  const [retrievalMode, setRetrievalMode] = useState(() => {
    try {
      return window.localStorage.getItem("maarifa_mode") || "hybrid";
    } catch {
      return "hybrid";
    }
  });

  const abortRef = useRef(null);
  const runIdRef = useRef(0);
  const conversationLoadRef = useRef(0);
  const currentIdRef = useRef(null);
  const stickToBottomRef = useRef(true);
  const scrollRef = useRef(null);
  const composerRef = useRef(null);
  const closeToast = useCallback(() => setToast(null), []);
  const closeSource = useCallback(() => setActiveSource(null), []);

  const setActiveConversationId = useCallback((id) => {
    currentIdRef.current = id;
    setCurrentId(id);
  }, []);

  const loadConversations = useCallback(async ({ silent = false } = {}) => {
    try {
      const data = await api.conversations();
      setConversations(data.items || []);
    } catch (error) {
      if (!silent) setToast({ message: error.message, retry: true });
    } finally {
      setConversationsLoading(false);
    }
  }, []);

  const loadMeta = useCallback(async () => {
    try {
      const data = await api.meta();
      setMeta(data);
      if (data?.index && data.index.vector_available === false) {
        setRetrievalMode((previous) => (previous === "vector" ? "hybrid" : previous));
      }
    } catch (error) {
      setToast({ message: error.message, retry: true });
    }
  }, []);

  useEffect(() => {
    loadMeta();
    loadConversations();
    return () => {
      runIdRef.current += 1;
      abortRef.current?.abort();
    };
  }, [loadMeta, loadConversations]);

  useEffect(() => {
    const element = scrollRef.current;
    if (element && stickToBottomRef.current) {
      element.scrollTop = element.scrollHeight;
    }
  }, [messages, loadingConversation]);

  const handleRetry = useCallback(() => {
    setToast(null);
    loadMeta();
    loadConversations();
  }, [loadMeta, loadConversations]);

  const handleScroll = () => {
    const element = scrollRef.current;
    if (!element) return;
    stickToBottomRef.current = element.scrollHeight - element.scrollTop - element.clientHeight < 150;
  };

  const handleModeChange = (mode) => {
    setRetrievalMode(mode);
    try {
      window.localStorage.setItem("maarifa_mode", mode);
    } catch {
      // localStorage can be unavailable in private contexts; the in-memory mode still works.
    }
  };

  const updatePending = useCallback((key, updater) => {
    setMessages((previous) => previous.map((message) => (message._key === key ? updater(message) : message)));
  }, []);

  const cancelCurrentRun = useCallback(() => {
    runIdRef.current += 1;
    const controller = abortRef.current;
    abortRef.current = null;
    controller?.abort();
    setIsStreaming(false);
  }, []);

  const sendQuestion = useCallback(
    async (rawQuestion) => {
      const question = (rawQuestion || "").replace(/\s+/g, " ").trim();
      if (question.length < 2 || isStreaming) return;

      const runId = runIdRef.current + 1;
      runIdRef.current = runId;
      const controller = new AbortController();
      abortRef.current = controller;
      const timestamp = Date.now();
      const userKey = `user-${timestamp}`;
      const pendingKey = `pending-${timestamp}`;
      const modeAtSend = retrievalMode;
      const conversationIdAtSend = currentIdRef.current;

      setToast(null);
      setActiveSource(null);
      setSidebarOpen(false);
      setIsStreaming(true);
      stickToBottomRef.current = true;

      setMessages((previous) => [
        ...previous,
        {
          _key: userKey,
          id: userKey,
          role: "user",
          content: question,
          created_at: new Date().toISOString(),
        },
        {
          _key: pendingKey,
          id: pendingKey,
          role: "assistant",
          content: "",
          sources: [],
          rewritten_question: null,
          retrieval_mode: modeAtSend,
          latency_ms: null,
          user_rating: null,
          pending: true,
        },
      ]);

      try {
        await streamChat({
          question,
          conversationId: conversationIdAtSend,
          retrievalMode: modeAtSend,
          signal: controller.signal,
          onEvent: (event) => {
            if (runIdRef.current !== runId) return;
            switch (event.type) {
              case "conversation": {
                const conversation = event.conversation;
                if (conversation?.id && currentIdRef.current !== conversation.id) {
                  setActiveConversationId(conversation.id);
                  setConversations((previous) =>
                    previous.some((item) => item.id === conversation.id)
                      ? previous
                      : [{ ...conversation, message_count: 1, preview: "" }, ...previous],
                  );
                }
                break;
              }
              case "rewrite":
                updatePending(pendingKey, (message) => ({
                  ...message,
                  rewritten_question: event.question,
                }));
                break;
              case "sources":
                updatePending(pendingKey, (message) => ({
                  ...message,
                  sources: event.sources || [],
                  retrieval_mode: event.retrieval_mode || message.retrieval_mode,
                }));
                break;
              case "token":
                updatePending(pendingKey, (message) => ({
                  ...message,
                  content: message.content + (event.content || ""),
                }));
                break;
              case "done":
                updatePending(pendingKey, (message) => ({
                  ...message,
                  id: event.message_id || message.id,
                  content: event.answer ?? message.content,
                  sources: event.sources || message.sources,
                  rewritten_question: event.rewritten_question ?? message.rewritten_question,
                  retrieval_mode: event.retrieval_mode || message.retrieval_mode,
                  latency_ms: event.latency_ms ?? message.latency_ms,
                  created_at: event.created_at || message.created_at,
                  user_rating: null,
                  pending: false,
                }));
                break;
              case "error":
                updatePending(pendingKey, (message) => ({
                  ...message,
                  pending: false,
                  failed: true,
                  content: event.message || "تعذّر إكمال الإجابة. حاول مرة أخرى.",
                }));
                setToast({ message: event.message || "تعذّر إكمال الإجابة.", retry: false });
                break;
              default:
                break;
            }
          },
        });
      } catch (error) {
        if (runIdRef.current !== runId) return;
        if (error?.name === "AbortError") {
          updatePending(pendingKey, (message) => ({
            ...message,
            pending: false,
            aborted: true,
            content: message.content || "توقفت الإجابة قبل أن تبدأ.",
          }));
        } else {
          const message = error?.message || "تعذّر إكمال الإجابة. حاول مرة أخرى.";
          updatePending(pendingKey, (current) => ({
            ...current,
            pending: false,
            failed: true,
            content: message,
          }));
          setToast({ message, retry: false });
        }
      } finally {
        if (runIdRef.current === runId) {
          abortRef.current = null;
          setIsStreaming(false);
          loadConversations({ silent: true });
        }
      }
    },
    [isStreaming, retrievalMode, setActiveConversationId, updatePending, loadConversations],
  );

  const handleStop = useCallback(() => {
    const controller = abortRef.current;
    if (!controller) return;
    runIdRef.current += 1;
    abortRef.current = null;
    controller.abort();
    setIsStreaming(false);
    stickToBottomRef.current = true;
    setMessages((previous) =>
      previous.map((message) =>
        message.pending
          ? {
              ...message,
              pending: false,
              aborted: true,
              content: message.content || "توقفت الإجابة قبل أن تبدأ.",
            }
          : message,
      ),
    );
    window.setTimeout(() => loadConversations({ silent: true }), 450);
  }, [loadConversations]);

  const handleNewChat = useCallback(() => {
    cancelCurrentRun();
    conversationLoadRef.current += 1;
    setLoadingConversation(false);
    setActiveConversationId(null);
    setMessages([]);
    setActiveSource(null);
    setSidebarOpen(false);
    setToast(null);
    stickToBottomRef.current = true;
    window.requestAnimationFrame(() => {
      if (scrollRef.current) scrollRef.current.scrollTop = 0;
      composerRef.current?.focus();
    });
  }, [cancelCurrentRun, setActiveConversationId]);

  const handleSelectConversation = useCallback(
    async (id) => {
      if (id === currentIdRef.current && messages.length > 0 && !isStreaming) {
        setSidebarOpen(false);
        return;
      }
      cancelCurrentRun();
      const loadId = conversationLoadRef.current + 1;
      conversationLoadRef.current = loadId;
      setSidebarOpen(false);
      setActiveSource(null);
      setToast(null);
      setActiveConversationId(id);
      setMessages([]);
      setLoadingConversation(true);
      stickToBottomRef.current = true;
      try {
        const conversation = await api.conversation(id);
        if (conversationLoadRef.current !== loadId) return;
        setMessages(
          (conversation.messages || []).map((message) => ({ ...message, _key: `db-${message.id}` })),
        );
      } catch (error) {
        if (conversationLoadRef.current !== loadId) return;
        setToast({ message: error.message, retry: false });
        if (error.message.includes("غير موجودة")) {
          setActiveConversationId(null);
          loadConversations({ silent: true });
        }
      } finally {
        if (conversationLoadRef.current === loadId) setLoadingConversation(false);
      }
    },
    [cancelCurrentRun, isStreaming, loadConversations, messages.length, setActiveConversationId],
  );

  const handleDeleteConversation = useCallback(
    async (conversation) => {
      const confirmed = window.confirm(
        `حذف محادثة «${truncate(conversation.title, 48)}»؟\nلا يمكن التراجع عن هذا الإجراء.`,
      );
      if (!confirmed) return;
      setDeletingId(conversation.id);
      try {
        await api.deleteConversation(conversation.id);
        setConversations((previous) => previous.filter((item) => item.id !== conversation.id));
        if (currentIdRef.current === conversation.id) {
          cancelCurrentRun();
          conversationLoadRef.current += 1;
          setLoadingConversation(false);
          setActiveConversationId(null);
          setMessages([]);
          setActiveSource(null);
        }
        setToast({ message: "حُذفت المحادثة من السجل.", retry: false, tone: "success" });
      } catch (error) {
        setToast({ message: error.message, retry: false });
      } finally {
        setDeletingId(null);
      }
    },
    [cancelCurrentRun, loadConversations, setActiveConversationId],
  );

  const handleFeedback = useCallback(async (message, rating) => {
    try {
      const result = await api.feedback(message.id, rating);
      setMessages((previous) =>
        previous.map((item) =>
          item.id === message.id ? { ...item, user_rating: result.rating } : item,
        ),
      );
    } catch (error) {
      setToast({ message: error.message, retry: false });
    }
  }, []);

  const handleOpenSource = useCallback((source) => {
    setActiveSource(source);
  }, []);

  const suggestions = useMemo(
    () => (meta?.suggestions?.length ? meta.suggestions : FALLBACK_SUGGESTIONS),
    [meta],
  );

  const currentTitle = useMemo(() => {
    if (!currentId) return null;
    const conversation = conversations.find((item) => item.id === currentId);
    if (conversation?.title) return conversation.title;
    const firstQuestion = messages.find((message) => message.role === "user")?.content;
    return firstQuestion ? truncate(firstQuestion, 52) : null;
  }, [conversations, currentId, messages]);

  const composerProps = {
    onSend: sendQuestion,
    onStop: handleStop,
    isStreaming,
    retrievalMode,
    onModeChange: handleModeChange,
    inputRef: composerRef,
    vectorAvailable: meta?.index?.vector_available !== false,
  };

  const showWelcome = messages.length === 0 && !loadingConversation;

  return (
    <div dir="rtl" className="flex h-[100dvh] w-full overflow-hidden">
      {sidebarOpen && (
        <button
          type="button"
          className="fixed inset-0 z-30 animate-fade cursor-default bg-pine-950/45 backdrop-blur-[2px] lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-label="إغلاق قائمة المحادثات"
          tabIndex={-1}
        />
      )}

      <Sidebar
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        conversations={conversations}
        currentId={currentId}
        onSelect={handleSelectConversation}
        onNew={handleNewChat}
        onDelete={handleDeleteConversation}
        meta={meta}
        loading={conversationsLoading}
        deletingId={deletingId}
      />

      <div className="relative flex min-w-0 flex-1 flex-col">
        <Header
          onMenu={() => setSidebarOpen(true)}
          onNew={handleNewChat}
          meta={meta}
          currentTitle={currentTitle}
          isStreaming={isStreaming}
        />

        <Toast toast={toast} onClose={closeToast} onRetry={handleRetry} />

        <main
          ref={scrollRef}
          onScroll={handleScroll}
          className="thin-scroll relative min-h-0 flex-1 overflow-y-auto"
        >
          {loadingConversation ? (
            <ConversationSkeleton />
          ) : showWelcome ? (
            <Welcome
              meta={meta}
              suggestions={suggestions}
              onAsk={sendQuestion}
              composer={<Composer {...composerProps} variant="hero" />}
            />
          ) : (
            <ChatView
              messages={messages}
              onOpenSource={handleOpenSource}
              onFeedback={handleFeedback}
            />
          )}
        </main>

        {!showWelcome && !loadingConversation && (
          <div className="paper-panel shrink-0 border-t border-pine-900/10 px-3 pb-[max(0.65rem,env(safe-area-inset-bottom))] pt-2.5 sm:px-6 sm:pb-3">
            <div className="mx-auto w-full max-w-[920px]">
              <Composer {...composerProps} variant="docked" />
            </div>
          </div>
        )}
      </div>

      <SourceDrawer source={activeSource} onClose={closeSource} />
    </div>
  );
}

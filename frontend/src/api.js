export const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

function errorMessage(payload, fallback) {
  if (!payload) return fallback;
  if (typeof payload.detail === "string") return payload.detail;
  if (Array.isArray(payload.detail) && payload.detail[0]?.msg) return payload.detail[0].msg;
  if (typeof payload.message === "string") return payload.message;
  return fallback;
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("تعذّر الاتصال بخادم «معرفة». تأكد من تشغيل الواجهة الخلفية على المنفذ 8000.");
  }
  if (response.status === 204) return null;
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(errorMessage(payload, `حدث خطأ غير متوقع (${response.status})`));
  }
  return payload;
}

export const api = {
  meta: () => request("/api/meta"),
  conversations: () => request("/api/conversations"),
  conversation: (id) => request(`/api/conversations/${id}`),
  deleteConversation: (id) => request(`/api/conversations/${id}`, { method: "DELETE" }),
  feedback: (messageId, rating) =>
    request(`/api/messages/${messageId}/feedback`, {
      method: "POST",
      body: JSON.stringify({ rating }),
    }),
};

export async function streamChat({ question, conversationId, retrievalMode, signal, onEvent }) {
  let response;
  try {
    response = await fetch(`${API_BASE}/api/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify({
        question,
        conversation_id: conversationId || null,
        retrieval_mode: retrievalMode || null,
      }),
      signal,
    });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("تعذّر الاتصال بخادم «معرفة». تأكد من تشغيل الواجهة الخلفية على المنفذ 8000.");
  }

  if (!response.ok || !response.body) {
    const payload = await response.json().catch(() => null);
    throw new Error(errorMessage(payload, "تعذّر بدء المحادثة. حاول مرة أخرى."));
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const consumeFrame = (frame) => {
    for (const rawLine of frame.split(/\r?\n/)) {
      const line = rawLine.trim();
      if (!line.startsWith("data:")) continue;
      const data = line.slice(5).trim();
      if (!data) continue;
      try {
        onEvent(JSON.parse(data));
      } catch {
        // Ignore a malformed frame rather than killing an in-progress answer.
      }
    }
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let boundary = buffer.indexOf("\n\n");
      while (boundary !== -1) {
        const frame = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        consumeFrame(frame);
        boundary = buffer.indexOf("\n\n");
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) consumeFrame(buffer);
  } finally {
    reader.releaseLock();
  }
}

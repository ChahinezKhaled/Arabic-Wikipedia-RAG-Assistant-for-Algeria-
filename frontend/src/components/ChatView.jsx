import MessageBubble from "./MessageBubble.jsx";

export default function ChatView({ messages, onOpenSource, onFeedback }) {
  let previousUserQuestion = null;
  return (
    <div className="mx-auto w-full max-w-[920px] px-4 pb-8 pt-6 sm:px-7 sm:pt-8">
      <div className="space-y-6 sm:space-y-7">
        {messages.map((message, index) => {
          if (message.role === "user") previousUserQuestion = message.content;
          return (
            <MessageBubble
              key={message._key || message.id || `${message.role}-${index}`}
              message={message}
              previousQuestion={previousUserQuestion}
              onOpenSource={onOpenSource}
              onFeedback={onFeedback}
            />
          );
        })}
      </div>
      <p className="mt-8 text-center text-[9.5px] leading-5 text-ink-400">
        قد تحتوي الإجابات على أخطاء؛ تحقّق دائماً من المقاطع الأصلية عبر روابط المصادر.
      </p>
    </div>
  );
}

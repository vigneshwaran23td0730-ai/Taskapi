import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { AlertCircle, Loader2, RefreshCw, Send, Sparkles, Trash2 } from "lucide-react";
import { ApiError, apiClient } from "../api/client";
import type { AISettings, ChatMessage } from "../types";
import { FormattedText } from "./FormattedText";

interface ChatInterfaceProps {
  token: string;
  aiSettings: AISettings;
  onChatCountChange: () => void;
  onUnauthorized: () => void;
}

const STARTER_PROMPTS = [
  "What is Python?",
  "Explain how JWT authentication works in FastAPI.",
  "What is Artificial Intelligence?",
];

export function ChatInterface({
  token,
  aiSettings,
  onChatCountChange,
  onUnauthorized,
}: ChatInterfaceProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  const loadHistory = async () => {
    setLoadingHistory(true);
    setError(null);
    try {
      const res = await apiClient.getHistory(token, { limit: 100, offset: 0, order: "asc" });
      setMessages(res.items);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onUnauthorized();
        return;
      }
      setError(err instanceof Error ? err.message : "Failed to load chat history.");
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    void loadHistory();
  }, [token]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const submitQuestion = async (rawQuestion: string) => {
    const trimmed = rawQuestion.trim();
    if (!trimmed || sending) return;

    setSending(true);
    setError(null);
    try {
      const created = await apiClient.askQuestion(token, trimmed, aiSettings);
      setMessages((prev) => [...prev, created]);
      setQuestion("");
      onChatCountChange();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onUnauthorized();
        return;
      }
      setError(err instanceof Error ? err.message : "Failed to get AI response.");
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submitQuestion(question);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submitQuestion(question);
    }
  };

  const handleDelete = async (id: number) => {
    setError(null);
    try {
      await apiClient.deleteMessage(token, id);
      setMessages((prev) => prev.filter((item) => item.id !== id));
      onChatCountChange();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onUnauthorized();
        return;
      }
      setError(err instanceof Error ? err.message : "Failed to delete message.");
    }
  };

  return (
    <main className="chat-layout">
      <div className="chat-toolbar">
        <span className="chat-toolbar-title">
          Conversation History ({messages.length})
        </span>
        <button
          type="button"
          className="nav-link"
          onClick={() => void loadHistory()}
          disabled={loadingHistory}
        >
          <RefreshCw size={14} />
          <span>Refresh</span>
        </button>
      </div>

      {error && (
        <div className="alert-error" role="alert">
          <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
          <span>{error}</span>
        </div>
      )}

      <div className="chat-messages">
        {loadingHistory ? (
          <div className="center-loader">
            <Loader2 size={24} />
            <span>Loading your chat history...</span>
          </div>
        ) : messages.length === 0 && !sending ? (
          <div className="empty-state">
            <Sparkles size={32} color="#818cf8" style={{ marginBottom: "0.75rem" }} />
            <h2>Ask your AI Assistant</h2>
            <p>
              Every question and AI response is stored securely in PostgreSQL and linked
              to your authenticated user profile.
            </p>
            <div className="prompt-chips">
              {STARTER_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="prompt-chip"
                  onClick={() => void submitQuestion(prompt)}
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <>
            {messages.map((item) => (
              <div className="chat-turn" key={item.id}>
                <div className="bubble-row user">
                  <div className="bubble user">{item.question}</div>
                </div>
                <div className="bubble-row">
                  <div className="bubble ai">
                    <FormattedText content={item.answer} />
                    <div className="bubble-meta">
                      <span className="model-badge">
                        {item.provider} · {item.model_used}
                      </span>
                      <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                        <span>{new Date(item.created_at).toLocaleString()}</span>
                        <button
                          type="button"
                          className="delete-btn"
                          title="Delete message"
                          onClick={() => void handleDelete(item.id)}
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            ))}

            {sending && (
              <div className="bubble-row">
                <div className="bubble ai" style={{ color: "#94a3b8" }}>
                  Thinking...
                </div>
              </div>
            )}
          </>
        )}
        <div ref={endRef} />
      </div>

      <form className="composer" onSubmit={handleSubmit}>
        <textarea
          className="composer-input"
          rows={1}
          placeholder="Ask a question... (Press Enter to send, Shift+Enter for new line)"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={handleKeyDown}
          maxLength={4000}
          disabled={sending}
        />
        <button
          className="composer-submit"
          type="submit"
          disabled={sending || !question.trim()}
        >
          {sending ? <Loader2 size={16} /> : <Send size={16} />}
          <span>{sending ? "Asking..." : "Ask AI"}</span>
        </button>
      </form>
    </main>
  );
}

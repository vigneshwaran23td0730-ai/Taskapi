import { Bot, ExternalLink, KeyRound, LogOut } from "lucide-react";
import { SWAGGER_DOCS_URL } from "../api/client";
import type { AISettings, UserProfile } from "../types";

interface NavbarProps {
  profile: UserProfile | null;
  aiSettings: AISettings;
  onOpenAISettings: () => void;
  onLogout: () => void;
}

export function Navbar({ profile, aiSettings, onOpenAISettings, onLogout }: NavbarProps) {
  const initials = profile
    ? (profile.full_name || profile.username).slice(0, 2).toUpperCase()
    : "AI";

  const hasCustomKey = Boolean(aiSettings.apiKey.trim());

  return (
    <header className="navbar">
      <div className="brand">
        <div className="brand-icon">
          <Bot size={20} />
        </div>
        <div>
          <div className="brand-title">Mini AI Assistant</div>
          <div className="brand-sub">FastAPI · JWT · PostgreSQL</div>
        </div>
      </div>

      <div className="navbar-actions">
        <button
          type="button"
          className={`nav-link ${hasCustomKey ? "nav-link-active" : ""}`}
          onClick={onOpenAISettings}
          title="Configure OpenAI or Gemini API key"
        >
          <KeyRound size={14} />
          <span>{hasCustomKey ? "AI Key Active" : "AI Key"}</span>
        </button>

        <a
          className="nav-link"
          href={SWAGGER_DOCS_URL}
          target="_blank"
          rel="noreferrer"
        >
          <span>Swagger Docs</span>
          <ExternalLink size={14} />
        </a>

        {profile && (
          <>
            <div className="profile-pill" title={`${profile.email}`}>
              <div className="profile-avatar">{initials}</div>
              <div className="profile-meta">
                <span>@{profile.username}</span>
                <span className="profile-count">{profile.total_chats} chats</span>
              </div>
            </div>

            <button className="btn-ghost" type="button" onClick={onLogout}>
              <LogOut size={15} />
              <span>Logout</span>
            </button>
          </>
        )}
      </div>
    </header>
  );
}

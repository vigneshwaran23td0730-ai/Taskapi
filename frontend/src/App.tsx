import { useCallback, useEffect, useState } from "react";
import { ApiError, apiClient } from "./api/client";
import { AISettingsModal } from "./components/AISettingsModal";
import { AuthForm } from "./components/AuthForm";
import { ChatInterface } from "./components/ChatInterface";
import { Navbar } from "./components/Navbar";
import type { AISettings, TokenResponse, UserProfile } from "./types";

const TOKEN_STORAGE_KEY = "taskapi_jwt_token";
const AI_SETTINGS_STORAGE_KEY = "taskapi_ai_settings";

const DEFAULT_AI_SETTINGS: AISettings = {
  provider: "auto",
  apiKey: "",
  model: "",
};

function loadAISettings(): AISettings {
  try {
    const raw = localStorage.getItem(AI_SETTINGS_STORAGE_KEY);
    if (!raw) return DEFAULT_AI_SETTINGS;
    const parsed = JSON.parse(raw) as Partial<AISettings>;
    return {
      provider: parsed.provider || "auto",
      apiKey: parsed.apiKey || "",
      model: parsed.model || "",
    };
  } catch {
    return DEFAULT_AI_SETTINGS;
  }
}

export function App() {
  const [token, setToken] = useState<string | null>(() =>
    localStorage.getItem(TOKEN_STORAGE_KEY)
  );
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [bootstrapping, setBootstrapping] = useState<boolean>(() =>
    Boolean(localStorage.getItem(TOKEN_STORAGE_KEY))
  );
  const [aiSettings, setAiSettings] = useState<AISettings>(loadAISettings);
  const [showAISettings, setShowAISettings] = useState(false);

  const handleLogout = useCallback(() => {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken(null);
    setProfile(null);
  }, []);

  const fetchProfile = useCallback(
    async (activeToken: string) => {
      try {
        const userProfile = await apiClient.getProfile(activeToken);
        setProfile(userProfile);
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          handleLogout();
        }
      } finally {
        setBootstrapping(false);
      }
    },
    [handleLogout]
  );

  useEffect(() => {
    if (token) {
      void fetchProfile(token);
    } else {
      setBootstrapping(false);
    }
  }, [token, fetchProfile]);

  const handleAuthSuccess = (auth: TokenResponse) => {
    localStorage.setItem(TOKEN_STORAGE_KEY, auth.access_token);
    setToken(auth.access_token);
    setProfile({ ...auth.user, total_chats: 0 });
  };

  const handleSaveAISettings = (next: AISettings) => {
    setAiSettings(next);
    localStorage.setItem(AI_SETTINGS_STORAGE_KEY, JSON.stringify(next));
  };

  return (
    <div className="app-shell">
      <Navbar
        profile={profile}
        aiSettings={aiSettings}
        onOpenAISettings={() => setShowAISettings(true)}
        onLogout={handleLogout}
      />
      {bootstrapping ? (
        <div className="center-loader">
          <span>Restoring session...</span>
        </div>
      ) : token ? (
        <ChatInterface
          token={token}
          aiSettings={aiSettings}
          onChatCountChange={() => void fetchProfile(token)}
          onUnauthorized={handleLogout}
        />
      ) : (
        <AuthForm onSuccess={handleAuthSuccess} />
      )}
      {showAISettings && (
        <AISettingsModal
          settings={aiSettings}
          onSave={handleSaveAISettings}
          onClose={() => setShowAISettings(false)}
        />
      )}
    </div>
  );
}

export default App;

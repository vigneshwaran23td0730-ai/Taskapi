import { useCallback, useEffect, useState } from "react";
import { ApiError, apiClient } from "./api/client";
import { AuthForm } from "./components/AuthForm";
import { ChatInterface } from "./components/ChatInterface";
import { Navbar } from "./components/Navbar";
import type { TokenResponse, UserProfile } from "./types";

const TOKEN_STORAGE_KEY = "taskapi_jwt_token";

export function App() {
  const [token, setToken] = useState<string | null>(() =>
    localStorage.getItem(TOKEN_STORAGE_KEY)
  );
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [bootstrapping, setBootstrapping] = useState<boolean>(() =>
    Boolean(localStorage.getItem(TOKEN_STORAGE_KEY))
  );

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

  return (
    <div className="app-shell">
      <Navbar profile={profile} onLogout={handleLogout} />
      {bootstrapping ? (
        <div className="center-loader">
          <span>Restoring session...</span>
        </div>
      ) : token ? (
        <ChatInterface
          token={token}
          onChatCountChange={() => void fetchProfile(token)}
          onUnauthorized={handleLogout}
        />
      ) : (
        <AuthForm onSuccess={handleAuthSuccess} />
      )}
    </div>
  );
}

export default App;

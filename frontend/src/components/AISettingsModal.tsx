import { useState, type FormEvent } from "react";
import { KeyRound, X } from "lucide-react";
import type { AIProviderOption, AISettings } from "../types";

interface AISettingsModalProps {
  settings: AISettings;
  onSave: (next: AISettings) => void;
  onClose: () => void;
}

export function AISettingsModal({ settings, onSave, onClose }: AISettingsModalProps) {
  const [provider, setProvider] = useState<AIProviderOption>(settings.provider);
  const [apiKey, setApiKey] = useState(settings.apiKey);
  const [model, setModel] = useState(settings.model);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    onSave({
      provider,
      apiKey: apiKey.trim(),
      model: model.trim(),
    });
    onClose();
  };

  const handleClear = () => {
    const reset: AISettings = { provider: "auto", apiKey: "", model: "" };
    onSave(reset);
    onClose();
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="AI Provider Settings">
      <div className="modal-card">
        <div className="modal-header">
          <div style={{ display: "flex", alignItems: "center", gap: "0.55rem" }}>
            <KeyRound size={18} color="#818cf8" />
            <h2>AI Provider Settings</h2>
          </div>
          <button type="button" className="delete-btn" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <p className="modal-desc">
          Leave blank to use the backend default (`.env` key or built-in assistant). Or paste your
          own Google Gemini or OpenAI key here — stored only in your browser.
        </p>

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="ai-provider">
              Provider
            </label>
            <select
              id="ai-provider"
              className="form-input"
              value={provider}
              onChange={(e) => setProvider(e.target.value as AIProviderOption)}
            >
              <option value="auto">Auto (API key if set, otherwise Free AI API)</option>
              <option value="free">Free AI API (no key required)</option>
              <option value="gemini">Google Gemini</option>
              <option value="openai">OpenAI</option>
              <option value="mock">Built-in Offline Assistant</option>
            </select>
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="ai-api-key">
              API Key (optional)
            </label>
            <input
              id="ai-api-key"
              className="form-input"
              type="password"
              placeholder="AIza... (Gemini) or sk-... (OpenAI)"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="ai-model">
              Model Override (optional)
            </label>
            <input
              id="ai-model"
              className="form-input"
              type="text"
              placeholder={provider === "gemini" ? "gemini-2.5-flash" : "gpt-4o-mini"}
              value={model}
              onChange={(e) => setModel(e.target.value)}
            />
          </div>

          <div className="modal-actions">
            <button type="button" className="nav-link" onClick={handleClear}>
              Reset to Default
            </button>
            <button type="submit" className="composer-submit">
              Save Settings
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string | null;
  is_active: boolean;
  created_at: string;
}

export interface UserProfile extends User {
  total_chats: number;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface ChatMessage {
  id: number;
  user_id: number;
  question: string;
  answer: string;
  provider: string;
  model_used: string;
  created_at: string;
}

export interface ChatHistoryResponse {
  items: ChatMessage[];
  total: number;
  limit: number;
  offset: number;
}

export interface ApiErrorDetail {
  field: string | null;
  message: string;
}

export interface ApiErrorPayload {
  error: string;
  message: string;
  details?: ApiErrorDetail[] | null;
  status_code: number;
}

export type AIProviderOption = "auto" | "free" | "gemini" | "openai" | "mock";

export interface AISettings {
  provider: AIProviderOption;
  apiKey: string;
  model: string;
}

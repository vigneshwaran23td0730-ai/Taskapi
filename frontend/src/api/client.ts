import type {
  AISettings,
  ApiErrorPayload,
  ChatHistoryResponse,
  ChatMessage,
  TokenResponse,
  UserProfile,
} from "../types";

const RAW_BASE_URL = import.meta.env.VITE_API_URL as string | undefined;
export const API_BASE_URL = (RAW_BASE_URL !== undefined ? RAW_BASE_URL : "/api").replace(/\/+$/, "");

export const SWAGGER_DOCS_URL =
  API_BASE_URL === "/api" ? "http://localhost:8000/docs" : `${API_BASE_URL}/docs`;

export class ApiError extends Error {
  status: number;
  code: string;
  details?: { field: string | null; message: string }[] | null;

  constructor(
    message: string,
    status: number,
    code = "api_error",
    details?: { field: string | null; message: string }[] | null
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new ApiError(
      "Unable to reach the backend API. Make sure the FastAPI server is running.",
      0,
      "network_error"
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  let payload: unknown = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    const errPayload = payload as Partial<ApiErrorPayload> | null;
    const detailsText = errPayload?.details
      ?.map((d) => (d.field ? `${d.field}: ${d.message}` : d.message))
      .join(" | ");
    const message =
      detailsText || errPayload?.message || `Request failed with status ${response.status}`;
    throw new ApiError(
      message,
      response.status,
      errPayload?.error || "http_error",
      errPayload?.details
    );
  }

  return payload as T;
}

export const apiClient = {
  register(data: {
    username: string;
    email: string;
    full_name?: string;
    password: string;
  }): Promise<TokenResponse> {
    return request<TokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  login(data: { email: string; password: string }): Promise<TokenResponse> {
    return request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  getProfile(token: string): Promise<UserProfile> {
    return request<UserProfile>("/users/me", { method: "GET" }, token);
  },

  askQuestion(
    token: string,
    question: string,
    aiSettings?: AISettings
  ): Promise<ChatMessage> {
    const body: Record<string, string> = { question };
    if (aiSettings?.provider && aiSettings.provider !== "auto") {
      body.provider = aiSettings.provider;
    }
    if (aiSettings?.apiKey?.trim()) {
      body.api_key = aiSettings.apiKey.trim();
    }
    if (aiSettings?.model?.trim()) {
      body.model = aiSettings.model.trim();
    }
    return request<ChatMessage>(
      "/chat/ask",
      {
        method: "POST",
        body: JSON.stringify(body),
      },
      token
    );
  },

  getHistory(
    token: string,
    params: { limit?: number; offset?: number; order?: "asc" | "desc" } = {}
  ): Promise<ChatHistoryResponse> {
    const query = new URLSearchParams();
    if (params.limit !== undefined) query.set("limit", String(params.limit));
    if (params.offset !== undefined) query.set("offset", String(params.offset));
    if (params.order) query.set("order", params.order);
    const qs = query.toString();
    return request<ChatHistoryResponse>(
      `/chat/history${qs ? `?${qs}` : ""}`,
      { method: "GET" },
      token
    );
  },

  deleteMessage(token: string, messageId: number): Promise<void> {
    return request<void>(`/chat/history/${messageId}`, { method: "DELETE" }, token);
  },
};

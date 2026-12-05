export interface ApiResponse<T = unknown> {
  data: T;
  status: number;
  message?: string;
}

export interface ApiRequestOptions extends RequestInit {
  params?: Record<string, string | number | boolean | undefined>;
  token?: string;
}

/** Pull a human-readable message out of a FastAPI error body ({detail: string | [{msg}]}). */
export function extractMessage(data: unknown, fallback: string): string {
  if (data && typeof data === "object") {
    const d = data as { detail?: unknown; message?: unknown };
    if (typeof d.detail === "string") return d.detail;
    if (Array.isArray(d.detail)) {
      return d.detail
        .map((e) => (e && typeof e === "object" && "msg" in e ? String((e as { msg: unknown }).msg) : String(e)))
        .join("; ");
    }
    if (typeof d.message === "string") return d.message;
  }
  return fallback;
}

export class ApiError extends Error {
  status: number;
  data?: unknown;

  constructor(message: string, status: number, data?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

export class ApiClient {
  private baseUrl: string;
  private defaultHeaders: HeadersInit;

  constructor(baseUrl?: string) {
    this.baseUrl =
      baseUrl ||
      (typeof process !== "undefined" && process.env.NEXT_PUBLIC_API_URL) ||
      "http://localhost:8000/api/v1";
    this.defaultHeaders = {
      "Content-Type": "application/json",
      Accept: "application/json",
    };
  }

  private getAuthToken(): string | null {
    if (typeof window !== "undefined") {
      return localStorage.getItem("quantlab_auth_token");
    }
    return null;
  }

  private buildUrl(path: string, params?: Record<string, string | number | boolean | undefined>): string {
    const cleanPath = path.startsWith("/") ? path : `/${path}`;
    const url = new URL(`${this.baseUrl}${cleanPath}`);

    if (params) {
      Object.entries(params).forEach(([key, val]) => {
        if (val !== undefined && val !== null) {
          url.searchParams.append(key, String(val));
        }
      });
    }

    return url.toString();
  }

  private async request<T>(
    endpoint: string,
    options: ApiRequestOptions = {}
  ): Promise<ApiResponse<T>> {
    const { params, token, headers, ...customConfig } = options;
    const authToken = token || this.getAuthToken();

    const requestHeaders: Record<string, string> = {
      ...(this.defaultHeaders as Record<string, string>),
      ...(headers as Record<string, string>),
    };

    if (authToken) {
      requestHeaders["Authorization"] = `Bearer ${authToken}`;
    }

    const url = this.buildUrl(endpoint, params);

    try {
      const response = await fetch(url, {
        headers: requestHeaders,
        ...customConfig,
      });

      const contentType = response.headers.get("content-type");
      const isJson = contentType && contentType.includes("application/json");
      const data = isJson ? await response.json() : await response.text();

      if (!response.ok) {
        if (response.status === 401 && authToken && typeof window !== "undefined") {
          // Expired/invalid session: drop it so the UI asks the user to sign in again.
          localStorage.removeItem("quantlab_auth_token");
          window.dispatchEvent(new Event("quantlab-auth-changed"));
        }
        throw new ApiError(
          extractMessage(data, `API request failed with status ${response.status}`),
          response.status,
          data
        );
      }

      return {
        data: data as T,
        status: response.status,
      };
    } catch (error) {
      if (error instanceof ApiError) {
        throw error;
      }
      throw new ApiError(
        error instanceof Error ? error.message : "Network error occurred",
        0
      );
    }
  }

  async get<T>(endpoint: string, options?: ApiRequestOptions): Promise<ApiResponse<T>> {
    return this.request<T>(endpoint, { ...options, method: "GET" });
  }

  async post<T>(
    endpoint: string,
    body?: unknown,
    options?: ApiRequestOptions
  ): Promise<ApiResponse<T>> {
    return this.request<T>(endpoint, {
      ...options,
      method: "POST",
      body: body ? JSON.stringify(body) : undefined,
    });
  }

  async put<T>(
    endpoint: string,
    body?: unknown,
    options?: ApiRequestOptions
  ): Promise<ApiResponse<T>> {
    return this.request<T>(endpoint, {
      ...options,
      method: "PUT",
      body: body ? JSON.stringify(body) : undefined,
    });
  }

  async delete<T>(endpoint: string, options?: ApiRequestOptions): Promise<ApiResponse<T>> {
    return this.request<T>(endpoint, { ...options, method: "DELETE" });
  }

  async upload<T>(
    endpoint: string,
    formData: FormData,
    options?: Omit<ApiRequestOptions, "body">
  ): Promise<ApiResponse<T>> {
    const { token, headers, ...customConfig } = options || {};
    const authToken = token || this.getAuthToken();

    const requestHeaders: Record<string, string> = {
      ...(headers as Record<string, string>),
    };

    if (authToken) {
      requestHeaders["Authorization"] = `Bearer ${authToken}`;
    }

    const url = this.buildUrl(endpoint);

    try {
      const response = await fetch(url, {
        method: "POST",
        headers: requestHeaders,
        body: formData,
        ...customConfig,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new ApiError(
          extractMessage(data, `Upload failed with status ${response.status}`),
          response.status,
          data
        );
      }

      return {
        data: data as T,
        status: response.status,
      };
    } catch (error) {
      if (error instanceof ApiError) {
        throw error;
      }
      throw new ApiError(
        error instanceof Error ? error.message : "File upload failed",
        0
      );
    }
  }
}

export const api = new ApiClient();
export default api;


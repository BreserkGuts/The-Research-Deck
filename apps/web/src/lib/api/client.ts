import type {
  ConfigStatusResponse,
  CreateResearchRunRequest,
  CreateResearchRunResponse,
  MethodologyResponse,
  ReportResponse,
  RunEventResponse,
  RunListResponse,
  RunSummaryResponse,
} from "@/lib/schemas/api";

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (configured) {
    return configured.replace(/\/+$/, "");
  }
  if (typeof window !== "undefined" && window.location.hostname === "127.0.0.1") {
    return "http://127.0.0.1:8000";
  }
  return "http://localhost:8000";
}

export class ApiError extends Error {
  code: string;
  status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}${path}`;
  let res: Response;
  try {
    res = await fetch(url, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
      cache: "no-store",
    });
  } catch (err) {
    const detail = err instanceof Error ? err.message : "Network error";
    throw new ApiError(
      "NETWORK_ERROR",
      `Failed to fetch from backend (${baseUrl}): ${detail}. Ensure the FastAPI server is running and CORS allows this origin.`,
      0
    );
  }

  if (!res.ok) {
    let code = "HTTP_ERROR";
    let message = `Request failed with status ${res.status}.`;
    try {
      const payload = (await res.json()) as {
        error?: { code?: string; message?: string };
      };
      if (payload?.error) {
        code = payload.error.code || code;
        message = payload.error.message || message;
      }
    } catch {
      // ignore non-JSON body
    }
    throw new ApiError(code, message, res.status);
  }

  return (await res.json()) as T;
}

export const researchApi = {
  getConfigStatus: () => apiFetch<ConfigStatusResponse>("/api/v1/config/status"),
  getMethodology: () => apiFetch<MethodologyResponse>("/api/v1/methodology/reliability"),
  createRun: (payload: CreateResearchRunRequest) =>
    apiFetch<CreateResearchRunResponse>("/api/v1/research-runs", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listRuns: (params?: { ticker?: string; status?: string; limit?: number; cursor?: string }) => {
    const query = new URLSearchParams();
    if (params?.ticker) query.set("ticker", params.ticker);
    if (params?.status) query.set("status", params.status);
    if (params?.limit) query.set("limit", String(params.limit));
    if (params?.cursor) query.set("cursor", params.cursor);
    const qs = query.toString();
    return apiFetch<RunListResponse>(`/api/v1/research-runs${qs ? `?${qs}` : ""}`);
  },
  getRun: (runId: string) => apiFetch<RunSummaryResponse>(`/api/v1/research-runs/${runId}`),
  getReport: (runId: string) => apiFetch<ReportResponse>(`/api/v1/research-runs/${runId}/report`),
  getEvents: (runId: string, afterSeq = 0) =>
    apiFetch<RunEventResponse[]>(`/api/v1/research-runs/${runId}/events?after_seq=${afterSeq}`),
  cancelRun: (runId: string) =>
    apiFetch<RunSummaryResponse>(`/api/v1/research-runs/${runId}/cancel`, {
      method: "POST",
    }),
  getStreamUrl: (runId: string, afterSeq = 0) =>
    `${getApiBaseUrl()}/api/v1/research-runs/${runId}/stream${
      afterSeq > 0 ? `?after_seq=${afterSeq}` : ""
    }`,
  getExportMarkdownUrl: (runId: string) =>
    `${getApiBaseUrl()}/api/v1/research-runs/${runId}/export.md`,
};

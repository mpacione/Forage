import { z } from "zod";
import {
  SignalDetailResponseSchema,
  SearchResponseSchema,
  RelatedSignalsResponseSchema,
  CreateSignalResponseSchema,
  StatusSummaryResponseSchema,
  ErrorResponseSchema,
} from "@/schemas/signals";
import type {
  SignalDetailResponse,
  SearchResponse,
  RelatedSignalsResponse,
  CreateSignalResponse,
  StatusSummaryResponse,
} from "@/schemas/signals";
import {
  ProjectSchema,
  CommunitySchema,
  CommunityDetailResponseSchema,
  DetectCommunitiesResponseSchema,
} from "@/schemas/projects";
import type { Project, Community, CommunityDetailResponse, DetectCommunitiesResponse } from "@/schemas/projects";
import { EntityDetailResponseSchema } from "@/schemas/entities";
import type { EntityDetailResponse } from "@/schemas/entities";

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly existingSignalId: string | null;

  constructor(options: {
    code: string;
    message: string;
    status: number;
    existingSignalId?: string | null;
  }) {
    super(options.message);
    this.name = "ApiError";
    this.code = options.code;
    this.status = options.status;
    this.existingSignalId = options.existingSignalId ?? null;
  }
}

const getBaseUrl = (): string => {
  const url = process.env.NEXT_PUBLIC_API_URL;
  if (!url) {
    throw new Error("NEXT_PUBLIC_API_URL environment variable is not set");
  }
  return url;
};

const handleResponse = async <T>(
  response: Response,
  schema: z.ZodType<T>
): Promise<T> => {
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const parsed = ErrorResponseSchema.safeParse(body);

    if (parsed.success) {
      throw new ApiError({
        code: parsed.data.error.code,
        message: parsed.data.error.message,
        status: response.status,
        existingSignalId: parsed.data.error.existing_signal_id,
      });
    }

    throw new ApiError({
      code: "UNKNOWN_ERROR",
      message: `Request failed with status ${response.status}`,
      status: response.status,
    });
  }

  const body: unknown = await response.json();
  return schema.parse(body);
};

const fetchApi = async <T>(
  path: string,
  schema: z.ZodType<T>,
  options?: RequestInit
): Promise<T> => {
  const url = `${getBaseUrl()}${path}`;

  let response: Response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new ApiError({
      code: "NETWORK_ERROR",
      message: "Network request failed",
      status: 0,
    });
  }

  return handleResponse(response, schema);
};

export const fetchSignal = (
  signalId: string
): Promise<SignalDetailResponse> => {
  return fetchApi(`/signals/${signalId}`, SignalDetailResponseSchema);
};

type SearchOptions = {
  query: string;
  limit?: number;
  offset?: number;
};

export const fetchSearch = (options: SearchOptions): Promise<SearchResponse> => {
  const { query, limit = 20, offset = 0 } = options;
  const params = new URLSearchParams({
    q: query,
    limit: String(limit),
    offset: String(offset),
  });
  return fetchApi(`/signals/search?${params}`, SearchResponseSchema);
};

type EntitySignalsOptions = {
  entityId: string;
  limit?: number;
  offset?: number;
};

export const fetchSignalsByEntity = (
  options: EntitySignalsOptions
): Promise<SearchResponse> => {
  const { entityId, limit = 20, offset = 0 } = options;
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return fetchApi(
    `/signals/by-entity/${entityId}?${params}`,
    SearchResponseSchema
  );
};

export const fetchRelatedSignals = (
  signalId: string
): Promise<RelatedSignalsResponse> => {
  return fetchApi(
    `/signals/${signalId}/related`,
    RelatedSignalsResponseSchema
  );
};

export const createSignal = (
  url: string
): Promise<CreateSignalResponse> => {
  return fetchApi(`/signals`, CreateSignalResponseSchema, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
};

export const fetchStatusSummary = (): Promise<StatusSummaryResponse> => {
  return fetchApi(`/signals/status-summary`, StatusSummaryResponseSchema);
};

export const fetchProjects = (): Promise<Project[]> => {
  return fetchApi(`/projects`, z.array(ProjectSchema));
};

export const fetchProject = (projectId: string): Promise<Project> => {
  return fetchApi(`/projects/${projectId}`, ProjectSchema);
};

type ProjectSignalsOptions = {
  projectId: string;
  limit?: number;
  offset?: number;
};

export const fetchProjectSignals = (
  options: ProjectSignalsOptions
): Promise<SearchResponse> => {
  const { projectId, limit = 30, offset = 0 } = options;
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return fetchApi(
    `/projects/${projectId}/signals?${params}`,
    SearchResponseSchema
  );
};

export const fetchCommunities = (projectId: string): Promise<Community[]> => {
  return fetchApi(
    `/projects/${projectId}/communities`,
    z.array(CommunitySchema)
  );
};

export const fetchCommunity = (
  communityId: string
): Promise<CommunityDetailResponse> => {
  return fetchApi(
    `/communities/${communityId}`,
    CommunityDetailResponseSchema
  );
};

type CommunitySignalsOptions = {
  communityId: string;
  limit?: number;
  offset?: number;
};

export const fetchCommunitySignals = (
  options: CommunitySignalsOptions
): Promise<SearchResponse> => {
  const { communityId, limit = 30, offset = 0 } = options;
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return fetchApi(
    `/communities/${communityId}/signals?${params}`,
    SearchResponseSchema
  );
};

export const fetchEntity = (
  entityId: string
): Promise<EntityDetailResponse> => {
  return fetchApi(`/entities/${entityId}`, EntityDetailResponseSchema);
};

const deleteApi = async (path: string): Promise<void> => {
  const url = `${getBaseUrl()}${path}`;

  let response: Response;
  try {
    response = await fetch(url, { method: "DELETE" });
  } catch {
    throw new ApiError({
      code: "NETWORK_ERROR",
      message: "Network request failed",
      status: 0,
    });
  }

  if (response.status === 204) {
    return;
  }

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const parsed = ErrorResponseSchema.safeParse(body);

    if (parsed.success) {
      throw new ApiError({
        code: parsed.data.error.code,
        message: parsed.data.error.message,
        status: response.status,
      });
    }

    throw new ApiError({
      code: "UNKNOWN_ERROR",
      message: `Request failed with status ${response.status}`,
      status: response.status,
    });
  }
};

export const deleteSignal = (signalId: string): Promise<void> => {
  return deleteApi(`/signals/${signalId}`);
};

export const deleteCommunity = (communityId: string): Promise<void> => {
  return deleteApi(`/communities/${communityId}`);
};

export const detectCommunities = (
  projectId: string
): Promise<DetectCommunitiesResponse> => {
  return fetchApi(
    `/projects/${projectId}/detect-communities`,
    DetectCommunitiesResponseSchema,
    {
      method: "POST",
    }
  );
};

import { useQuery } from "@tanstack/react-query";
import { fetchSignal, fetchSearch, fetchSignalsByEntity, fetchEntity } from "@/lib/api-client";

export const useSignal = (signalId: string | null) => {
  return useQuery({
    queryKey: ["signal", signalId],
    queryFn: () => fetchSignal(signalId!),
    enabled: signalId !== null,
  });
};

export const useSearch = (query: string, limit = 20, offset = 0) => {
  return useQuery({
    queryKey: ["search", query, limit, offset],
    queryFn: () => fetchSearch({ query, limit, offset }),
    enabled: query.length > 0,
  });
};

export const useSignalsByEntity = (
  entityId: string | null,
  limit = 20,
  offset = 0
) => {
  return useQuery({
    queryKey: ["signals-by-entity", entityId, limit, offset],
    queryFn: () => fetchSignalsByEntity({ entityId: entityId!, limit, offset }),
    enabled: entityId !== null,
  });
};

export const useEntity = (entityId: string | null) => {
  return useQuery({
    queryKey: ["entity", entityId],
    queryFn: () => fetchEntity(entityId!),
    enabled: entityId !== null,
  });
};

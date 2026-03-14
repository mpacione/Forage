import { useQuery, useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  fetchProjects,
  fetchProjectSignals,
  fetchCommunities,
  fetchCommunity,
  fetchCommunitySignals,
  deleteCommunity,
  detectCommunities,
} from "@/lib/api-client";
import type { SearchResponse } from "@/schemas/signals";

export const useProjects = () => {
  return useQuery({
    queryKey: ["projects"],
    queryFn: fetchProjects,
  });
};

export const useProjectSignals = (projectId: string | null) => {
  return useInfiniteQuery<SearchResponse>({
    queryKey: ["project-signals", projectId],
    queryFn: ({ pageParam }) =>
      fetchProjectSignals({ projectId: projectId!, offset: pageParam as number }),
    initialPageParam: 0,
    getNextPageParam: (lastPage) =>
      lastPage.offset + lastPage.limit < lastPage.total
        ? lastPage.offset + lastPage.limit
        : undefined,
    enabled: projectId !== null,
  });
};

export const useCommunities = (projectId: string | null) => {
  return useQuery({
    queryKey: ["communities", projectId],
    queryFn: () => fetchCommunities(projectId!),
    enabled: projectId !== null,
  });
};

export const useCommunity = (communityId: string | null) => {
  return useQuery({
    queryKey: ["community", communityId],
    queryFn: () => fetchCommunity(communityId!),
    enabled: communityId !== null,
  });
};

export const useDeleteCommunity = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: deleteCommunity,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["communities"] });
      queryClient.invalidateQueries({ queryKey: ["community"] });
    },
    onError: () => {
      toast.error("Failed to delete collection");
    },
  });
};

export const useDetectCommunities = (projectId: string) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => detectCommunities(projectId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["communities"] });
      queryClient.invalidateQueries({ queryKey: ["project-signals"] });
    },
  });
};

export const useCommunitySignals = (communityId: string | null) => {
  return useInfiniteQuery<SearchResponse>({
    queryKey: ["community-signals", communityId],
    queryFn: ({ pageParam }) =>
      fetchCommunitySignals({ communityId: communityId!, offset: pageParam as number }),
    initialPageParam: 0,
    getNextPageParam: (lastPage) =>
      lastPage.offset + lastPage.limit < lastPage.total
        ? lastPage.offset + lastPage.limit
        : undefined,
    enabled: communityId !== null,
  });
};

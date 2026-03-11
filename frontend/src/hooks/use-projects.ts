import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchProjects,
  fetchProjectSignals,
  fetchCommunities,
  fetchCommunity,
  fetchCommunitySignals,
  deleteCommunity,
} from "@/lib/api-client";

export const useProjects = () => {
  return useQuery({
    queryKey: ["projects"],
    queryFn: fetchProjects,
  });
};

export const useProjectSignals = (projectId: string | null) => {
  return useQuery({
    queryKey: ["project-signals", projectId],
    queryFn: () => fetchProjectSignals({ projectId: projectId! }),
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
  });
};

export const useCommunitySignals = (communityId: string | null) => {
  return useQuery({
    queryKey: ["community-signals", communityId],
    queryFn: () => fetchCommunitySignals({ communityId: communityId! }),
    enabled: communityId !== null,
  });
};

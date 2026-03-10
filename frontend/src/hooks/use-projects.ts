import { useQuery } from "@tanstack/react-query";
import {
  fetchProjects,
  fetchCommunities,
  fetchCommunity,
  fetchCommunitySignals,
} from "@/lib/api-client";

export const useProjects = () => {
  return useQuery({
    queryKey: ["projects"],
    queryFn: fetchProjects,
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

export const useCommunitySignals = (communityId: string | null) => {
  return useQuery({
    queryKey: ["community-signals", communityId],
    queryFn: () => fetchCommunitySignals({ communityId: communityId! }),
    enabled: communityId !== null,
  });
};

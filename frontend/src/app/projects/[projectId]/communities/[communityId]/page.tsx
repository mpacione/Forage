"use client";

import { useParams } from "next/navigation";
import { useProjects, useCommunity } from "@/hooks/use-projects";
import { SignalMasonry } from "@/components/signal-masonry";

export default function CommunityPage() {
  const params = useParams<{ projectId: string; communityId: string }>();
  const { data: projects } = useProjects();
  const { data: community } = useCommunity(params.communityId);

  const project = projects?.find((p) => p.id === params.projectId);
  const projectName = project?.name ?? "Loading...";
  const communityName = community?.name ?? "Loading...";

  return (
    <SignalMasonry
      projectId={params.projectId}
      projectName={projectName}
      communityId={params.communityId}
      communityName={communityName}
    />
  );
}

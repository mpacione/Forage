"use client";

import { useParams, useRouter } from "next/navigation";
import { useProjects } from "@/hooks/use-projects";
import { ProjectFeed } from "@/components/project-feed";

export default function ProjectPage() {
  const params = useParams<{ projectId: string }>();
  const router = useRouter();
  const { data: projects } = useProjects();

  const project = projects?.find((p) => p.id === params.projectId);
  const projectName = project?.name ?? "Loading...";

  const handleCommunityClick = (communityId: string) => {
    router.push(
      `/projects/${params.projectId}/communities/${communityId}`
    );
  };

  return (
    <ProjectFeed
      projectId={params.projectId}
      projectName={projectName}
      onCommunityClick={handleCommunityClick}
    />
  );
}

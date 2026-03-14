"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useProjects } from "@/hooks/use-projects";
import { ProjectFeed } from "@/components/project-feed";
import { UrlImportDrawer } from "@/components/url-import-drawer";

export default function ProjectPage() {
  const params = useParams<{ projectId: string }>();
  const router = useRouter();
  const { data: projects } = useProjects();
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const project = projects?.find((p) => p.id === params.projectId);
  const projectName = project?.name ?? "Loading...";

  const handleCommunityClick = (communityId: string) => {
    router.push(
      `/projects/${params.projectId}/communities/${communityId}`
    );
  };

  const handleProjectSelect = (projectId: string) => {
    router.push(`/projects/${projectId}`);
  };

  const handleSignalClick = (signalId: string) => {
    router.push(`/projects/${params.projectId}/signals/${signalId}`);
  };

  return (
    <>
      <ProjectFeed
        projectId={params.projectId}
        projectName={projectName}
        onCommunityClick={handleCommunityClick}
        onSignalClick={handleSignalClick}
        onProjectSelect={handleProjectSelect}
        onAddUrl={() => setIsDrawerOpen(true)}
      />
      <UrlImportDrawer
        isOpen={isDrawerOpen}
        onClose={() => setIsDrawerOpen(false)}
        projectId={params.projectId}
      />
    </>
  );
}

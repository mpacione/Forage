"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useProjects, useProjectSignals } from "@/hooks/use-projects";
import { ProjectFeed } from "@/components/project-feed";
import { SignalPanel } from "@/components/signal-panel";
import { UrlImportDrawer } from "@/components/url-import-drawer";

export default function ProjectPage() {
  const params = useParams<{ projectId: string }>();
  const router = useRouter();
  const { data: projects } = useProjects();
  const { data: signalsResponse } = useProjectSignals(params.projectId);
  const [selectedSignalId, setSelectedSignalId] = useState<string | null>(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const project = projects?.find((p) => p.id === params.projectId);
  const projectName = project?.name ?? "Loading...";
  const signalIds = signalsResponse?.pages.flatMap((p) => p.results).map((s) => s.signal_id) ?? [];

  const handleCommunityClick = (communityId: string) => {
    router.push(
      `/projects/${params.projectId}/communities/${communityId}`
    );
  };

  const handleProjectSelect = (projectId: string) => {
    router.push(`/projects/${projectId}`);
  };

  const handleEntityClick = (entityId: string) => {
    setSelectedSignalId(null);
    router.push(`/projects/${params.projectId}/entities/${entityId}`);
  };

  return (
    <>
      <ProjectFeed
        projectId={params.projectId}
        projectName={projectName}
        onCommunityClick={handleCommunityClick}
        onSignalClick={setSelectedSignalId}
        onProjectSelect={handleProjectSelect}
        onAddUrl={() => setIsDrawerOpen(true)}
      />
      <SignalPanel
        signalId={selectedSignalId}
        onClose={() => setSelectedSignalId(null)}
        onEntityClick={handleEntityClick}
        signalIds={signalIds}
        onNavigate={setSelectedSignalId}
      />
      <UrlImportDrawer
        isOpen={isDrawerOpen}
        onClose={() => setIsDrawerOpen(false)}
      />
    </>
  );
}

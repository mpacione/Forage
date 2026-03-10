"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useProjects } from "@/hooks/use-projects";
import { EntityPage } from "@/components/entity-page";
import { SignalPanel } from "@/components/signal-panel";
import { UrlImportDrawer } from "@/components/url-import-drawer";

export default function EntityRoutePage() {
  const params = useParams<{ projectId: string; entityId: string }>();
  const router = useRouter();
  const { data: projects } = useProjects();
  const [selectedSignalId, setSelectedSignalId] = useState<string | null>(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const project = projects?.find((p) => p.id === params.projectId);
  const projectName = project?.name ?? "Loading...";

  const handleEntityClick = (entityId: string) => {
    setSelectedSignalId(null);
    router.push(`/projects/${params.projectId}/entities/${entityId}`);
  };

  return (
    <>
      <EntityPage
        projectId={params.projectId}
        projectName={projectName}
        entityId={params.entityId}
        onEntityClick={handleEntityClick}
        onSignalClick={setSelectedSignalId}
        onAddUrl={() => setIsDrawerOpen(true)}
      />
      <SignalPanel
        signalId={selectedSignalId}
        onClose={() => setSelectedSignalId(null)}
        onEntityClick={handleEntityClick}
      />
      <UrlImportDrawer
        isOpen={isDrawerOpen}
        onClose={() => setIsDrawerOpen(false)}
      />
    </>
  );
}

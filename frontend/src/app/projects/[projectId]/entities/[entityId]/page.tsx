"use client";

import { useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useProjects } from "@/hooks/use-projects";
import { EntityPage } from "@/components/entity-page";
import { SignalPanel } from "@/components/signal-panel";
import { UrlImportDrawer } from "@/components/url-import-drawer";

export default function EntityRoutePage() {
  const params = useParams<{ projectId: string; entityId: string }>();
  const searchParams = useSearchParams();
  const router = useRouter();
  const { data: projects } = useProjects();
  const [selectedSignalId, setSelectedSignalId] = useState<string | null>(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const project = projects?.find((p) => p.id === params.projectId);
  const projectName = project?.name ?? "Loading...";

  const communityId = searchParams.get("communityId");
  const communityName = searchParams.get("communityName");
  const communityHref = communityId
    ? `/projects/${params.projectId}/communities/${communityId}`
    : undefined;

  const handleEntityClick = (entityId: string) => {
    setSelectedSignalId(null);
    const entityUrl = `/projects/${params.projectId}/entities/${entityId}`;
    const preservedParams = communityId && communityName
      ? `?${new URLSearchParams({ communityId, communityName }).toString()}`
      : "";
    router.push(`${entityUrl}${preservedParams}`);
  };

  return (
    <>
      <EntityPage
        projectId={params.projectId}
        projectName={projectName}
        entityId={params.entityId}
        communityName={communityName ?? undefined}
        communityHref={communityHref}
        onEntityClick={handleEntityClick}
        onSignalClick={setSelectedSignalId}
        onAddUrl={() => setIsDrawerOpen(true)}
        onBack={() => router.back()}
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

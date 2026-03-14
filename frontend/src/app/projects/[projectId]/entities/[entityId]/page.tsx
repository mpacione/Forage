"use client";

import { useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useProjects } from "@/hooks/use-projects";
import { EntityPage } from "@/components/entity-page";
import { UrlImportDrawer } from "@/components/url-import-drawer";

export default function EntityRoutePage() {
  const params = useParams<{ projectId: string; entityId: string }>();
  const searchParams = useSearchParams();
  const router = useRouter();
  const { data: projects } = useProjects();
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const project = projects?.find((p) => p.id === params.projectId);
  const projectName = project?.name ?? "Loading...";

  const communityId = searchParams.get("communityId");
  const communityName = searchParams.get("communityName");
  const communityHref = communityId
    ? `/projects/${params.projectId}/communities/${communityId}`
    : undefined;

  const buildSearchParams = () => {
    if (!communityId || !communityName) return "";
    return `?${new URLSearchParams({ communityId, communityName }).toString()}`;
  };

  const handleEntityClick = (entityId: string) => {
    const entityUrl = `/projects/${params.projectId}/entities/${entityId}`;
    router.push(`${entityUrl}${buildSearchParams()}`);
  };

  const handleSignalClick = (signalId: string) => {
    const signalUrl = `/projects/${params.projectId}/signals/${signalId}`;
    router.push(`${signalUrl}${buildSearchParams()}`);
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
        onSignalClick={handleSignalClick}
        onAddUrl={() => setIsDrawerOpen(true)}
        onBack={() => router.back()}
      />
      <UrlImportDrawer
        isOpen={isDrawerOpen}
        onClose={() => setIsDrawerOpen(false)}
        projectId={params.projectId}
      />
    </>
  );
}

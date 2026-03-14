"use client";

import { useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useProjects } from "@/hooks/use-projects";
import { SignalPage } from "@/components/signal-page";
import { UrlImportDrawer } from "@/components/url-import-drawer";

export default function SignalRoutePage() {
  const params = useParams<{ projectId: string; signalId: string }>();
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

  const handleRelatedSignalClick = (signalId: string) => {
    const signalUrl = `/projects/${params.projectId}/signals/${signalId}`;
    router.push(`${signalUrl}${buildSearchParams()}`);
  };

  return (
    <>
      <SignalPage
        projectId={params.projectId}
        projectName={projectName}
        signalId={params.signalId}
        communityName={communityName ?? undefined}
        communityHref={communityHref}
        onEntityClick={handleEntityClick}
        onRelatedSignalClick={handleRelatedSignalClick}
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

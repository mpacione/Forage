"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useProjects, useCommunity, useCommunitySignals } from "@/hooks/use-projects";
import { SignalMasonry } from "@/components/signal-masonry";
import { SignalPanel } from "@/components/signal-panel";
import { UrlImportDrawer } from "@/components/url-import-drawer";

export default function CommunityPage() {
  const params = useParams<{ projectId: string; communityId: string }>();
  const router = useRouter();
  const { data: projects } = useProjects();
  const { data: community } = useCommunity(params.communityId);
  const { data: signalsResponse } = useCommunitySignals(params.communityId);
  const [selectedSignalId, setSelectedSignalId] = useState<string | null>(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const project = projects?.find((p) => p.id === params.projectId);
  const projectName = project?.name ?? "Loading...";
  const communityName = community?.name ?? "Loading...";
  const signalIds = signalsResponse?.results.map((s) => s.signal_id) ?? [];

  const handleEntityClick = (entityId: string) => {
    setSelectedSignalId(null);
    router.push(`/projects/${params.projectId}/entities/${entityId}`);
  };

  return (
    <>
      <SignalMasonry
        projectId={params.projectId}
        projectName={projectName}
        communityId={params.communityId}
        communityName={communityName}
        onSignalClick={setSelectedSignalId}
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

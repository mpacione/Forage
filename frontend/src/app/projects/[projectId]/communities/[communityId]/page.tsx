"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useProjects, useCommunity } from "@/hooks/use-projects";
import { CommunityPage } from "@/components/community-page";
import { UrlImportDrawer } from "@/components/url-import-drawer";

export default function CommunityRoutePage() {
  const params = useParams<{ projectId: string; communityId: string }>();
  const router = useRouter();
  const { data: projects } = useProjects();
  const { data: community } = useCommunity(params.communityId);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const project = projects?.find((p) => p.id === params.projectId);
  const projectName = project?.name ?? "Loading...";
  const communityName = community?.name ?? "Loading...";

  const handleSignalClick = (signalId: string) => {
    const communityParams = new URLSearchParams({
      communityId: params.communityId,
      communityName,
    });
    router.push(
      `/projects/${params.projectId}/signals/${signalId}?${communityParams.toString()}`
    );
  };

  const handleSubCommunityClick = (subCommunityId: string) => {
    router.push(
      `/projects/${params.projectId}/communities/${subCommunityId}`
    );
  };

  return (
    <>
      <CommunityPage
        projectId={params.projectId}
        projectName={projectName}
        communityId={params.communityId}
        onSignalClick={handleSignalClick}
        onSubCommunityClick={handleSubCommunityClick}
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

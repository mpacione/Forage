"use client";

import { useParams, useRouter } from "next/navigation";
import { useProjects } from "@/hooks/use-projects";
import { EntityPage } from "@/components/entity-page";

export default function EntityRoutePage() {
  const params = useParams<{ projectId: string; entityId: string }>();
  const router = useRouter();
  const { data: projects } = useProjects();

  const project = projects?.find((p) => p.id === params.projectId);
  const projectName = project?.name ?? "Loading...";

  const handleEntityClick = (entityId: string) => {
    router.push(`/projects/${params.projectId}/entities/${entityId}`);
  };

  return (
    <EntityPage
      projectId={params.projectId}
      projectName={projectName}
      entityId={params.entityId}
      onEntityClick={handleEntityClick}
    />
  );
}

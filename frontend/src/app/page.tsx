"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useProjects } from "@/hooks/use-projects";

export default function Home() {
  const router = useRouter();
  const { data: projects, isLoading, isError } = useProjects();

  useEffect(() => {
    if (!isLoading && projects && projects.length > 0) {
      router.replace(`/projects/${projects[0].id}`);
    }
  }, [isLoading, projects, router]);

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-muted-foreground">Loading...</p>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-muted-foreground">
          Failed to load projects. Please try again.
        </p>
      </div>
    );
  }

  if (!projects || projects.length === 0) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-muted-foreground">
          No projects yet. Create one to get started.
        </p>
      </div>
    );
  }

  return null;
}

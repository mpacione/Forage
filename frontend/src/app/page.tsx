"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useProjects } from "@/hooks/use-projects";

export default function Home() {
  const router = useRouter();
  const { data: projects, isLoading } = useProjects();

  useEffect(() => {
    if (!isLoading && projects && projects.length > 0) {
      router.replace(`/projects/${projects[0].id}`);
    }
  }, [isLoading, projects, router]);

  return (
    <div className="flex min-h-screen items-center justify-center">
      <p className="text-muted-foreground">Loading...</p>
    </div>
  );
}

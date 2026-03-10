"use client";

import { useState } from "react";
import { useCommunities, useProjects } from "@/hooks/use-projects";
import { TopBar } from "./top-bar";
import { MasonryGrid } from "./masonry-grid";
import { CommunityCard } from "./community-card";
import { CommunityCardSkeleton } from "./skeletons";

type ProjectFeedProps = {
  projectId: string;
  projectName: string;
  onCommunityClick?: (communityId: string) => void;
  onProjectSelect?: (projectId: string) => void;
  onSearchChange?: (value: string) => void;
  onAddUrl?: () => void;
};

export const ProjectFeed = ({
  projectId,
  projectName,
  onCommunityClick,
  onProjectSelect,
  onSearchChange,
  onAddUrl,
}: ProjectFeedProps) => {
  const [searchQuery, setSearchQuery] = useState("");
  const [sortBy, setSortBy] = useState("signals");
  const { data: projects } = useProjects();
  const { data: communities, isLoading } = useCommunities(projectId);

  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
    onSearchChange?.(value);
  };

  const filteredCommunities = communities
    ?.filter((c) =>
      searchQuery.length === 0
        ? true
        : c.name.toLowerCase().includes(searchQuery.toLowerCase())
    )
    .sort((a, b) =>
      sortBy === "name"
        ? a.name.localeCompare(b.name)
        : b.signal_count - a.signal_count
    );

  const isEmpty = !isLoading && filteredCommunities?.length === 0;

  return (
    <div className="min-h-screen">
      <TopBar
        variant="project-feed"
        projectName={projectName}
        onSearchChange={handleSearchChange}
        onAddUrl={onAddUrl}
        sortOptions={[
          { value: "signals", label: "Signal count" },
          { value: "name", label: "Name (A-Z)" },
        ]}
        onSortChange={setSortBy}
        projects={projects}
        onProjectSelect={onProjectSelect}
      />

      <main className="p-4">
        {isLoading && (
          <MasonryGrid>
            {Array.from({ length: 6 }, (_, i) => (
              <CommunityCardSkeleton key={i} />
            ))}
          </MasonryGrid>
        )}

        {isEmpty && (
          <p className="py-12 text-center text-muted-foreground">
            No communities detected yet. Communities will appear as signals are
            processed and clustered.
          </p>
        )}

        {filteredCommunities && filteredCommunities.length > 0 && (
          <MasonryGrid>
            {filteredCommunities.map((community) => (
              <CommunityCard
                key={community.id}
                community={community}
                onClick={() => onCommunityClick?.(community.id)}
              />
            ))}
          </MasonryGrid>
        )}
      </main>
    </div>
  );
};

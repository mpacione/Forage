"use client";

import { useState } from "react";
import { useCommunities, useProjects } from "@/hooks/use-projects";
import { useSearch } from "@/hooks/use-signals";
import { TopBar } from "./top-bar";
import { MasonryGrid } from "./masonry-grid";
import { CommunityCard } from "./community-card";
import { SignalCard } from "./signal-card";
import { CommunityCardSkeleton } from "./skeletons";

type ProjectFeedProps = {
  projectId: string;
  projectName: string;
  onCommunityClick?: (communityId: string) => void;
  onSignalClick?: (signalId: string) => void;
  onProjectSelect?: (projectId: string) => void;
  onSearchChange?: (value: string) => void;
  onAddUrl?: () => void;
};

export const ProjectFeed = ({
  projectId,
  projectName,
  onCommunityClick,
  onSignalClick,
  onProjectSelect,
  onSearchChange,
  onAddUrl,
}: ProjectFeedProps) => {
  const [searchQuery, setSearchQuery] = useState("");
  const [sortBy, setSortBy] = useState("signals");
  const { data: projects } = useProjects();
  const { data: communities, isLoading } = useCommunities(projectId);
  const { data: searchResults } = useSearch(searchQuery);

  const isSearchActive = searchQuery.length > 0;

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

  const matchingSignals = searchResults?.results ?? [];
  const matchingCommunities = isSearchActive
    ? (communities ?? []).filter((c) =>
        c.name.toLowerCase().includes(searchQuery.toLowerCase())
      )
    : [];

  const searchResultsEmpty =
    isSearchActive &&
    matchingSignals.length === 0 &&
    matchingCommunities.length === 0;

  const handleBack = () => {
    setSearchQuery("");
    onSearchChange?.("");
  };

  const renderTopBar = () => {
    if (isSearchActive) {
      return (
        <TopBar
          variant="search-results"
          projectName={projectName}
          searchValue={searchQuery}
          onSearchChange={handleSearchChange}
          onAddUrl={onAddUrl}
          onBack={handleBack}
        />
      );
    }

    return (
      <TopBar
        variant="project-feed"
        projectName={projectName}
        searchValue={searchQuery}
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
    );
  };

  return (
    <div className="min-h-screen">
      {renderTopBar()}

      <main className="p-4">
        {isSearchActive ? (
          <>
            {searchResultsEmpty && (
              <p className="py-12 text-center text-muted-foreground">
                No results found for &ldquo;{searchQuery}&rdquo;
              </p>
            )}

            {(matchingCommunities.length > 0 || matchingSignals.length > 0) && (
              <MasonryGrid>
                {matchingCommunities.map((community) => (
                  <CommunityCard
                    key={community.id}
                    community={community}
                    onClick={() => onCommunityClick?.(community.id)}
                  />
                ))}
                {matchingSignals.map((signal) => (
                  <SignalCard
                    key={signal.signal_id}
                    signal={signal}
                    onClick={() => onSignalClick?.(signal.signal_id)}
                  />
                ))}
              </MasonryGrid>
            )}
          </>
        ) : (
          <>
            {isLoading && (
              <MasonryGrid>
                {Array.from({ length: 6 }, (_, i) => (
                  <CommunityCardSkeleton key={i} />
                ))}
              </MasonryGrid>
            )}

            {isEmpty && (
              <p className="py-12 text-center text-muted-foreground">
                No communities detected yet. Communities will appear as signals
                are processed and clustered.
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
          </>
        )}
      </main>
    </div>
  );
};

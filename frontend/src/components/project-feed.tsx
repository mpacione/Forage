"use client";

import { useState } from "react";
import { useCommunities, useProjectSignals, useProjects, useDeleteCommunity, useDetectCommunities } from "@/hooks/use-projects";
import { useSearch, useDeleteSignal } from "@/hooks/use-signals";
import { Button } from "@/components/ui/button";
import { TopBar } from "./top-bar";
import { MasonryGrid } from "./masonry-grid";
import { CommunityCard } from "./community-card";
import { SignalCard } from "./signal-card";
import { CommunityCardSkeleton } from "./skeletons";
import { ConfirmDeleteDialog } from "./confirm-delete-dialog";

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
  const [deleteTarget, setDeleteTarget] = useState<{
    type: "signal" | "community";
    id: string;
    name: string;
  } | null>(null);
  const { data: projects } = useProjects();
  const { data: communities, isLoading: communitiesLoading } = useCommunities(projectId);
  const {
    data: projectSignals,
    isLoading: signalsLoading,
    hasNextPage,
    fetchNextPage,
    isFetchingNextPage,
  } = useProjectSignals(projectId);
  const { data: searchResults } = useSearch(searchQuery);
  const deleteSignalMutation = useDeleteSignal();
  const deleteCommunityMutation = useDeleteCommunity();
  const detectCommunitiesMutation = useDetectCommunities(projectId);

  const isLoading = communitiesLoading || signalsLoading;

  const handleDeleteConfirm = () => {
    if (!deleteTarget) return;
    if (deleteTarget.type === "signal") {
      deleteSignalMutation.mutate(deleteTarget.id);
    } else {
      deleteCommunityMutation.mutate(deleteTarget.id);
    }
    setDeleteTarget(null);
  };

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

  const feedSignals = projectSignals?.pages.flatMap((p) => p.results) ?? [];
  const isEmpty = !isLoading && filteredCommunities?.length === 0 && feedSignals.length === 0;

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
        onDetectCommunities={() => detectCommunitiesMutation.mutate()}
        isDetecting={detectCommunitiesMutation.isPending}
      />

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
                    onDelete={(id) => setDeleteTarget({ type: "community", id, name: community.name })}
                  />
                ))}
                {matchingSignals.map((signal) => (
                  <SignalCard
                    key={signal.signal_id}
                    signal={signal}
                    onClick={() => onSignalClick?.(signal.signal_id)}
                    onDelete={(id) => setDeleteTarget({ type: "signal", id, name: signal.title })}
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
                No signals yet. Signals will appear here as they&apos;re processed.
              </p>
            )}

            {(!isEmpty && !isLoading) && (
              <>
                <MasonryGrid>
                  {(filteredCommunities ?? []).map((community) => (
                    <CommunityCard
                      key={community.id}
                      community={community}
                      onClick={() => onCommunityClick?.(community.id)}
                      onDelete={(id) => setDeleteTarget({ type: "community", id, name: community.name })}
                    />
                  ))}
                  {feedSignals.map((signal) => (
                    <SignalCard
                      key={signal.signal_id}
                      signal={signal}
                      onClick={() => onSignalClick?.(signal.signal_id)}
                      onDelete={(id) => setDeleteTarget({ type: "signal", id, name: signal.title })}
                    />
                  ))}
                </MasonryGrid>

                {hasNextPage && (
                  <div className="flex justify-center py-6">
                    <Button
                      variant="outline"
                      onClick={() => fetchNextPage()}
                      disabled={isFetchingNextPage}
                    >
                      {isFetchingNextPage ? "Loading..." : "Load more"}
                    </Button>
                  </div>
                )}
              </>
            )}
          </>
        )}
      </main>

      <ConfirmDeleteDialog
        open={deleteTarget !== null}
        onConfirm={handleDeleteConfirm}
        onCancel={() => setDeleteTarget(null)}
        title={`Delete ${deleteTarget?.type === "community" ? "collection" : "signal"}?`}
        description="This action cannot be undone."
      />
    </div>
  );
};

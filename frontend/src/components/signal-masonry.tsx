"use client";

import { useState } from "react";
import { FolderOpen, Layers } from "lucide-react";
import { useCommunitySignals } from "@/hooks/use-projects";
import { useDeleteSignal } from "@/hooks/use-signals";
import { Button } from "@/components/ui/button";
import { TopBar } from "./top-bar";
import { MasonryGrid } from "./masonry-grid";
import { SignalCard } from "./signal-card";
import { SignalCardSkeleton } from "./skeletons";
import { ConfirmDeleteDialog } from "./confirm-delete-dialog";

type SignalMasonryProps = {
  projectId: string;
  projectName: string;
  communityId: string;
  communityName: string;
  onSignalClick?: (signalId: string) => void;
  onAddUrl?: () => void;
};

export const SignalMasonry = ({
  projectId,
  projectName,
  communityId,
  communityName,
  onSignalClick,
  onAddUrl,
}: SignalMasonryProps) => {
  const [searchQuery, setSearchQuery] = useState("");
  const [sortBy, setSortBy] = useState("newest");
  const [deleteTarget, setDeleteTarget] = useState<{
    id: string;
    name: string;
  } | null>(null);
  const {
    data: signalsResponse,
    isLoading,
    hasNextPage,
    fetchNextPage,
    isFetchingNextPage,
  } = useCommunitySignals(communityId);
  const deleteSignalMutation = useDeleteSignal();

  const handleDeleteConfirm = () => {
    if (!deleteTarget) return;
    deleteSignalMutation.mutate(deleteTarget.id);
    setDeleteTarget(null);
  };

  const allSignals = signalsResponse?.pages.flatMap((p) => p.results) ?? [];
  const signals = [...allSignals]
    .filter(
      (s) =>
        searchQuery.length === 0 ||
        s.title.toLowerCase().includes(searchQuery.toLowerCase())
    )
    .sort((a, b) => {
      const dateA = a.date ?? "";
      const dateB = b.date ?? "";
      return sortBy === "oldest"
        ? dateA.localeCompare(dateB)
        : dateB.localeCompare(dateA);
    });
  const isEmpty = !isLoading && allSignals.length === 0;

  return (
    <div className="min-h-screen">
      <TopBar
        variant="breadcrumb"
        breadcrumbs={[
          { label: projectName, href: `/projects/${projectId}`, icon: FolderOpen },
          { label: communityName, icon: Layers },
        ]}
        onSearchChange={setSearchQuery}
        onAddUrl={onAddUrl}
        sortOptions={[
          { value: "newest", label: "Newest first" },
          { value: "oldest", label: "Oldest first" },
        ]}
        onSortChange={setSortBy}
      />

      <main className="p-4">
        {isLoading && (
          <MasonryGrid>
            {Array.from({ length: 8 }, (_, i) => (
              <SignalCardSkeleton key={i} />
            ))}
          </MasonryGrid>
        )}

        {isEmpty && (
          <p className="py-12 text-center text-muted-foreground">
            No signals yet. Signals will appear here as they&apos;re processed.
          </p>
        )}

        {signals.length > 0 && (
          <>
            <MasonryGrid>
              {signals.map((signal) => (
                <SignalCard
                  key={signal.signal_id}
                  signal={signal}
                  onClick={() => onSignalClick?.(signal.signal_id)}
                  onDelete={(id) => setDeleteTarget({ id, name: signal.title })}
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
      </main>

      <ConfirmDeleteDialog
        open={deleteTarget !== null}
        onConfirm={handleDeleteConfirm}
        onCancel={() => setDeleteTarget(null)}
        title="Delete signal?"
        description="This action cannot be undone."
      />
    </div>
  );
};

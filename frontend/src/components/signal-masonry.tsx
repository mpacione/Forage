"use client";

import { useState } from "react";
import { useCommunitySignals } from "@/hooks/use-projects";
import { TopBar } from "./top-bar";
import { MasonryGrid } from "./masonry-grid";
import { SignalCard } from "./signal-card";
import { SignalCardSkeleton } from "./skeletons";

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
  const [_searchQuery, setSearchQuery] = useState("");
  const { data: signalsResponse, isLoading } =
    useCommunitySignals(communityId);

  const signals = signalsResponse?.results ?? [];
  const isEmpty = !isLoading && signals.length === 0;

  return (
    <div className="min-h-screen">
      <TopBar
        variant="breadcrumb"
        breadcrumbs={[
          { label: projectName, href: `/projects/${projectId}` },
          { label: communityName },
        ]}
        onSearchChange={setSearchQuery}
        onAddUrl={onAddUrl}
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
          <MasonryGrid>
            {signals.map((signal) => (
              <SignalCard
                key={signal.signal_id}
                signal={signal}
                onClick={() => onSignalClick?.(signal.signal_id)}
              />
            ))}
          </MasonryGrid>
        )}
      </main>
    </div>
  );
};

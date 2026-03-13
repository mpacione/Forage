"use client";

import { ArrowLeft, FolderOpen, Layers, TrendingUp, TrendingDown, Minus } from "lucide-react";
import { useCommunity, useCommunitySignals } from "@/hooks/use-projects";
import { Button } from "@/components/ui/button";
import { TopBar } from "./top-bar";
import { MasonryGrid } from "./masonry-grid";
import { SignalCard } from "./signal-card";
import { CommunityCard } from "./community-card";
import { CommunityPageSkeleton } from "./skeletons";

type CommunityPageProps = {
  projectId: string;
  projectName: string;
  communityId: string;
  onSignalClick?: (signalId: string) => void;
  onSubCommunityClick?: (communityId: string) => void;
  onAddUrl?: () => void;
  onBack?: () => void;
};

const CHART_COLORS = [
  "var(--chart-1)",
  "var(--chart-2)",
  "var(--chart-3)",
  "var(--chart-4)",
  "var(--chart-5)",
];

const formatTemporalDate = (dateString: string): string => {
  const date = new Date(dateString);
  return date.toLocaleDateString("en-US", { month: "short", year: "numeric" });
};

const formatScore = (score: number): string =>
  `${Math.round(score * 100)}%`;

const TREND_CONFIG: Record<string, { icon: typeof TrendingUp; className: string }> = {
  increasing: { icon: TrendingUp, className: "text-green-600" },
  decreasing: { icon: TrendingDown, className: "text-red-500" },
  stable: { icon: Minus, className: "text-muted-foreground" },
};

export const CommunityPage = ({
  projectId,
  projectName,
  communityId,
  onSignalClick,
  onSubCommunityClick,
  onAddUrl,
  onBack,
}: CommunityPageProps) => {
  const { data: community } = useCommunity(communityId);
  const {
    data: signalsResponse,
    hasNextPage,
    fetchNextPage,
    isFetchingNextPage,
  } = useCommunitySignals(communityId);

  const allSignals = signalsResponse?.pages.flatMap((p) => p.results) ?? [];
  const subCommunities = community?.sub_communities ?? [];
  const hasScores =
    community?.modularity_score !== null &&
    community?.cohesion_score !== null &&
    community?.stability_score !== null;

  return (
    <div className="min-h-screen">
      <TopBar
        variant="breadcrumb"
        breadcrumbs={[
          { label: projectName, href: `/projects/${projectId}`, icon: FolderOpen },
          { label: community?.name ?? "Loading...", icon: Layers },
        ]}
        onAddUrl={onAddUrl}
      />

      <main className="p-4">
        {!community && <CommunityPageSkeleton />}

        {community && (
          <>
            <div className="mb-8">
              <div className="flex items-center gap-3">
                {onBack && (
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label="Go back"
                    onClick={onBack}
                  >
                    <ArrowLeft className="h-5 w-5" />
                  </Button>
                )}
                <h1 className="text-2xl min-[2560px]:text-3xl font-bold">{community.name}</h1>
              </div>
              <p className="mt-1 text-sm min-[2560px]:text-base text-muted-foreground">
                {community.signal_count} signals · {community.entity_count} entities
                {community.temporal_span_start && community.temporal_span_end && (
                  <> · {formatTemporalDate(community.temporal_span_start)} – {formatTemporalDate(community.temporal_span_end)}</>
                )}
              </p>
            </div>

            <div className="flex flex-col gap-8 lg:flex-row">
              <div data-testid="community-content-left" className="min-w-0 flex-[3]">
                {community.hero_image && (
                  <div className="relative mb-6 max-h-72 w-full overflow-hidden rounded-lg">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={community.hero_image}
                      alt=""
                      className="h-full w-full object-cover"
                    />
                  </div>
                )}

                {community.description && (
                  <p className="mb-6 text-sm min-[2560px]:text-base leading-relaxed">
                    {community.description}
                  </p>
                )}

                {community.findings.length > 0 && (
                  <div className="mb-6">
                    <h3 className="mb-2 text-xs min-[2560px]:text-sm font-medium uppercase tracking-wider text-muted-foreground">
                      Findings
                    </h3>
                    <div className="flex flex-col gap-3">
                      {community.findings.map((finding, index) => (
                        <div
                          key={finding}
                          className="rounded-lg bg-muted p-3"
                          style={{ borderLeft: `4px solid ${CHART_COLORS[index % CHART_COLORS.length]}` }}
                        >
                          <p className="text-sm min-[2560px]:text-base leading-relaxed">{finding}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {community.dominant_topics.length > 0 && (
                  <div className="mb-6 flex flex-wrap gap-2">
                    {community.dominant_topics.map((topic) => (
                      <span
                        key={topic}
                        className="rounded-full bg-muted px-2.5 py-0.5 text-xs min-[2560px]:text-sm font-medium text-muted-foreground"
                      >
                        {topic}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div data-testid="community-content-right" className="min-w-0 flex-[2]">
                {hasScores && (
                  <div className="mb-6">
                    <h3 className="mb-3 text-xs min-[2560px]:text-sm font-medium uppercase tracking-wider text-muted-foreground">
                      Community Health
                    </h3>
                    <div className="flex flex-col gap-3">
                      {[
                        { label: "Cohesion", score: community.cohesion_score! },
                        { label: "Modularity", score: community.modularity_score! },
                        { label: "Stability", score: community.stability_score! },
                      ].map(({ label, score }) => (
                        <div key={label}>
                          <div className="mb-1 flex items-center justify-between text-xs min-[2560px]:text-sm text-muted-foreground">
                            <span>{label}</span>
                            <span>{formatScore(score)}</span>
                          </div>
                          <div className="h-2 w-full rounded-full bg-muted">
                            <div
                              className="h-2 rounded-full bg-primary"
                              style={{ width: `${score * 100}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {community.activity_trend && (
                  <div className="mb-6">
                    <h3 className="mb-2 text-xs min-[2560px]:text-sm font-medium uppercase tracking-wider text-muted-foreground">
                      Activity
                    </h3>
                    {(() => {
                      const config = TREND_CONFIG[community.activity_trend!] ?? TREND_CONFIG.stable;
                      const TrendIcon = config.icon;
                      return (
                        <div className={`flex items-center gap-1.5 text-sm min-[2560px]:text-base ${config.className}`}>
                          <TrendIcon className="h-4 w-4" />
                          <span className="capitalize">{community.activity_trend}</span>
                        </div>
                      );
                    })()}
                  </div>
                )}

                {community.rank !== null && (
                  <div className="mb-6">
                    <h3 className="mb-2 text-xs min-[2560px]:text-sm font-medium uppercase tracking-wider text-muted-foreground">
                      Relevance
                    </h3>
                    <span className="rounded-full bg-primary px-2.5 py-0.5 text-xs min-[2560px]:text-sm font-medium text-primary-foreground">
                      {formatScore(community.rank)}
                    </span>
                    {community.rank_explanation && (
                      <p className="mt-1.5 text-xs min-[2560px]:text-sm text-muted-foreground">
                        {community.rank_explanation}
                      </p>
                    )}
                  </div>
                )}

                {community.dominant_entity_types.length > 0 && (
                  <div className="mb-6">
                    <h3 className="mb-2 text-xs min-[2560px]:text-sm font-medium uppercase tracking-wider text-muted-foreground">
                      Entity Types
                    </h3>
                    <div className="flex flex-wrap gap-2">
                      {community.dominant_entity_types.map((type) => (
                        <span
                          key={type}
                          className="rounded-full bg-muted px-2.5 py-0.5 text-xs min-[2560px]:text-sm font-medium text-muted-foreground"
                        >
                          {type}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {community.dominant_relationship_types.length > 0 && (
                  <div className="mb-6">
                    <h3 className="mb-2 text-xs min-[2560px]:text-sm font-medium uppercase tracking-wider text-muted-foreground">
                      Relationship Types
                    </h3>
                    <div className="flex flex-wrap gap-2">
                      {community.dominant_relationship_types.map((type) => (
                        <span
                          key={type}
                          className="rounded-md bg-muted px-1.5 py-0.5 text-xs min-[2560px]:text-sm font-medium text-muted-foreground"
                        >
                          {type}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {community.source_domains.length > 0 && (
                  <div className="mb-6">
                    <h3 className="mb-2 text-xs min-[2560px]:text-sm font-medium uppercase tracking-wider text-muted-foreground">
                      Sources ({community.source_diversity})
                    </h3>
                    <div className="flex flex-col gap-1">
                      {community.source_domains.map((domain) => (
                        <span key={domain} className="text-xs min-[2560px]:text-sm text-muted-foreground">
                          {domain}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {subCommunities.length > 0 && (
              <div className="mt-12">
                <h2 className="mb-4 text-lg min-[2560px]:text-xl font-bold">Sub-Communities</h2>
                <MasonryGrid>
                  {subCommunities.map((sub) => (
                    <CommunityCard
                      key={sub.id}
                      community={sub}
                      onClick={() => onSubCommunityClick?.(sub.id)}
                    />
                  ))}
                </MasonryGrid>
              </div>
            )}

            {allSignals.length > 0 && (
              <div className="mt-12">
                <h2 className="mb-4 text-lg min-[2560px]:text-xl font-bold">Signals</h2>
                <MasonryGrid>
                  {allSignals.map((signal) => (
                    <SignalCard
                      key={signal.signal_id}
                      signal={signal}
                      onClick={() => onSignalClick?.(signal.signal_id)}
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
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
};

"use client";

import { useMemo } from "react";
import { ArrowLeft, FileText, FolderOpen, Layers } from "lucide-react";
import { useQueries } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { useSignal, useRelatedSignals } from "@/hooks/use-signals";
import { fetchEntity } from "@/lib/api-client";
import { TopBar } from "./top-bar";
import { MasonryGrid } from "./masonry-grid";
import { EntityChip } from "./entity-chip";
import { SignalCard } from "./signal-card";
import { SignalPageSkeleton } from "./skeletons";
import type { Entity, ConnectedEntityGroup } from "@/schemas";

type SignalPageProps = {
  projectId: string;
  projectName: string;
  signalId: string;
  communityName?: string;
  communityHref?: string;
  onEntityClick?: (entityId: string) => void;
  onRelatedSignalClick?: (signalId: string) => void;
  onAddUrl?: () => void;
  onBack?: () => void;
};

type RelationshipGroup = {
  relationshipType: string;
  targets: Entity[];
};

type EntityRelationships = {
  entity: Entity;
  groups: RelationshipGroup[];
};

const formatDate = (dateString: string): string => {
  const date = new Date(dateString + "T00:00:00");
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
};

export const SignalPage = ({
  projectId,
  projectName,
  signalId,
  communityName,
  communityHref,
  onEntityClick,
  onRelatedSignalClick,
  onAddUrl,
  onBack,
}: SignalPageProps) => {
  const { data: signal } = useSignal(signalId);
  const { data: relatedSignalsResponse } = useRelatedSignals(signalId);

  const entityIds = [...new Set(signal?.entity_ids ?? [])];

  const entityQueries = useQueries({
    queries: entityIds.map((id) => ({
      queryKey: ["entity", id],
      queryFn: () => fetchEntity(id),
      enabled: entityIds.length > 0,
    })),
  });

  const entities: Entity[] = entityQueries
    .filter((q) => q.data !== undefined)
    .map((q) => q.data.entity);

  const entityIdSet = useMemo(() => new Set(entityIds), [entityIds]);

  const groupedRelationships: EntityRelationships[] = useMemo(() => {
    const seenPairs = new Set<string>();
    const entityGroupMap = new Map<string, { entity: Entity; groupMap: Map<string, Entity[]> }>();

    entityQueries.forEach((q) => {
      if (!q.data) {
        return;
      }

      const sourceEntity = q.data.entity;
      const connectedGroups: ConnectedEntityGroup[] =
        q.data.connected_entities ?? [];

      connectedGroups.forEach((group) => {
        group.entities.forEach((connectedEntity) => {
          if (!connectedEntity.id || !entityIdSet.has(connectedEntity.id)) {
            return;
          }

          if (!sourceEntity.id) {
            return;
          }

          const pairKey = [sourceEntity.id, connectedEntity.id].sort().join(":") + ":" + group.relationship_type;
          if (seenPairs.has(pairKey)) {
            return;
          }
          seenPairs.add(pairKey);

          const existing = entityGroupMap.get(sourceEntity.id);
          if (existing) {
            const targets = existing.groupMap.get(group.relationship_type);
            if (targets) {
              targets.push(connectedEntity);
            } else {
              existing.groupMap.set(group.relationship_type, [connectedEntity]);
            }
          } else {
            const groupMap = new Map<string, Entity[]>();
            groupMap.set(group.relationship_type, [connectedEntity]);
            entityGroupMap.set(sourceEntity.id, { entity: sourceEntity, groupMap });
          }
        });
      });
    });

    return Array.from(entityGroupMap.values()).map(({ entity, groupMap }) => ({
      entity,
      groups: Array.from(groupMap.entries()).map(([relationshipType, targets]) => ({
        relationshipType,
        targets,
      })),
    }));
  }, [entityQueries, entityIdSet]);

  const card = signal?.card;
  const relatedSignals = relatedSignalsResponse?.results ?? [];

  return (
    <div className="min-h-screen">
      <TopBar
        variant="breadcrumb"
        breadcrumbs={[
          { label: projectName, href: `/projects/${projectId}`, icon: FolderOpen },
          ...(communityName && communityHref
            ? [{ label: communityName, href: communityHref, icon: Layers }]
            : []),
          {
            label: card?.title ?? "Loading...",
            icon: FileText,
          },
        ]}
        onAddUrl={onAddUrl}
      />

      <main className="p-4">
        {!card && <SignalPageSkeleton />}

        {card && (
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
                <h1 className="text-2xl min-[2560px]:text-3xl font-bold">{card.title}</h1>
              </div>
              <p className="mt-1 text-sm min-[2560px]:text-base text-muted-foreground">
                {card.source_domain}
                {card.date && ` · ${formatDate(card.date)}`}
                {card.author && ` · by ${card.author}`}
              </p>
            </div>

            <div className="flex flex-col gap-8 lg:flex-row">
              <div data-testid="signal-content-left" className="min-w-0 flex-[3]">
                {card.hero_image && (
                  <div className="relative mb-6 aspect-[5/2] w-full overflow-hidden rounded-lg">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={card.hero_image}
                      alt=""
                      className="h-full w-full object-cover"
                    />
                  </div>
                )}

                {card.topics.length > 0 && (
                  <div className="mb-6 flex flex-wrap gap-2">
                    {card.topics.map((topic) => (
                      <span
                        key={topic}
                        className="rounded-full bg-muted px-2.5 py-0.5 text-xs min-[2560px]:text-sm font-medium text-muted-foreground"
                      >
                        {topic}
                      </span>
                    ))}
                  </div>
                )}

                {card.description && (
                  <p className="mb-6 text-sm min-[2560px]:text-base leading-relaxed">{card.description}</p>
                )}

                {card.implications && (
                  <div className="mb-6">
                    <h3 className="mb-2 text-xs min-[2560px]:text-sm font-medium uppercase tracking-wider text-muted-foreground">
                      Implications
                    </h3>
                    <p className="text-sm min-[2560px]:text-base leading-relaxed">{card.implications}</p>
                  </div>
                )}
              </div>

              <div data-testid="signal-content-right" className="min-w-0 flex-[2]">
                {entities.length > 0 && (
                  <div className="mb-6">
                    <h3 className="mb-2 text-xs min-[2560px]:text-sm font-medium uppercase tracking-wider text-muted-foreground">
                      Entities
                    </h3>
                    <div className="flex flex-wrap gap-2">
                      {entities.map((entity) => (
                        <EntityChip
                          key={entity.id}
                          entity={entity}
                          onClick={() => {
                            if (entity.id) {
                              onEntityClick?.(entity.id);
                            }
                          }}
                        />
                      ))}
                    </div>
                  </div>
                )}

                {groupedRelationships.length > 0 && (
                  <div className="mb-6" data-testid="relationships-section">
                    <h3 className="mb-2 text-xs min-[2560px]:text-sm font-medium uppercase tracking-wider text-muted-foreground">
                      Relationships
                    </h3>
                    <div className="flex flex-col gap-4">
                      {groupedRelationships.map((entityRel) => (
                        <div key={entityRel.entity.id} data-testid={`entity-group-${entityRel.entity.id}`}>
                          <EntityChip
                            entity={entityRel.entity}
                            onClick={() => {
                              if (entityRel.entity.id) {
                                onEntityClick?.(entityRel.entity.id);
                              }
                            }}
                          />
                          <div className="mt-1.5 ml-4 flex flex-col gap-1.5">
                            {entityRel.groups.map((group) => (
                              <div key={group.relationshipType} className="flex flex-wrap items-center gap-1.5 text-sm min-[2560px]:text-base">
                                <span className="rounded-md bg-muted px-1.5 py-0.5 text-xs min-[2560px]:text-sm font-medium text-muted-foreground">
                                  {group.relationshipType}
                                </span>
                                <span className="text-muted-foreground/60">→</span>
                                {group.targets.map((target) => (
                                  <EntityChip
                                    key={target.id}
                                    entity={target}
                                    onClick={() => {
                                      if (target.id) {
                                        onEntityClick?.(target.id);
                                      }
                                    }}
                                  />
                                ))}
                              </div>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {relatedSignals.length > 0 && (
              <div className="mt-12">
                <h2 className="mb-4 text-lg min-[2560px]:text-xl font-bold">Related Signals</h2>
                <MasonryGrid>
                  {relatedSignals.map((rs) => (
                    <SignalCard
                      key={rs.signal_id}
                      signal={rs}
                      onClick={() => onRelatedSignalClick?.(rs.signal_id)}
                    />
                  ))}
                </MasonryGrid>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
};

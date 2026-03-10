"use client";

import { useState } from "react";
import { ArrowLeft, FolderOpen, Layers } from "lucide-react";
import { useEntity, useSignalsByEntity } from "@/hooks/use-signals";
import { Button } from "@/components/ui/button";
import { TopBar } from "./top-bar";
import { MasonryGrid } from "./masonry-grid";
import { SignalCard } from "./signal-card";
import { EntityChip } from "./entity-chip";
import { EntityTypeIcon, ENTITY_TYPE_ICONS } from "./entity-type-icon";
import { EntityPageSkeleton } from "./skeletons";
import type { EntityType } from "@/schemas";

type EntityPageProps = {
  projectId: string;
  projectName: string;
  entityId: string;
  communityName?: string;
  communityHref?: string;
  onEntityClick?: (entityId: string) => void;
  onSignalClick?: (signalId: string) => void;
  onAddUrl?: () => void;
  onBack?: () => void;
};

const TYPE_COLORS: Record<EntityType, string> = {
  PERSON: "bg-blue-100 text-blue-800",
  ORGANIZATION: "bg-purple-100 text-purple-800",
  PRODUCT: "bg-green-100 text-green-800",
  TECHNOLOGY: "bg-teal-100 text-teal-800",
  CONCEPT: "bg-orange-100 text-orange-800",
  LOCATION: "bg-red-100 text-red-800",
  EVENT: "bg-yellow-100 text-yellow-800",
  PUBLICATION: "bg-indigo-100 text-indigo-800",
  ORGANISM: "bg-lime-100 text-lime-800",
  DISEASE: "bg-rose-100 text-rose-800",
  MATERIAL: "bg-slate-100 text-slate-800",
};

export const EntityPage = ({
  projectId,
  projectName,
  entityId,
  communityName,
  communityHref,
  onEntityClick,
  onSignalClick,
  onAddUrl,
  onBack,
}: EntityPageProps) => {
  const [searchQuery, setSearchQuery] = useState("");
  const [sortBy, setSortBy] = useState("newest");
  const { data: entityDetail } = useEntity(entityId);
  const { data: signalsResponse } = useSignalsByEntity(entityId);

  const entity = entityDetail?.entity;
  const connectedGroups = entityDetail?.connected_entities ?? [];
  const allSignals = signalsResponse?.results ?? [];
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
            label: entity?.name ?? "Loading...",
            ...(entity ? { icon: ENTITY_TYPE_ICONS[entity.type] } : {}),
          },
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
        {!entity && <EntityPageSkeleton />}

        {entity && (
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
              <h1 className="text-2xl font-bold">{entity.name}</h1>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ${TYPE_COLORS[entity.type]}`}
              >
                <EntityTypeIcon type={entity.type} className="h-3 w-3" />
                {entity.type}
              </span>
            </div>
            <p className="mt-1 text-sm text-muted-foreground">
              Mentioned in {entity.mention_count} {entity.mention_count === 1 ? "signal" : "signals"}
            </p>
            {entity.description && (
              <p className="mt-2 text-sm">{entity.description}</p>
            )}
          </div>
        )}

        {entity && connectedGroups.length > 0 && (
          <div className="mb-8">
            {connectedGroups.map((group) => (
              <div key={group.relationship_type} className="mb-4">
                <h3 className="mb-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  {group.relationship_type}
                </h3>
                <div className="flex flex-wrap gap-2">
                  {group.entities.map((connectedEntity) => (
                    <EntityChip
                      key={connectedEntity.id}
                      entity={connectedEntity}
                      onClick={() => {
                        if (connectedEntity.id) {
                          onEntityClick?.(connectedEntity.id);
                        }
                      }}
                    />
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}

        {entity && connectedGroups.length === 0 && (
          <p className="mb-8 text-sm text-muted-foreground">
            No connected entities found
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

        {entity && signalsResponse && signals.length === 0 && (
          <p className="text-sm text-muted-foreground">
            No signals mention this entity yet
          </p>
        )}
      </main>
    </div>
  );
};

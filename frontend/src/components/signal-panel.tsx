"use client";

import { useEffect } from "react";
import { useQueries } from "@tanstack/react-query";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useSignal } from "@/hooks/use-signals";
import { fetchEntity } from "@/lib/api-client";
import { EntityChip } from "./entity-chip";
import { SignalPanelSkeleton } from "./skeletons";
import type { Entity } from "@/schemas";

type SignalPanelProps = {
  signalId: string | null;
  onClose: () => void;
  onEntityClick: (entityId: string) => void;
};

const formatDate = (dateString: string): string => {
  const date = new Date(dateString + "T00:00:00");
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
};

export const SignalPanel = ({
  signalId,
  onClose,
  onEntityClick,
}: SignalPanelProps) => {
  const { data: signal } = useSignal(signalId);

  const entityIds = signal?.entity_ids ?? [];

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

  useEffect(() => {
    if (!signalId) {
      return;
    }

    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = "";
    };
  }, [signalId]);

  useEffect(() => {
    if (!signalId) {
      return;
    }

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [signalId, onClose]);

  if (!signalId) {
    return null;
  }

  const card = signal?.card;

  return (
    <>
      <div
        data-testid="signal-panel-backdrop"
        className="fixed inset-0 z-40 bg-black/50"
        onClick={onClose}
      />
      <aside
        data-testid="signal-panel"
        className="fixed right-0 top-0 z-50 flex h-full w-[480px] flex-col overflow-y-auto bg-background shadow-xl"
      >
        <div className="flex items-center justify-end p-4">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Close panel"
            onClick={onClose}
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        {!card && <SignalPanelSkeleton />}

        {card && (
          <div className="flex flex-col gap-6 px-6 pb-6">
            {card.hero_image && (
              <div className="relative max-h-60 w-full overflow-hidden rounded-lg">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={card.hero_image}
                  alt=""
                  className="h-full w-full object-cover"
                />
              </div>
            )}

            <div>
              <h2 className="text-xl font-bold">{card.title}</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                {card.source_domain}
                {card.date && ` · ${formatDate(card.date)}`}
                {card.author && ` · by ${card.author}`}
              </p>
            </div>

            {card.description && (
              <p className="text-sm leading-relaxed">{card.description}</p>
            )}

            {card.implications && (
              <div>
                <h3 className="mb-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Implications
                </h3>
                <p className="text-sm leading-relaxed">{card.implications}</p>
              </div>
            )}

            {entities.length > 0 && (
              <div>
                <h3 className="mb-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Entities
                </h3>
                <div className="flex flex-wrap gap-2">
                  {entities.map((entity) => (
                    <EntityChip
                      key={entity.id}
                      entity={entity}
                      onClick={() => {
                        if (entity.id) {
                          onEntityClick(entity.id);
                        }
                      }}
                    />
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </aside>
    </>
  );
};

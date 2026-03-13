import { Layers, MoreHorizontal, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { Community } from "@/schemas";

type CommunityCardProps = {
  community: Community;
  onClick: () => void;
  onDelete?: (communityId: string) => void;
};

const MAX_THUMBNAIL_SLOTS = 8;

type ThumbnailGridProps = {
  thumbnailUrls: string[];
  subCommunityCount: number;
};

const ThumbnailGrid = ({
  thumbnailUrls,
  subCommunityCount,
}: ThumbnailGridProps) => {
  if (thumbnailUrls.length === 0 && subCommunityCount === 0) {
    return null;
  }

  const totalSlots = Math.max(subCommunityCount, thumbnailUrls.length);
  const hasOverflow = totalSlots > MAX_THUMBNAIL_SLOTS;
  const contentSlotCount = hasOverflow
    ? MAX_THUMBNAIL_SLOTS - 1
    : Math.min(totalSlots, MAX_THUMBNAIL_SLOTS);
  const overflowCount = hasOverflow
    ? totalSlots - contentSlotCount
    : 0;

  const slots = Array.from({ length: contentSlotCount }, (_, i) => ({
    url: thumbnailUrls[i] ?? null,
    key: thumbnailUrls[i] ?? `empty-${i}`,
  }));

  return (
    <div data-testid="thumbnail-grid" className="grid grid-cols-4 gap-1 px-4 pb-2">
      {slots.map((slot) =>
        slot.url ? (
          <div
            key={slot.key}
            className="relative aspect-square overflow-hidden rounded"
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={slot.url}
              alt=""
              className="absolute inset-0 h-full w-full object-cover"
            />
          </div>
        ) : (
          <div
            key={slot.key}
            data-testid="thumbnail-empty"
            className="aspect-square rounded bg-muted"
          />
        )
      )}
      {hasOverflow && (
        <div
          data-testid="thumbnail-overflow"
          className="flex aspect-square items-center justify-center rounded bg-muted text-xs font-medium text-muted-foreground"
        >
          +{overflowCount}
        </div>
      )}
    </div>
  );
};

export const CommunityCard = ({ community, onClick, onDelete }: CommunityCardProps) => {
  const hasSubCommunities = community.sub_community_count > 0;

  return (
    <div className="group relative">
      <button
        type="button"
        onClick={onClick}
        className="flex aspect-[5/8] w-full cursor-pointer flex-col overflow-hidden rounded-lg border bg-card text-left shadow-sm transition-all hover:shadow-md active:scale-[0.98]"
      >
        {hasSubCommunities && (
          <>
            <div
              data-depth-indicator
              className="absolute -bottom-1 left-1 right-1 -z-10 h-2 rounded-b-lg border bg-card"
            />
            <div
              data-depth-indicator
              className="absolute -bottom-2 left-2 right-2 -z-20 h-2 rounded-b-lg border bg-card"
            />
          </>
        )}

        {community.hero_image && (
          <div className="relative aspect-video w-full overflow-hidden rounded-t-lg">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              data-testid="community-hero-image"
              src={community.hero_image}
              alt=""
              className="absolute inset-0 h-full w-full object-cover"
            />
          </div>
        )}

        <div className="min-h-0 flex-1 p-4 pb-2">
          <h3 className="break-words text-2xl font-bold leading-tight min-[2560px]:text-3xl">{community.name}</h3>
          {community.description && (
            <p
              data-testid="community-description"
              className="mt-2 line-clamp-5 text-sm text-muted-foreground min-[2560px]:text-base"
            >
              {community.description}
            </p>
          )}
        </div>

        {(hasSubCommunities || community.thumbnail_urls.length > 0) && (
          <div className="shrink-0">
            <ThumbnailGrid
              thumbnailUrls={community.thumbnail_urls}
              subCommunityCount={community.sub_community_count}
            />
          </div>
        )}

        <div className="flex shrink-0 items-end justify-between px-4 pb-3">
          <div data-testid="community-metadata" className="flex items-center gap-1.5 text-sm text-muted-foreground min-[2560px]:text-base">
            <Layers data-testid="collection-icon" className="h-3.5 w-3.5 shrink-0 opacity-40 min-[2560px]:h-4 min-[2560px]:w-4" />
            <span>{community.signal_count} Signals</span>
          </div>
          <div className="text-sm text-muted-foreground min-[2560px]:text-base">
            {hasSubCommunities && (
              <p>{community.sub_community_count} sub-topics</p>
            )}
          </div>
        </div>
      </button>
      <div className="absolute bottom-3.5 right-3.5">
        <DropdownMenu>
          <DropdownMenuTrigger
            render={<Button variant="ghost" size="icon" className="h-6 w-6" aria-label="More options" />}
            onClick={(e) => e.stopPropagation()}
          >
            <MoreHorizontal className="h-4 w-4" />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem
              onClick={() => onDelete?.(community.id)}
              className="text-destructive"
            >
              <Trash2 className="mr-2 h-4 w-4" />
              Delete
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </div>
  );
};

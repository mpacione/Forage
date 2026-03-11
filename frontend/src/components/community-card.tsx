import Image from "next/image";
import { Layers } from "lucide-react";
import type { Community } from "@/schemas";

type CommunityCardProps = {
  community: Community;
  onClick: () => void;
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
  if (subCommunityCount === 0) {
    return null;
  }

  const hasOverflow = subCommunityCount > MAX_THUMBNAIL_SLOTS;
  const contentSlotCount = hasOverflow
    ? MAX_THUMBNAIL_SLOTS - 1
    : Math.min(subCommunityCount, MAX_THUMBNAIL_SLOTS);
  const overflowCount = hasOverflow
    ? subCommunityCount - contentSlotCount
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
            <Image
              src={slot.url}
              alt=""
              fill
              className="object-cover"
              sizes="25vw"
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

export const CommunityCard = ({ community, onClick }: CommunityCardProps) => {
  const hasSubCommunities = community.sub_community_count > 0;

  return (
    <button
      type="button"
      onClick={onClick}
      className="group relative flex aspect-[5/8] w-full cursor-pointer flex-col overflow-hidden rounded-lg border bg-card text-left shadow-sm transition-all hover:shadow-md active:scale-[0.98]"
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
        <h3 className="text-2xl font-bold leading-tight">{community.name}</h3>
        {community.description && (
          <p
            data-testid="community-description"
            className="mt-2 line-clamp-5 text-sm text-muted-foreground"
          >
            {community.description}
          </p>
        )}
      </div>

      {hasSubCommunities && (
        <div className="shrink-0">
          <ThumbnailGrid
            thumbnailUrls={community.thumbnail_urls}
            subCommunityCount={community.sub_community_count}
          />
        </div>
      )}

      <div className="flex shrink-0 items-end justify-between px-4 pb-3">
        <div className="text-sm text-muted-foreground">
          {hasSubCommunities && (
            <p>{community.sub_community_count} sub-topics</p>
          )}
        </div>
        <div className="flex items-center gap-1.5 text-sm text-muted-foreground">
          <span>{community.signal_count} Signals</span>
          <Layers data-testid="collection-icon" className="h-3.5 w-3.5 opacity-40" />
        </div>
      </div>
    </button>
  );
};

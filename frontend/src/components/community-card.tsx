import Image from "next/image";
import type { Community } from "@/schemas";

type CommunityCardProps = {
  community: Community;
  onClick: () => void;
};

const ThumbnailGrid = ({ urls }: { urls: string[] }) => {
  if (urls.length === 0) {
    return (
      <div
        data-testid="thumbnail-placeholder"
        className="flex h-32 items-center justify-center rounded-t-lg bg-muted text-muted-foreground text-sm"
      >
        No images
      </div>
    );
  }

  const displayed = urls.slice(0, 4);

  return (
    <div className="grid grid-cols-2 grid-rows-2 gap-0.5 overflow-hidden rounded-t-lg">
      {displayed.map((url) => (
        <div key={url} className="relative aspect-square">
          <Image
            src={url}
            alt=""
            fill
            className="object-cover"
            sizes="(max-width: 640px) 50vw, 25vw"
          />
        </div>
      ))}
    </div>
  );
};

export const CommunityCard = ({ community, onClick }: CommunityCardProps) => {
  const hasSubCommunities = community.sub_community_count > 0;

  return (
    <button
      type="button"
      onClick={onClick}
      className="group relative w-full cursor-pointer rounded-lg border bg-card text-left shadow-sm transition-all hover:shadow-md active:scale-[0.98]"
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

      <ThumbnailGrid urls={community.thumbnail_urls} />

      <div className="p-3">
        <h3 className="font-semibold leading-tight">{community.name}</h3>
        <p className="mt-1 text-sm text-muted-foreground">
          {community.signal_count} signals
        </p>
        {hasSubCommunities && (
          <p className="text-sm text-muted-foreground">
            {community.sub_community_count} sub-topics
          </p>
        )}
      </div>
    </button>
  );
};

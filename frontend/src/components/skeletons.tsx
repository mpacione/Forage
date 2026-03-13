import { Skeleton } from "@/components/ui/skeleton";

export const CommunityCardSkeleton = () => {
  return (
    <div
      data-testid="community-card-skeleton"
      className="w-full rounded-lg border bg-card shadow-sm"
    >
      <Skeleton className="h-32 w-full rounded-b-none rounded-t-lg" />
      <div className="flex flex-col gap-2 p-3">
        <Skeleton className="h-4 w-3/4" />
        <Skeleton className="h-3 w-1/2" />
      </div>
    </div>
  );
};

export const SignalCardSkeleton = () => {
  return (
    <div
      data-testid="signal-card-skeleton"
      className="w-full overflow-hidden rounded-lg border bg-card shadow-sm"
    >
      <Skeleton className="aspect-video w-full rounded-none" />
      <div className="flex flex-col gap-2 p-3">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-2/3" />
        <div className="flex gap-2">
          <Skeleton className="h-3 w-20" />
          <Skeleton className="h-3 w-24" />
        </div>
      </div>
    </div>
  );
};

export const SignalPageSkeleton = () => {
  return (
    <div data-testid="signal-page-skeleton" className="p-4">
      <div className="mb-8">
        <div className="flex items-center gap-3">
          <Skeleton className="h-8 w-8" />
          <Skeleton className="h-8 w-2/3" />
        </div>
        <Skeleton className="mt-2 h-4 w-48" />
      </div>
      <Skeleton className="mb-6 h-48 w-full rounded-lg" />
      <div className="mb-6 flex flex-col gap-2">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-2/3" />
      </div>
      <div className="flex flex-wrap gap-2">
        <Skeleton className="h-6 w-20 rounded-full" />
        <Skeleton className="h-6 w-24 rounded-full" />
        <Skeleton className="h-6 w-16 rounded-full" />
      </div>
    </div>
  );
};

export const CommunityPageSkeleton = () => {
  return (
    <div data-testid="community-page-skeleton" className="p-4">
      <div className="mb-8">
        <div className="flex items-center gap-3">
          <Skeleton className="h-8 w-8" />
          <Skeleton className="h-8 w-2/3" />
        </div>
        <Skeleton className="mt-2 h-4 w-64" />
      </div>
      <div className="flex flex-col gap-8 lg:flex-row">
        <div className="flex-[3] space-y-4">
          <Skeleton className="h-48 w-full rounded-lg" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-5/6" />
          <Skeleton className="h-4 w-4/6" />
          <div className="space-y-3 pt-4">
            <Skeleton className="h-16 w-full rounded-lg" />
            <Skeleton className="h-16 w-full rounded-lg" />
            <Skeleton className="h-16 w-full rounded-lg" />
          </div>
        </div>
        <div className="flex-[2] space-y-4">
          <Skeleton className="h-3 w-24" />
          <Skeleton className="h-2 w-full rounded-full" />
          <Skeleton className="h-2 w-full rounded-full" />
          <Skeleton className="h-2 w-full rounded-full" />
          <div className="flex flex-wrap gap-2 pt-4">
            <Skeleton className="h-6 w-24 rounded-full" />
            <Skeleton className="h-6 w-20 rounded-full" />
            <Skeleton className="h-6 w-28 rounded-full" />
          </div>
        </div>
      </div>
    </div>
  );
};

export const EntityPageSkeleton = () => {
  return (
    <div data-testid="entity-page-skeleton" className="p-4">
      <div className="mb-8">
        <div className="flex items-center gap-3">
          <Skeleton className="h-8 w-48" />
          <Skeleton className="h-5 w-24 rounded-full" />
        </div>
        <Skeleton className="mt-2 h-4 w-40" />
        <Skeleton className="mt-3 h-4 w-full" />
        <Skeleton className="mt-1 h-4 w-3/4" />
      </div>
      <div className="mb-8">
        <Skeleton className="mb-2 h-3 w-20" />
        <div className="flex flex-wrap gap-2">
          <Skeleton className="h-6 w-20 rounded-full" />
          <Skeleton className="h-6 w-28 rounded-full" />
          <Skeleton className="h-6 w-16 rounded-full" />
        </div>
      </div>
    </div>
  );
};

import { FileText } from "lucide-react";
import type { SearchResultItem } from "@/schemas";

type SignalCardProps = {
  signal: SearchResultItem;
  onClick: () => void;
};

const formatDate = (dateString: string): string => {
  const date = new Date(dateString + "T00:00:00");
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
};

export const SignalCard = ({ signal, onClick }: SignalCardProps) => {
  return (
    <button
      type="button"
      onClick={onClick}
      className="w-full cursor-pointer overflow-hidden rounded-lg border bg-card text-left shadow-sm transition-all hover:shadow-md active:scale-[0.98]"
    >
      {signal.hero_image && (
        <div className="relative aspect-video w-full">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={signal.hero_image}
            alt=""
            className="absolute inset-0 h-full w-full object-cover"
          />
        </div>
      )}
      <div className="flex flex-col gap-1 p-3">
        <h3 className="line-clamp-2 text-sm font-semibold">{signal.title}</h3>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          {signal.source_domain && (
            <span className="flex items-center gap-1">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={`https://www.google.com/s2/favicons?domain=${signal.source_domain}&sz=16`}
                alt="favicon"
                width={16}
                height={16}
              />
              {signal.source_domain}
            </span>
          )}
          {signal.date && (
            <span data-testid="signal-date">{formatDate(signal.date)}</span>
          )}
          <FileText data-testid="signal-icon" className="ml-auto h-3.5 w-3.5 opacity-40" />
        </div>
      </div>
    </button>
  );
};

import { FileText, ImageIcon } from "lucide-react";
import type { SearchResultItem } from "@/schemas";

type SignalCardProps = {
  signal: SearchResultItem;
  onClick: () => void;
};

const stripTld = (domain: string): string => {
  const lastDot = domain.lastIndexOf(".");
  return lastDot > 0 ? domain.slice(0, lastDot) : domain;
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
      className="flex aspect-[5/8] w-full cursor-pointer flex-col overflow-hidden rounded-lg border bg-card text-left shadow-sm transition-all hover:shadow-md active:scale-[0.98]"
    >
      <div className="relative aspect-[32/27] w-full shrink-0">
        {signal.hero_image ? (
          /* eslint-disable-next-line @next/next/no-img-element */
          <img
            src={signal.hero_image}
            alt=""
            className="absolute inset-0 h-full w-full object-cover"
          />
        ) : (
          <div
            data-testid="image-placeholder"
            className="flex h-full w-full items-center justify-center bg-muted"
          >
            <ImageIcon className="h-8 w-8 text-muted-foreground/40" />
          </div>
        )}
      </div>
      <div className="flex min-h-0 flex-1 flex-col p-4">
        <h3 className="line-clamp-2 font-bold leading-snug">{signal.title}</h3>
        {signal.description && (
          <p data-testid="signal-description" className="mt-2 flex-1 overflow-hidden text-sm text-muted-foreground">
            {signal.description}
          </p>
        )}
        <div className="mt-auto flex items-center gap-2 text-xs text-muted-foreground">
          {signal.source_domain && (
            <span className="flex items-center gap-1">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={`https://www.google.com/s2/favicons?domain=${signal.source_domain}&sz=16`}
                alt="favicon"
                width={16}
                height={16}
              />
              {stripTld(signal.source_domain)}
            </span>
          )}
          {signal.date && (
            <span data-testid="signal-date" className="ml-auto">{formatDate(signal.date)}</span>
          )}
          <FileText data-testid="signal-icon" className="ml-auto h-3.5 w-3.5 opacity-40" />
        </div>
      </div>
    </button>
  );
};

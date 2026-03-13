import { FileText, ImageIcon, MoreHorizontal, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { SearchResultItem } from "@/schemas";

type SignalCardProps = {
  signal: SearchResultItem;
  onClick: () => void;
  onDelete?: (signalId: string) => void;
};

const stripTld = (domain: string): string => {
  const lastDot = domain.lastIndexOf(".");
  return lastDot > 0 ? domain.slice(0, lastDot) : domain;
};

const formatDate = (dateString: string): string => {
  const date = new Date(dateString + "T00:00:00");
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const year = String(date.getFullYear()).slice(-2);
  return `${month}/${day}/${year}`;
};

export const SignalCard = ({ signal, onClick, onDelete }: SignalCardProps) => {
  return (
    <div className="group relative">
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
              <ImageIcon className="h-8 w-8 text-muted-foreground/40 min-[2560px]:h-10 min-[2560px]:w-10" />
            </div>
          )}
        </div>
        <div className="flex min-h-0 flex-1 flex-col p-4">
          <h3 className="line-clamp-2 font-bold leading-snug min-[2560px]:text-lg">{signal.title}</h3>
          {signal.description && (
            <p data-testid="signal-description" className="mt-2 line-clamp-4 text-sm text-muted-foreground min-[2560px]:text-base">
              {signal.description}
            </p>
          )}
          <div data-testid="signal-metadata" className="mt-auto flex items-center gap-2 text-xs text-muted-foreground min-[2560px]:text-sm">
            <FileText data-testid="signal-icon" className="h-3.5 w-3.5 shrink-0 opacity-40 min-[2560px]:h-4 min-[2560px]:w-4" />
            {signal.source_domain && (
              <span>{stripTld(signal.source_domain)}</span>
            )}
            {signal.date && (
              <span data-testid="signal-date">{formatDate(signal.date)}</span>
            )}
          </div>
        </div>
      </button>
      <div data-testid="more-menu-wrapper" className="absolute bottom-3.5 right-3.5">
        <DropdownMenu>
          <DropdownMenuTrigger
            render={<Button variant="ghost" size="icon" className="h-6 w-6" aria-label="More options" />}
            onClick={(e) => e.stopPropagation()}
          >
            <MoreHorizontal className="h-4 w-4" />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem
              onClick={() => onDelete?.(signal.signal_id)}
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

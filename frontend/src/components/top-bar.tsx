import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { ArrowUpDown, ChevronDown, FolderOpen, Loader2, Network, Plus, Search, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ThemeToggle } from "./theme-toggle";
import { ForageLogo } from "./forage-logo";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
} from "@/components/ui/dropdown-menu";
import type { LucideIcon } from "lucide-react";
import type { Project } from "@/schemas";

type Breadcrumb = {
  label: string;
  href?: string;
  icon?: LucideIcon;
};

const MAX_BREADCRUMB_LABEL_LENGTH = 50;

const truncateLabel = (label: string): { text: string; isTruncated: boolean } => {
  if (label.length <= MAX_BREADCRUMB_LABEL_LENGTH) {
    return { text: label, isTruncated: false };
  }
  return { text: label.slice(0, MAX_BREADCRUMB_LABEL_LENGTH).trimEnd() + "…", isTruncated: true };
};

type SortOption = {
  value: string;
  label: string;
};

type SharedProps = {
  onSearchChange?: (value: string) => void;
  onAddUrl?: () => void;
  sortOptions?: SortOption[];
  onSortChange?: (value: string) => void;
  onDetectCommunities?: () => void;
  isDetecting?: boolean;
};

type ProjectFeedProps = SharedProps & {
  variant: "project-feed";
  projectName: string;
  projects?: Project[];
  onProjectSelect?: (projectId: string) => void;
};

type BreadcrumbProps = SharedProps & {
  variant: "breadcrumb";
  breadcrumbs: Breadcrumb[];
};

type TopBarProps = ProjectFeedProps | BreadcrumbProps;

export const TopBar = (props: TopBarProps) => {
  const { variant, onSearchChange, onAddUrl, sortOptions, onSortChange, onDetectCommunities, isDetecting } = props;
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [searchInputValue, setSearchInputValue] = useState("");
  const [isSwitcherOpen, setIsSwitcherOpen] = useState(false);
  const [sortValue, setSortValue] = useState(sortOptions?.[0]?.value ?? "");
  const switcherRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!isSwitcherOpen) {
      return;
    }

    const handleClickOutside = (e: MouseEvent) => {
      if (switcherRef.current && !switcherRef.current.contains(e.target as Node)) {
        setIsSwitcherOpen(false);
      }
    };

    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [isSwitcherOpen]);

  useEffect(() => {
    if (isSearchOpen && searchInputRef.current) {
      searchInputRef.current.focus();
    }
  }, [isSearchOpen]);

  const handleSearchInputChange = (value: string) => {
    setSearchInputValue(value);
    onSearchChange?.(value);
  };

  const handleCloseSearch = () => {
    setIsSearchOpen(false);
    setSearchInputValue("");
    onSearchChange?.("");
  };

  const renderProjectName = () => {
    if (variant !== "project-feed") {
      return null;
    }

    if (props.projects && props.onProjectSelect) {
      return (
        <div ref={switcherRef} className="relative">
          <button
            className="flex items-center gap-1 text-sm font-medium hover:text-muted-foreground"
            onClick={() => setIsSwitcherOpen((prev) => !prev)}
          >
            <FolderOpen className="h-3.5 w-3.5" />
            {props.projectName}
            <ChevronDown className="h-3.5 w-3.5" />
          </button>
          {isSwitcherOpen && (
            <div className="absolute left-0 top-full mt-1 w-64 rounded-md border bg-background shadow-lg">
              {props.projects.map((project) => (
                <button
                  key={project.id}
                  className="flex w-full flex-col px-3 py-2 text-left hover:bg-muted"
                  onClick={() => {
                    props.onProjectSelect?.(project.id);
                    setIsSwitcherOpen(false);
                  }}
                >
                  <span className="text-sm font-medium">{project.name}</span>
                  <span className="text-xs text-muted-foreground">
                    {project.signal_count} signals
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>
      );
    }

    return (
      <span className="flex items-center gap-1 text-sm font-medium">
        <FolderOpen className="h-3.5 w-3.5" />
        {props.projectName}
      </span>
    );
  };

  const renderLeftSection = () => {
    if (variant === "project-feed") {
      return renderProjectName();
    }

    return (
      <nav className="flex min-w-0 items-center gap-1 text-sm">
        {props.breadcrumbs.map((crumb, index) => {
          const CrumbIcon = crumb.icon;
          const { text, isTruncated } = truncateLabel(crumb.label);
          return (
            <span
              key={crumb.href ?? index}
              className="flex min-w-0 items-center gap-1"
              {...(isTruncated ? { title: crumb.label } : {})}
            >
              {index > 0 && (
                <span className="shrink-0 text-muted-foreground">/</span>
              )}
              {crumb.href ? (
                <Link
                  href={crumb.href}
                  className="flex min-w-0 items-center gap-1 text-muted-foreground hover:text-foreground"
                >
                  {CrumbIcon && <CrumbIcon className="h-3.5 w-3.5 shrink-0" />}
                  <span className="truncate">{text}</span>
                </Link>
              ) : (
                <span className="flex min-w-0 items-center gap-1 font-medium">
                  {CrumbIcon && <CrumbIcon className="h-3.5 w-3.5 shrink-0" />}
                  <span className="truncate">{text}</span>
                </span>
              )}
            </span>
          );
        })}
      </nav>
    );
  };

  if (isSearchOpen) {
    return (
      <header className="sticky top-0 z-10 flex h-14 items-center gap-4 border-b bg-background px-4">
        <ForageLogo className="h-5 w-5" />
        <div className="relative flex-1">
          <Search className="absolute left-2 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <input
            ref={searchInputRef}
            placeholder="Search signals..."
            className="h-9 w-full rounded-md border border-input bg-transparent pl-8 pr-9 py-1 text-sm shadow-xs outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
            value={searchInputValue}
            onChange={(e) => handleSearchInputChange(e.target.value)}
          />
          <button
            className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
            aria-label="Close search"
            onClick={handleCloseSearch}
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <ThemeToggle />
      </header>
    );
  }

  return (
    <header className="sticky top-0 z-10 flex h-14 items-center gap-4 border-b bg-background px-4">
      <ForageLogo className="h-5 w-5" />

      <div className="min-w-0 flex-1">
        {renderLeftSection()}
      </div>

      <Button variant="outline" size="icon" aria-label="Search" onClick={() => setIsSearchOpen(true)}>
        <Search className="h-4 w-4" />
      </Button>

      {sortOptions && (
        <DropdownMenu>
          <DropdownMenuTrigger
            render={<Button variant="outline" size="icon" aria-label="Sort" />}
          >
            <ArrowUpDown className="h-4 w-4" />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuRadioGroup
              value={sortValue}
              onValueChange={(value) => {
                setSortValue(value);
                onSortChange?.(value);
              }}
            >
              {sortOptions.map((opt) => (
                <DropdownMenuRadioItem key={opt.value} value={opt.value}>
                  {opt.label}
                </DropdownMenuRadioItem>
              ))}
            </DropdownMenuRadioGroup>
          </DropdownMenuContent>
        </DropdownMenu>
      )}

      {onDetectCommunities && (
        <Button
          variant="outline"
          size="icon"
          aria-label="Detect communities"
          onClick={onDetectCommunities}
          disabled={isDetecting}
        >
          {isDetecting ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Network className="h-4 w-4" />
          )}
        </Button>
      )}

      <Button variant="outline" size="icon" aria-label="Add URL" onClick={onAddUrl}>
        <Plus className="h-4 w-4" />
      </Button>

      <ThemeToggle />
    </header>
  );
};

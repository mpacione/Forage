import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { ArrowLeft, ChevronDown, FolderOpen, Plus, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { LucideIcon } from "lucide-react";
import type { Project } from "@/schemas";

type Breadcrumb = {
  label: string;
  href?: string;
  icon?: LucideIcon;
};

type SortOption = {
  value: string;
  label: string;
};

type SharedProps = {
  onSearchChange: (value: string) => void;
  onAddUrl?: () => void;
  sortOptions?: SortOption[];
  onSortChange?: (value: string) => void;
  searchValue?: string;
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

type SearchResultsProps = SharedProps & {
  variant: "search-results";
  projectName: string;
  onBack: () => void;
};

type TopBarProps = ProjectFeedProps | BreadcrumbProps | SearchResultsProps;

export const TopBar = (props: TopBarProps) => {
  const { variant, onSearchChange, onAddUrl, sortOptions, onSortChange } = props;
  const [isSwitcherOpen, setIsSwitcherOpen] = useState(false);
  const switcherRef = useRef<HTMLDivElement>(null);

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

    if (variant === "search-results") {
      return (
        <button
          className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
          aria-label={`Back to ${props.projectName}`}
          onClick={props.onBack}
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to {props.projectName}
        </button>
      );
    }

    return (
      <nav className="flex items-center gap-1 text-sm">
        {props.breadcrumbs.map((crumb, index) => {
          const CrumbIcon = crumb.icon;
          return (
            <span key={crumb.href ?? index} className="flex items-center gap-1">
              {index > 0 && (
                <span className="text-muted-foreground">/</span>
              )}
              {crumb.href ? (
                <Link
                  href={crumb.href}
                  className="flex items-center gap-1 text-muted-foreground hover:text-foreground"
                >
                  {CrumbIcon && <CrumbIcon className="h-3.5 w-3.5" />}
                  {crumb.label}
                </Link>
              ) : (
                <span className="flex items-center gap-1 font-medium">
                  {CrumbIcon && <CrumbIcon className="h-3.5 w-3.5" />}
                  {crumb.label}
                </span>
              )}
            </span>
          );
        })}
      </nav>
    );
  };

  const searchInputControlProps =
    props.searchValue !== undefined
      ? { value: props.searchValue }
      : {};

  return (
    <header className="sticky top-0 z-10 flex h-14 items-center gap-4 border-b bg-background px-4">
      <div className="flex-1">
        {renderLeftSection()}
      </div>

      <div className="relative w-64">
        <Search className="absolute left-2 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <input
          placeholder="Search signals..."
          className="h-9 w-full rounded-md border border-input bg-transparent pl-8 pr-2.5 py-1 text-sm shadow-xs outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          onChange={(e) => onSearchChange(e.target.value)}
          {...searchInputControlProps}
        />
      </div>

      {sortOptions && (
        <select
          aria-label="Sort"
          className="h-9 rounded-md border border-input bg-transparent px-2 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          onChange={(e) => onSortChange?.(e.target.value)}
        >
          {sortOptions.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      )}

      <Button variant="outline" size="icon" aria-label="Add URL" onClick={onAddUrl}>
        <Plus className="h-4 w-4" />
      </Button>
    </header>
  );
};

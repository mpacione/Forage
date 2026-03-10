import Link from "next/link";
import { Plus, Search } from "lucide-react";
import { Button } from "@/components/ui/button";

type Breadcrumb = {
  label: string;
  href?: string;
};

type ProjectFeedProps = {
  variant: "project-feed";
  projectName: string;
  onSearchChange: (value: string) => void;
  onAddUrl?: () => void;
};

type BreadcrumbProps = {
  variant: "breadcrumb";
  breadcrumbs: Breadcrumb[];
  onSearchChange: (value: string) => void;
  onAddUrl?: () => void;
};

type TopBarProps = ProjectFeedProps | BreadcrumbProps;

export const TopBar = (props: TopBarProps) => {
  const { variant, onSearchChange, onAddUrl } = props;

  return (
    <header className="sticky top-0 z-10 flex h-14 items-center gap-4 border-b bg-background px-4">
      <div className="flex-1">
        {variant === "project-feed" ? (
          <span className="text-lg font-semibold">{props.projectName}</span>
        ) : (
          <nav className="flex items-center gap-1 text-sm">
            {props.breadcrumbs.map((crumb, index) => {
              return (
                <span key={crumb.href ?? index} className="flex items-center gap-1">
                  {index > 0 && (
                    <span className="text-muted-foreground">/</span>
                  )}
                  {crumb.href ? (
                    <Link
                      href={crumb.href}
                      className="text-muted-foreground hover:text-foreground"
                    >
                      {crumb.label}
                    </Link>
                  ) : (
                    <span className="font-medium">{crumb.label}</span>
                  )}
                </span>
              );
            })}
          </nav>
        )}
      </div>

      <div className="relative w-64">
        <Search className="absolute left-2 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <input
          placeholder="Search signals..."
          className="h-9 w-full rounded-md border border-input bg-transparent pl-8 pr-2.5 py-1 text-sm shadow-xs outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          onChange={(e) => onSearchChange(e.target.value)}
        />
      </div>

      <Button variant="outline" size="icon" aria-label="Add URL" onClick={onAddUrl}>
        <Plus className="h-4 w-4" />
      </Button>
    </header>
  );
};

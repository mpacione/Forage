import Masonry from "react-masonry-css";

type MasonryGridProps = {
  children: React.ReactNode;
  className?: string;
};

const DEFAULT_BREAKPOINTS = {
  default: 8,
  2560: 7,
  1920: 6,
  1536: 5,
  1280: 4,
  1024: 3,
  768: 2,
  640: 1,
};

export const MasonryGrid = ({ children, className = "" }: MasonryGridProps) => {
  return (
    <Masonry
      breakpointCols={DEFAULT_BREAKPOINTS}
      className={`flex -ml-4 ${className}`.trim()}
      columnClassName="flex flex-col gap-4 pl-4"
    >
      {children}
    </Masonry>
  );
};

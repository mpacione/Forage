import Masonry from "react-masonry-css";

type MasonryGridProps = {
  children: React.ReactNode;
  className?: string;
};

const DEFAULT_BREAKPOINTS = {
  default: 4,
  1280: 3,
  1024: 2,
  640: 1,
};

export const MasonryGrid = ({ children, className = "" }: MasonryGridProps) => {
  return (
    <Masonry
      breakpointCols={DEFAULT_BREAKPOINTS}
      className={`flex gap-4 ${className}`.trim()}
      columnClassName="flex flex-col gap-4"
    >
      {children}
    </Masonry>
  );
};

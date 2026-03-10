import {
  User,
  Building2,
  Package,
  Cpu,
  Lightbulb,
  MapPin,
  Calendar,
  BookOpen,
  Leaf,
  HeartPulse,
  Gem,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { EntityType } from "@/schemas";

export const ENTITY_TYPE_ICONS: Record<EntityType, LucideIcon> = {
  PERSON: User,
  ORGANIZATION: Building2,
  PRODUCT: Package,
  TECHNOLOGY: Cpu,
  CONCEPT: Lightbulb,
  LOCATION: MapPin,
  EVENT: Calendar,
  PUBLICATION: BookOpen,
  ORGANISM: Leaf,
  DISEASE: HeartPulse,
  MATERIAL: Gem,
};

type EntityTypeIconProps = {
  type: EntityType;
  className?: string;
};

export const EntityTypeIcon = ({ type, className = "h-4 w-4" }: EntityTypeIconProps) => {
  const Icon = ENTITY_TYPE_ICONS[type];
  return <Icon className={className} />;
};

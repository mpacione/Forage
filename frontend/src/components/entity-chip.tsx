import { EntityTypeIcon } from "./entity-type-icon";
import type { Entity, EntityType } from "@/schemas";

type EntityChipProps = {
  entity: Entity;
  onClick: () => void;
};

const TYPE_ABBREVIATIONS: Record<EntityType, string> = {
  PERSON: "PER",
  ORGANIZATION: "ORG",
  PRODUCT: "PROD",
  TECHNOLOGY: "TECH",
  CONCEPT: "CON",
  LOCATION: "LOC",
  EVENT: "EVT",
  PUBLICATION: "PUB",
  ORGANISM: "BIO",
  DISEASE: "DIS",
  MATERIAL: "MAT",
};

const TYPE_COLORS: Record<EntityType, string> = {
  PERSON: "bg-blue-100 text-blue-800 hover:bg-blue-200",
  ORGANIZATION: "bg-purple-100 text-purple-800 hover:bg-purple-200",
  PRODUCT: "bg-green-100 text-green-800 hover:bg-green-200",
  TECHNOLOGY: "bg-teal-100 text-teal-800 hover:bg-teal-200",
  CONCEPT: "bg-orange-100 text-orange-800 hover:bg-orange-200",
  LOCATION: "bg-red-100 text-red-800 hover:bg-red-200",
  EVENT: "bg-yellow-100 text-yellow-800 hover:bg-yellow-200",
  PUBLICATION: "bg-indigo-100 text-indigo-800 hover:bg-indigo-200",
  ORGANISM: "bg-lime-100 text-lime-800 hover:bg-lime-200",
  DISEASE: "bg-rose-100 text-rose-800 hover:bg-rose-200",
  MATERIAL: "bg-slate-100 text-slate-800 hover:bg-slate-200",
};

export const EntityChip = ({ entity, onClick }: EntityChipProps) => {
  const abbreviation = TYPE_ABBREVIATIONS[entity.type];
  const colorClasses = TYPE_COLORS[entity.type];

  return (
    <button
      type="button"
      onClick={onClick}
      className={`inline-flex cursor-pointer items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium transition-colors ${colorClasses}`}
    >
      <EntityTypeIcon type={entity.type} className="h-3 w-3" />
      <span>{entity.name}</span>
      <span className="opacity-60">{abbreviation}</span>
    </button>
  );
};

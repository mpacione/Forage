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
  PERSON: "bg-blue-100 text-blue-800 hover:bg-blue-200 dark:bg-blue-900/40 dark:text-blue-300 dark:hover:bg-blue-900/60",
  ORGANIZATION: "bg-purple-100 text-purple-800 hover:bg-purple-200 dark:bg-purple-900/40 dark:text-purple-300 dark:hover:bg-purple-900/60",
  PRODUCT: "bg-green-100 text-green-800 hover:bg-green-200 dark:bg-green-900/40 dark:text-green-300 dark:hover:bg-green-900/60",
  TECHNOLOGY: "bg-teal-100 text-teal-800 hover:bg-teal-200 dark:bg-teal-900/40 dark:text-teal-300 dark:hover:bg-teal-900/60",
  CONCEPT: "bg-orange-100 text-orange-800 hover:bg-orange-200 dark:bg-orange-900/40 dark:text-orange-300 dark:hover:bg-orange-900/60",
  LOCATION: "bg-red-100 text-red-800 hover:bg-red-200 dark:bg-red-900/40 dark:text-red-300 dark:hover:bg-red-900/60",
  EVENT: "bg-yellow-100 text-yellow-800 hover:bg-yellow-200 dark:bg-yellow-900/40 dark:text-yellow-300 dark:hover:bg-yellow-900/60",
  PUBLICATION: "bg-indigo-100 text-indigo-800 hover:bg-indigo-200 dark:bg-indigo-900/40 dark:text-indigo-300 dark:hover:bg-indigo-900/60",
  ORGANISM: "bg-lime-100 text-lime-800 hover:bg-lime-200 dark:bg-lime-900/40 dark:text-lime-300 dark:hover:bg-lime-900/60",
  DISEASE: "bg-rose-100 text-rose-800 hover:bg-rose-200 dark:bg-rose-900/40 dark:text-rose-300 dark:hover:bg-rose-900/60",
  MATERIAL: "bg-slate-100 text-slate-800 hover:bg-slate-200 dark:bg-slate-900/40 dark:text-slate-300 dark:hover:bg-slate-900/60",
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

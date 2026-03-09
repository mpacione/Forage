from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

import structlog

from src.models.entity import Entity
from src.models.signal import ProcessingStatus, Signal
from src.pipeline.entities.alias_matching import merge_alias_entities
from src.pipeline.entities.blocklist import filter_generic_entities
from src.pipeline.entities.grounding import ground_entities
from src.repositories.protocols import EntityRepository, SignalRepository

logger = structlog.get_logger()

if TYPE_CHECKING:
    from src.pipeline.entities.embedding import EmbeddingService

MINIMUM_SIGNAL_STRENGTH = 0.3


class LowStrengthSignalError(Exception):
    pass


class DegradedContentError(Exception):
    pass


ENTITY_TYPES = [
    "PERSON",
    "ORGANIZATION",
    "TECHNOLOGY",
    "CONCEPT",
    "MATERIAL",
    "PRODUCT",
    "LOCATION",
    "EVENT",
    "PUBLICATION",
    "ORGANISM",
    "DISEASE",
]

MAX_ENTITIES = 25


@dataclass(frozen=True)
class ExtractedEntity:
    name: str
    type: str
    confidence: float


MINIMUM_DOMAIN_SLUG_LENGTH = 3
MINIMUM_WORD_LENGTH_FOR_DOMAIN_MATCH = 4

_PUBLICATION_SKIP_WORDS = frozenset({
    "the", "and", "for", "of", "in", "on", "a", "an",
    "news", "daily", "post", "online", "digital",
})


def _is_author_name_match(entity_name: str, author: str, entity_type: str) -> bool:
    entity_lower = entity_name.lower()
    author_lower = author.lower()

    if entity_lower == author_lower:
        return True

    if entity_type != "PERSON":
        return False

    entity_parts = entity_lower.split()
    author_parts = author_lower.split()

    if len(entity_parts) < 2 or len(author_parts) < 2:
        return False

    return entity_parts[0] == author_parts[0] and entity_parts[-1] == author_parts[-1]


def filter_author_entities(
    entities: list[ExtractedEntity], author: str | None
) -> list[ExtractedEntity]:
    if author is None:
        return entities
    return [
        e for e in entities
        if not _is_author_name_match(e.name, author, e.type)
    ]


_ORG_SUFFIXES = frozenset({
    "inc", "inc.", "corp", "corp.", "corporation",
    "ltd", "ltd.", "limited",
    "llc", "llp", "lp",
    "gmbh", "ag", "sa", "plc",
    "co", "co.",
    "group", "holdings", "partners", "ventures", "capital",
    "foundation", "institute", "university", "association",
    "labs", "laboratory", "laboratories",
})


def _has_org_suffix(name: str) -> bool:
    words = name.lower().split()
    if not words:
        return False
    last_word = words[-1].rstrip(".")
    last_word_with_dot = words[-1]
    return last_word in _ORG_SUFFIXES or last_word_with_dot in _ORG_SUFFIXES


KNOWN_PRODUCT_NAMES_TYPED_AS_PERSON = frozenset({
    "claude", "alexa", "siri", "cortana", "gemini", "copilot",
})


def disambiguate_product_person(
    entities: list[ExtractedEntity],
) -> list[ExtractedEntity]:
    corrected: list[ExtractedEntity] = []
    for entity in entities:
        if (
            entity.type == "PERSON"
            and entity.name.lower() in KNOWN_PRODUCT_NAMES_TYPED_AS_PERSON
        ):
            corrected.append(
                ExtractedEntity(
                    name=entity.name,
                    type="PRODUCT",
                    confidence=entity.confidence,
                )
            )
        else:
            corrected.append(entity)
    return corrected


def correct_org_product_types(
    entities: list[ExtractedEntity],
) -> list[ExtractedEntity]:
    corrected: list[ExtractedEntity] = []
    for entity in entities:
        if entity.type == "PRODUCT" and _has_org_suffix(entity.name):
            corrected.append(
                ExtractedEntity(
                    name=entity.name,
                    type="ORGANIZATION",
                    confidence=entity.confidence,
                )
            )
        else:
            corrected.append(entity)
    return corrected


def _normalize_to_slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _extract_domain_slug(domain: str) -> str:
    if domain.startswith("www."):
        domain = domain[4:]
    return domain.split(".")[0].lower()


def _publication_matches_domain(publication_name: str, domain_slug: str) -> bool:
    if len(domain_slug) < MINIMUM_DOMAIN_SLUG_LENGTH:
        return False

    pub_slug = _normalize_to_slug(publication_name)

    if domain_slug in pub_slug or pub_slug in domain_slug:
        return True

    pub_words = publication_name.lower().split()
    significant_words = [
        w for w in pub_words
        if w not in _PUBLICATION_SKIP_WORDS
        and len(w) >= MINIMUM_WORD_LENGTH_FOR_DOMAIN_MATCH
    ]
    return any(word in domain_slug for word in significant_words)


def filter_source_publication(
    entities: list[ExtractedEntity], domain: str
) -> list[ExtractedEntity]:
    if not domain:
        return entities
    domain_slug = _extract_domain_slug(domain)
    return [
        e for e in entities
        if not (e.type == "PUBLICATION" and _publication_matches_domain(e.name, domain_slug))
    ]


def cap_entities(
    entities: list[ExtractedEntity], max_count: int
) -> list[ExtractedEntity]:
    if len(entities) <= max_count:
        return entities
    return sorted(entities, key=lambda e: e.confidence, reverse=True)[:max_count]


class EntityExtractor(Protocol):
    async def extract(
        self, text: str, entity_types: list[str]
    ) -> list[ExtractedEntity]: ...


class EntityExtractionService:
    def __init__(
        self,
        signal_repo: SignalRepository,
        entity_repo: EntityRepository,
        entity_extractor: EntityExtractor,
        embedding_service: EmbeddingService | None = None,
        entity_similarity_threshold: float = 0.85,
    ) -> None:
        self._signal_repo = signal_repo
        self._entity_repo = entity_repo
        self._entity_extractor = entity_extractor
        self._embedding_service = embedding_service
        self._entity_similarity_threshold = entity_similarity_threshold

    async def process(self, signal: Signal) -> None:
        signal_strength = (
            signal.card.signal_strength if signal.card is not None else None
        )

        if signal_strength is not None and signal_strength == 0.0:
            raise DegradedContentError(
                f"Signal has zero strength (degraded/404 content) for {signal.url}"
            )

        if signal_strength is not None and signal_strength < MINIMUM_SIGNAL_STRENGTH:
            raise LowStrengthSignalError(
                f"Signal strength {signal_strength} below minimum "
                f"{MINIMUM_SIGNAL_STRENGTH} for {signal.url}"
            )

        if signal.card is not None and signal_strength is None:
            has_content = bool(signal.card.description)
            if not has_content:
                raise DegradedContentError(
                    f"Signal has no strength rating and no description "
                    f"for {signal.url}"
                )
            signal.entity_ids = []
            signal.processing_status = ProcessingStatus.ENTITIES_RESOLVED
            await self._signal_repo.save_entity_ids(signal.id, [])
            await self._signal_repo.update_status(
                signal.id, ProcessingStatus.ENTITIES_RESOLVED.value
            )
            return

        extracted = await self._entity_extractor.extract(
            signal.raw_markdown, ENTITY_TYPES
        )
        extracted_count = len(extracted)

        after_grounding = ground_entities(extracted, signal.raw_markdown)
        after_author = filter_author_entities(after_grounding, signal.author)
        after_publication = filter_source_publication(after_author, signal.domain)
        after_blocklist = filter_generic_entities(after_publication)
        after_type_correction = correct_org_product_types(after_blocklist)
        type_corrected_count = sum(
            1
            for before, after in zip(after_blocklist, after_type_correction, strict=True)
            if before.type != after.type
        )
        after_disambiguation = disambiguate_product_person(after_type_correction)
        disambiguation_count = sum(
            1
            for before, after in zip(
                after_type_correction, after_disambiguation, strict=True
            )
            if before.type != after.type
        )
        after_cap = cap_entities(after_disambiguation, MAX_ENTITIES)
        final = merge_alias_entities(after_cap)

        logger.info(
            "entity_extraction_summary",
            extracted_count=extracted_count,
            grounding_rejected_count=extracted_count - len(after_grounding),
            author_filtered_count=len(after_grounding) - len(after_author),
            publication_filtered_count=len(after_author) - len(after_publication),
            blocklist_filtered_count=len(after_publication) - len(after_blocklist),
            type_corrected_count=type_corrected_count,
            disambiguation_count=disambiguation_count,
            capped_count=len(after_disambiguation) - len(after_cap),
            merged_count=len(after_cap) - len(final),
            final_count=len(final),
        )

        entity_ids: list[str] = []
        for extracted_entity in final:
            entity_id = await self._resolve_entity(extracted_entity)
            entity_ids.append(entity_id)

        signal.entity_ids = entity_ids
        signal.processing_status = ProcessingStatus.ENTITIES_RESOLVED

        entity_names = [e.name for e in final]
        await self._signal_repo.save_entity_ids(
            signal.id, entity_ids, entity_names=entity_names
        )
        await self._signal_repo.update_status(
            signal.id, ProcessingStatus.ENTITIES_RESOLVED.value
        )

    async def _resolve_entity(self, extracted_entity: ExtractedEntity) -> str:
        existing = await self._entity_repo.find_by_name(extracted_entity.name)

        if existing is not None and existing.id is not None:
            await self._entity_repo.merge_descriptions(
                existing.id, extracted_entity.name
            )
            return existing.id

        if self._embedding_service is not None:
            embedding = await self._embedding_service.embed(extracted_entity.name)
            similar = await self._entity_repo.find_similar_by_embedding(
                embedding, self._entity_similarity_threshold
            )
            same_type_matches = [
                e for e in similar if e.type == extracted_entity.type
            ]
            if same_type_matches and same_type_matches[0].id is not None:
                await self._entity_repo.merge_descriptions(
                    same_type_matches[0].id, extracted_entity.name
                )
                return same_type_matches[0].id

            new_entity = Entity(
                name=extracted_entity.name,
                type=extracted_entity.type,
                embedding=embedding,
            )
            return await self._entity_repo.create(new_entity)

        new_entity = Entity(
            name=extracted_entity.name,
            type=extracted_entity.type,
        )
        return await self._entity_repo.create(new_entity)

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from src.config.settings import Settings, WorkerSettings
from src.models.signal import ProcessingStatus


class TestCreateWorkerComponents:
    def test_creates_community_enrichment_service_for_detection(self) -> None:
        from src.worker.main import create_worker_components

        settings = Settings()

        with (
            patch("src.worker.main.create_async_driver") as mock_create,
            patch("src.worker.main.LiteLLMClient"),
            patch("src.worker.main.load_gliner_model", return_value=MagicMock()),
            patch("src.worker.main.GeminiImageGenerator"),
            patch(
                "src.worker.main.CommunityEnrichmentService"
            ) as mock_enrichment_cls,
            patch(
                "src.worker.main.CommunityDetectionService"
            ) as mock_detection_cls,
        ):
            mock_create.return_value = MagicMock()
            create_worker_components(settings)

            mock_enrichment_cls.assert_called_once()
            mock_detection_cls.assert_called_once()
            detection_kwargs = mock_detection_cls.call_args[1]
            assert (
                detection_kwargs["enrichment_service"]
                == mock_enrichment_cls.return_value
            )

    def test_creates_neo4j_driver_from_settings(self) -> None:
        from src.worker.main import create_worker_components

        settings = Settings()

        with (
            patch("src.worker.main.create_async_driver") as mock_create,
            patch("src.worker.main.load_gliner_model", return_value=MagicMock()),
            patch("src.worker.main.GeminiImageGenerator"),
        ):
            mock_create.return_value = MagicMock()
            create_worker_components(settings)

            mock_create.assert_called_once_with(settings.neo4j)

    def test_creates_litellm_client_from_settings(self) -> None:
        from src.worker.main import create_worker_components

        settings = Settings()

        with (
            patch("src.worker.main.create_async_driver") as mock_create,
            patch("src.worker.main.LiteLLMClient") as mock_llm,
            patch("src.worker.main.load_gliner_model", return_value=MagicMock()),
            patch("src.worker.main.GeminiImageGenerator"),
        ):
            mock_create.return_value = MagicMock()
            create_worker_components(settings)

            mock_llm.assert_called_once_with(settings.llm)

    def test_creates_all_four_repositories(self) -> None:
        from src.worker.main import create_worker_components

        settings = Settings()

        with (
            patch("src.worker.main.create_async_driver") as mock_create,
            patch("src.worker.main.LiteLLMClient"),
            patch("src.worker.main.load_gliner_model", return_value=MagicMock()),
            patch("src.worker.main.GeminiImageGenerator"),
        ):
            mock_driver = MagicMock()
            mock_create.return_value = mock_driver
            components = create_worker_components(settings)

            assert components["signal_repo"] is not None
            assert components["entity_repo"] is not None
            assert components["relationship_repo"] is not None
            assert components["dead_letter_repo"] is not None

    def test_creates_entity_extractor_with_default_model(self) -> None:
        from src.worker.main import create_worker_components

        settings = Settings()

        with (
            patch("src.worker.main.create_async_driver") as mock_create,
            patch("src.worker.main.LiteLLMClient"),
            patch("src.worker.main.load_gliner_model", return_value=MagicMock()),
            patch("src.worker.main.LLMEntityExtractor") as mock_extractor,
            patch("src.worker.main.GeminiImageGenerator"),
        ):
            mock_create.return_value = MagicMock()
            create_worker_components(settings)

            mock_extractor.assert_called_once()
            call_kwargs = mock_extractor.call_args
            assert call_kwargs[1]["model"] == settings.llm.default_model

    def test_creates_relationship_extractor_with_relationship_model(self) -> None:
        from src.worker.main import create_worker_components

        settings = Settings()

        with (
            patch("src.worker.main.create_async_driver") as mock_create,
            patch("src.worker.main.LiteLLMClient"),
            patch("src.worker.main.load_gliner_model", return_value=MagicMock()),
            patch("src.worker.main.LLMRelationshipExtractor") as mock_extractor,
            patch("src.worker.main.GeminiImageGenerator"),
        ):
            mock_create.return_value = MagicMock()
            create_worker_components(settings)

            mock_extractor.assert_called_once()
            call_kwargs = mock_extractor.call_args
            assert call_kwargs[1]["model"] == settings.llm.relationship_model


class TestEntityExtractorSelection:
    def test_hybrid_mode_creates_hybrid_entity_extractor(self) -> None:
        from src.worker.main import create_worker_components

        settings = Settings()

        with (
            patch("src.worker.main.create_async_driver") as mock_create,
            patch("src.worker.main.LiteLLMClient"),
            patch("src.worker.main.load_gliner_model") as mock_load,
            patch("src.worker.main.GeminiImageGenerator"),
        ):
            mock_create.return_value = MagicMock()
            mock_load.return_value = MagicMock()
            create_worker_components(settings)

            mock_load.assert_called_once_with(settings.pipeline.gliner_model_name)

    def test_llm_mode_does_not_load_gliner(self) -> None:
        from src.worker.main import create_worker_components

        settings = Settings()
        settings.pipeline.entity_extraction_mode = "llm"

        with (
            patch("src.worker.main.create_async_driver") as mock_create,
            patch("src.worker.main.LiteLLMClient"),
            patch("src.worker.main.load_gliner_model") as mock_load,
            patch("src.worker.main.GeminiImageGenerator"),
        ):
            mock_create.return_value = MagicMock()
            create_worker_components(settings)

            mock_load.assert_not_called()

    def test_falls_back_to_llm_when_gliner_load_fails(self) -> None:
        from src.worker.main import create_worker_components

        settings = Settings()

        with (
            patch("src.worker.main.create_async_driver") as mock_create,
            patch("src.worker.main.LiteLLMClient"),
            patch("src.worker.main.load_gliner_model") as mock_load,
            patch("src.worker.main.GeminiImageGenerator"),
        ):
            mock_create.return_value = MagicMock()
            mock_load.side_effect = Exception("Model not found")
            components = create_worker_components(settings)

            assert components["worker"] is not None


class TestCreatePipelineDispatcher:
    def test_creates_dispatcher_with_five_stages_without_image_gen(self) -> None:
        from src.worker.main import create_pipeline_dispatcher

        signal_repo = MagicMock()
        dead_letter_repo = MagicMock()
        content_fetching_service = MagicMock()
        structuring_service = MagicMock()
        entity_service = MagicMock()
        graph_service = MagicMock()
        implications_service = MagicMock()

        dispatcher = create_pipeline_dispatcher(
            signal_repo=signal_repo,
            dead_letter_repo=dead_letter_repo,
            content_fetching_service=content_fetching_service,
            structuring_service=structuring_service,
            entity_service=entity_service,
            graph_service=graph_service,
            implications_service=implications_service,
        )

        assert ProcessingStatus.PENDING in dispatcher._stage_functions
        assert ProcessingStatus.EXTRACTED in dispatcher._stage_functions
        assert ProcessingStatus.STRUCTURED in dispatcher._stage_functions
        assert ProcessingStatus.ENTITIES_RESOLVED in dispatcher._stage_functions
        assert ProcessingStatus.GRAPH_LINKED in dispatcher._stage_functions
        assert ProcessingStatus.IMPLICATIONS_ENRICHED not in dispatcher._stage_functions

    def test_creates_dispatcher_with_six_stages_when_image_gen_provided(self) -> None:
        from src.worker.main import create_pipeline_dispatcher

        image_generation_service = MagicMock()

        dispatcher = create_pipeline_dispatcher(
            signal_repo=MagicMock(),
            dead_letter_repo=MagicMock(),
            content_fetching_service=MagicMock(),
            structuring_service=MagicMock(),
            entity_service=MagicMock(),
            graph_service=MagicMock(),
            implications_service=MagicMock(),
            image_generation_service=image_generation_service,
        )

        assert ProcessingStatus.IMPLICATIONS_ENRICHED in dispatcher._stage_functions
        stage_fn = dispatcher._stage_functions[ProcessingStatus.IMPLICATIONS_ENRICHED]
        assert stage_fn == image_generation_service.process

    def test_pending_stage_calls_content_fetching_service(self) -> None:
        from src.worker.main import create_pipeline_dispatcher

        content_fetching_service = MagicMock()

        dispatcher = create_pipeline_dispatcher(
            signal_repo=MagicMock(),
            dead_letter_repo=MagicMock(),
            content_fetching_service=content_fetching_service,
            structuring_service=MagicMock(),
            entity_service=MagicMock(),
            graph_service=MagicMock(),
            implications_service=MagicMock(),
        )

        stage_fn = dispatcher._stage_functions[ProcessingStatus.PENDING]
        assert stage_fn == content_fetching_service.process

    def test_extracted_stage_calls_structuring_service(self) -> None:
        from src.worker.main import create_pipeline_dispatcher

        structuring_service = MagicMock()

        dispatcher = create_pipeline_dispatcher(
            signal_repo=MagicMock(),
            dead_letter_repo=MagicMock(),
            content_fetching_service=MagicMock(),
            structuring_service=structuring_service,
            entity_service=MagicMock(),
            graph_service=MagicMock(),
            implications_service=MagicMock(),
        )

        stage_fn = dispatcher._stage_functions[ProcessingStatus.EXTRACTED]
        assert stage_fn == structuring_service.process

    def test_structured_stage_calls_entity_service(self) -> None:
        from src.worker.main import create_pipeline_dispatcher

        entity_service = MagicMock()

        dispatcher = create_pipeline_dispatcher(
            signal_repo=MagicMock(),
            dead_letter_repo=MagicMock(),
            content_fetching_service=MagicMock(),
            structuring_service=MagicMock(),
            entity_service=entity_service,
            graph_service=MagicMock(),
            implications_service=MagicMock(),
        )

        stage_fn = dispatcher._stage_functions[ProcessingStatus.STRUCTURED]
        assert stage_fn == entity_service.process


class TestCreatePollingWorker:
    def test_creates_worker_with_poll_interval_from_settings(self) -> None:
        from src.worker.main import create_polling_worker

        dispatcher = MagicMock()
        signal_repo = MagicMock()
        worker_settings = WorkerSettings(poll_interval_seconds=5.0)

        worker = create_polling_worker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            worker_settings=worker_settings,
        )

        assert worker._poll_interval == 5.0

    def test_creates_worker_with_dispatcher(self) -> None:
        from src.worker.main import create_polling_worker

        dispatcher = MagicMock()
        signal_repo = MagicMock()
        worker_settings = WorkerSettings()

        worker = create_polling_worker(
            signal_repo=signal_repo,
            dispatcher=dispatcher,
            worker_settings=worker_settings,
        )

        assert worker._dispatcher is dispatcher


class TestRun:
    async def test_calls_ensure_schema_before_worker_run(self) -> None:
        from src.worker.main import run

        call_order: list[str] = []

        mock_ensure_schema = AsyncMock(
            side_effect=lambda _: call_order.append("ensure_schema")
        )
        mock_worker = MagicMock()
        mock_worker.run = AsyncMock(
            side_effect=lambda: call_order.append("worker_run")
        )
        mock_worker.request_shutdown = MagicMock()

        mock_driver = MagicMock()
        mock_driver.close = AsyncMock()

        mock_http_client = MagicMock()
        mock_http_client.aclose = AsyncMock()

        mock_components = {
            "driver": mock_driver,
            "worker": mock_worker,
            "http_client": mock_http_client,
        }

        mock_settings = MagicMock()
        mock_settings.log_level = "INFO"

        with (
            patch("src.worker.main.Settings", return_value=mock_settings),
            patch("src.worker.main.create_worker_components", return_value=mock_components),
            patch("src.worker.main.ensure_schema", mock_ensure_schema),
            patch("asyncio.get_running_loop") as mock_loop,
        ):
            mock_loop.return_value.add_signal_handler = MagicMock()
            await run()

        mock_ensure_schema.assert_called_once_with(mock_driver)
        assert call_order == ["ensure_schema", "worker_run"]

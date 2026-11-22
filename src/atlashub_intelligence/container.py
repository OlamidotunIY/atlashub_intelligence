from dataclasses import dataclass

from elasticsearch import AsyncElasticsearch
from redis.asyncio import Redis

from atlashub_intelligence.modules.actions.application.use_cases import (
    AgentActionProposerAdapter,
    ApproveActionProposalUseCase,
    ExecuteApprovedActionUseCase,
    ListActionProposalsUseCase,
    ProposeActionUseCase,
    RejectActionProposalUseCase,
)
from atlashub_intelligence.modules.actions.domain.policies import (
    ActionRiskPolicy,
    ApprovalGatePolicy,
    DryRunPreviewBuilder,
)
from atlashub_intelligence.modules.actions.domain.ports import ActionProposalStorePort
from atlashub_intelligence.modules.actions.infrastructure.persistence import (
    InMemoryActionProposalStore,
)
from atlashub_intelligence.modules.agent.application.use_cases import (
    RunAgentTurnUseCase,
    StreamAgentTurnUseCase,
)
from atlashub_intelligence.modules.agent.domain.policies import (
    ArgumentSanitizer,
    EvidenceGroundingPolicy,
    IntentClassifier,
    PromptDifficultyEvaluator,
    ToolArgumentValidator,
)
from atlashub_intelligence.modules.agent.infrastructure.context import BackendContextBuilder
from atlashub_intelligence.modules.agent.infrastructure.memory import RollingConversationSummarizer
from atlashub_intelligence.modules.agent.infrastructure.prompts import AtlasPromptBuilder
from atlashub_intelligence.modules.agent.infrastructure.tools import BackendToolRegistry
from atlashub_intelligence.modules.forecasting.application.use_cases import (
    DetectBehaviourAnomalyUseCase,
    DetectBusinessTrendUseCase,
    EvaluateModelDriftUseCase,
    PredictFinancingRiskUseCase,
    RunDemandForecastUseCase,
)
from atlashub_intelligence.modules.forecasting.domain.policies import (
    FeatureSchemaValidator,
    ModelDriftPolicy,
)
from atlashub_intelligence.modules.forecasting.domain.ports import (
    ForecastingEnginePort,
    ForecastModelRegistryPort,
)
from atlashub_intelligence.modules.forecasting.infrastructure.engines import (
    StatisticalForecastingEngine,
)
from atlashub_intelligence.modules.forecasting.infrastructure.registry import (
    InMemoryForecastModelRegistry,
)
from atlashub_intelligence.modules.knowledge.application.use_cases import (
    AgentKnowledgeRetrieverAdapter,
    DeleteKnowledgeDocumentUseCase,
    IngestKnowledgeDocumentUseCase,
    RetrieveKnowledgeContextUseCase,
)
from atlashub_intelligence.modules.knowledge.domain.policies import (
    KnowledgeInjectionGuard,
    MarkdownKnowledgeChunker,
)
from atlashub_intelligence.modules.knowledge.domain.ports import (
    EmbeddingPort,
    KnowledgeStorePort,
)
from atlashub_intelligence.modules.knowledge.infrastructure.elasticsearch import (
    InMemoryKnowledgeStore,
)
from atlashub_intelligence.modules.knowledge.infrastructure.embeddings import (
    DeterministicHashEmbedding,
)
from atlashub_intelligence.modules.speaker_risk.application.use_cases import (
    EnrollVoiceProfileUseCase,
    EvaluateSpeakerRiskUseCase,
    RevokeVoiceProfileUseCase,
)
from atlashub_intelligence.modules.speaker_risk.domain.policies import SpeakerRiskPolicy
from atlashub_intelligence.modules.speaker_risk.domain.ports import (
    SpeakerSignalExtractorPort,
    VoiceProfileStorePort,
)
from atlashub_intelligence.modules.speaker_risk.infrastructure.adapters import (
    DeterministicAcousticSignalExtractor,
)
from atlashub_intelligence.modules.speaker_risk.infrastructure.persistence import (
    InMemoryEncryptedVoiceProfileStore,
)
from atlashub_intelligence.modules.voice.application.use_cases import (
    RunVoiceTurnUseCase,
    StreamVoiceSessionUseCase,
)
from atlashub_intelligence.modules.voice.domain.policies import VoiceAudioValidator
from atlashub_intelligence.modules.voice.domain.ports import (
    SpeechToTextPort,
    TextToSpeechPort,
)
from atlashub_intelligence.modules.voice.infrastructure.providers import (
    build_stt_provider,
    build_tts_provider,
)
from atlashub_intelligence.shared.infrastructure.clients import JavaToolGatewayClient
from atlashub_intelligence.shared.infrastructure.config import Settings
from atlashub_intelligence.shared.infrastructure.llm import TieredLLMRouter, build_llm_router
from atlashub_intelligence.shared.infrastructure.observability import MetricsCollector
from atlashub_intelligence.shared.infrastructure.security import (
    InMemoryReplayStore,
    PrincipalContextVerifier,
    ServiceAuthManager,
)


@dataclass
class AppContainer:
    """Top-level composition root wiring shared infrastructure ports and capability modules."""

    settings: Settings
    service_auth: ServiceAuthManager
    principal_context_verifier: PrincipalContextVerifier
    llm_router: TieredLLMRouter
    backend_client: JavaToolGatewayClient
    metrics: MetricsCollector
    knowledge_embedder: EmbeddingPort
    knowledge_store: KnowledgeStorePort
    ingest_knowledge_document: IngestKnowledgeDocumentUseCase
    retrieve_knowledge_context: RetrieveKnowledgeContextUseCase
    delete_knowledge_document: DeleteKnowledgeDocumentUseCase
    knowledge_retriever: AgentKnowledgeRetrieverAdapter
    action_store: ActionProposalStorePort
    propose_action: ProposeActionUseCase
    approve_action_proposal: ApproveActionProposalUseCase
    reject_action_proposal: RejectActionProposalUseCase
    execute_approved_action: ExecuteApprovedActionUseCase
    list_action_proposals: ListActionProposalsUseCase
    action_proposer: AgentActionProposerAdapter
    forecast_model_registry: ForecastModelRegistryPort
    forecasting_engine: ForecastingEnginePort
    run_demand_forecast: RunDemandForecastUseCase
    detect_business_trend: DetectBusinessTrendUseCase
    detect_behaviour_anomaly: DetectBehaviourAnomalyUseCase
    predict_financing_risk: PredictFinancingRiskUseCase
    evaluate_model_drift: EvaluateModelDriftUseCase
    run_agent_turn: RunAgentTurnUseCase
    stream_agent_turn: StreamAgentTurnUseCase
    voice_profile_store: VoiceProfileStorePort
    speaker_signal_extractor: SpeakerSignalExtractorPort
    enroll_voice_profile: EnrollVoiceProfileUseCase
    evaluate_speaker_risk: EvaluateSpeakerRiskUseCase
    revoke_voice_profile: RevokeVoiceProfileUseCase
    stt_provider: SpeechToTextPort
    tts_provider: TextToSpeechPort
    run_voice_turn: RunVoiceTurnUseCase
    stream_voice_session: StreamVoiceSessionUseCase
    redis_client: Redis | None = None
    es_client: AsyncElasticsearch | None = None

    @classmethod
    def build(cls, settings: Settings) -> "AppContainer":
        service_auth = ServiceAuthManager(settings, replay_store=InMemoryReplayStore())
        principal_context_verifier = PrincipalContextVerifier(settings)
        llm_router = build_llm_router(settings)
        backend_client = JavaToolGatewayClient(settings=settings, auth_manager=service_auth)
        metrics = MetricsCollector()

        knowledge_embedder: EmbeddingPort = DeterministicHashEmbedding(dims=256)
        knowledge_store: KnowledgeStorePort = InMemoryKnowledgeStore()
        chunker = MarkdownKnowledgeChunker()
        injection_guard = KnowledgeInjectionGuard()

        ingest_knowledge_document = IngestKnowledgeDocumentUseCase(
            store=knowledge_store,
            embedder=knowledge_embedder,
            chunker=chunker,
        )
        retrieve_knowledge_context = RetrieveKnowledgeContextUseCase(
            store=knowledge_store,
            embedder=knowledge_embedder,
            injection_guard=injection_guard,
        )
        delete_knowledge_document = DeleteKnowledgeDocumentUseCase(store=knowledge_store)
        knowledge_retriever = AgentKnowledgeRetrieverAdapter(
            retrieve_use_case=retrieve_knowledge_context,
            injection_guard=injection_guard,
        )

        action_store: ActionProposalStorePort = InMemoryActionProposalStore()
        gate_policy = ApprovalGatePolicy()
        propose_action = ProposeActionUseCase(
            store=action_store,
            risk_policy=ActionRiskPolicy(),
            preview_builder=DryRunPreviewBuilder(),
            sanitizer=ArgumentSanitizer(),
            validator=ToolArgumentValidator(),
        )
        execute_approved_action = ExecuteApprovedActionUseCase(
            store=action_store,
            backend_client=backend_client,
            gate_policy=gate_policy,
        )
        approve_action_proposal = ApproveActionProposalUseCase(
            store=action_store,
            execute_use_case=execute_approved_action,
            gate_policy=gate_policy,
        )
        reject_action_proposal = RejectActionProposalUseCase(
            store=action_store,
            gate_policy=gate_policy,
        )
        list_action_proposals = ListActionProposalsUseCase(store=action_store)
        action_proposer = AgentActionProposerAdapter(propose_use_case=propose_action)

        forecast_model_registry: ForecastModelRegistryPort = InMemoryForecastModelRegistry()
        forecasting_engine: ForecastingEnginePort = StatisticalForecastingEngine()
        schema_validator = FeatureSchemaValidator()
        run_demand_forecast = RunDemandForecastUseCase(
            registry=forecast_model_registry,
            engine=forecasting_engine,
            validator=schema_validator,
        )
        detect_business_trend = DetectBusinessTrendUseCase(
            registry=forecast_model_registry,
            engine=forecasting_engine,
            validator=schema_validator,
        )
        detect_behaviour_anomaly = DetectBehaviourAnomalyUseCase(
            registry=forecast_model_registry,
            engine=forecasting_engine,
            validator=schema_validator,
        )
        predict_financing_risk = PredictFinancingRiskUseCase(
            registry=forecast_model_registry,
            engine=forecasting_engine,
            validator=schema_validator,
        )
        evaluate_model_drift = EvaluateModelDriftUseCase(
            registry=forecast_model_registry,
            drift_policy=ModelDriftPolicy(),
        )

        context_builder = BackendContextBuilder(backend_client=backend_client)
        tool_registry = BackendToolRegistry(
            backend_client=backend_client,
            sanitizer=ArgumentSanitizer(),
            validator=ToolArgumentValidator(),
        )
        prompt_builder = AtlasPromptBuilder()
        summarizer = RollingConversationSummarizer()

        run_agent_turn = RunAgentTurnUseCase(
            llm_router=llm_router,
            context_builder=context_builder,
            tool_registry=tool_registry,
            prompt_builder=prompt_builder,
            summarizer=summarizer,
            intent_classifier=IntentClassifier(),
            difficulty_evaluator=PromptDifficultyEvaluator(),
            grounding_policy=EvidenceGroundingPolicy(),
            knowledge_retriever=knowledge_retriever,
            action_proposer=action_proposer,
        )
        stream_agent_turn = StreamAgentTurnUseCase(run_turn_use_case=run_agent_turn)

        voice_profile_store: VoiceProfileStorePort = InMemoryEncryptedVoiceProfileStore(
            encryption_secret=settings.ai_principal_context_secret.get_secret_value()
        )
        speaker_signal_extractor: SpeakerSignalExtractorPort = (
            DeterministicAcousticSignalExtractor()
        )
        speaker_risk_policy = SpeakerRiskPolicy()
        enroll_voice_profile = EnrollVoiceProfileUseCase(
            store=voice_profile_store,
            extractor=speaker_signal_extractor,
            policy=speaker_risk_policy,
        )
        evaluate_speaker_risk = EvaluateSpeakerRiskUseCase(
            store=voice_profile_store,
            extractor=speaker_signal_extractor,
            policy=speaker_risk_policy,
        )
        revoke_voice_profile = RevokeVoiceProfileUseCase(store=voice_profile_store)

        stt_provider = build_stt_provider(settings)
        tts_provider = build_tts_provider(settings)
        audio_validator = VoiceAudioValidator()
        run_voice_turn = RunVoiceTurnUseCase(
            stt_provider=stt_provider,
            tts_provider=tts_provider,
            run_agent_turn=run_agent_turn,
            speaker_risk_evaluator=evaluate_speaker_risk,
            audio_validator=audio_validator,
        )
        stream_voice_session = StreamVoiceSessionUseCase(
            stt_provider=stt_provider,
            tts_provider=tts_provider,
            stream_agent_turn=stream_agent_turn,
            speaker_risk_evaluator=evaluate_speaker_risk,
            audio_validator=audio_validator,
        )

        return cls(
            settings=settings,
            service_auth=service_auth,
            principal_context_verifier=principal_context_verifier,
            llm_router=llm_router,
            backend_client=backend_client,
            metrics=metrics,
            knowledge_embedder=knowledge_embedder,
            knowledge_store=knowledge_store,
            ingest_knowledge_document=ingest_knowledge_document,
            retrieve_knowledge_context=retrieve_knowledge_context,
            delete_knowledge_document=delete_knowledge_document,
            knowledge_retriever=knowledge_retriever,
            action_store=action_store,
            propose_action=propose_action,
            approve_action_proposal=approve_action_proposal,
            reject_action_proposal=reject_action_proposal,
            execute_approved_action=execute_approved_action,
            list_action_proposals=list_action_proposals,
            action_proposer=action_proposer,
            forecast_model_registry=forecast_model_registry,
            forecasting_engine=forecasting_engine,
            run_demand_forecast=run_demand_forecast,
            detect_business_trend=detect_business_trend,
            detect_behaviour_anomaly=detect_behaviour_anomaly,
            predict_financing_risk=predict_financing_risk,
            evaluate_model_drift=evaluate_model_drift,
            run_agent_turn=run_agent_turn,
            stream_agent_turn=stream_agent_turn,
            voice_profile_store=voice_profile_store,
            speaker_signal_extractor=speaker_signal_extractor,
            enroll_voice_profile=enroll_voice_profile,
            evaluate_speaker_risk=evaluate_speaker_risk,
            revoke_voice_profile=revoke_voice_profile,
            stt_provider=stt_provider,
            tts_provider=tts_provider,
            run_voice_turn=run_voice_turn,
            stream_voice_session=stream_voice_session,
        )

    def swap_knowledge_store(self, store: KnowledgeStorePort) -> None:
        """Rebinds the active knowledge store across all knowledge and agent use cases."""
        injection_guard = KnowledgeInjectionGuard()
        self.knowledge_store = store
        self.ingest_knowledge_document = IngestKnowledgeDocumentUseCase(
            store=store,
            embedder=self.knowledge_embedder,
            chunker=MarkdownKnowledgeChunker(),
        )
        self.retrieve_knowledge_context = RetrieveKnowledgeContextUseCase(
            store=store,
            embedder=self.knowledge_embedder,
            injection_guard=injection_guard,
        )
        self.delete_knowledge_document = DeleteKnowledgeDocumentUseCase(store=store)
        self.knowledge_retriever = AgentKnowledgeRetrieverAdapter(
            retrieve_use_case=self.retrieve_knowledge_context,
            injection_guard=injection_guard,
        )
        self.run_agent_turn = RunAgentTurnUseCase(
            llm_router=self.llm_router,
            context_builder=BackendContextBuilder(backend_client=self.backend_client),
            tool_registry=BackendToolRegistry(
                backend_client=self.backend_client,
                sanitizer=ArgumentSanitizer(),
                validator=ToolArgumentValidator(),
            ),
            prompt_builder=AtlasPromptBuilder(),
            summarizer=RollingConversationSummarizer(),
            intent_classifier=IntentClassifier(),
            difficulty_evaluator=PromptDifficultyEvaluator(),
            grounding_policy=EvidenceGroundingPolicy(),
            knowledge_retriever=self.knowledge_retriever,
            action_proposer=self.action_proposer,
        )
        self.stream_agent_turn = StreamAgentTurnUseCase(run_turn_use_case=self.run_agent_turn)
        self.run_voice_turn = RunVoiceTurnUseCase(
            stt_provider=self.stt_provider,
            tts_provider=self.tts_provider,
            run_agent_turn=self.run_agent_turn,
            speaker_risk_evaluator=self.evaluate_speaker_risk,
        )
        self.stream_voice_session = StreamVoiceSessionUseCase(
            stt_provider=self.stt_provider,
            tts_provider=self.tts_provider,
            stream_agent_turn=self.stream_agent_turn,
            speaker_risk_evaluator=self.evaluate_speaker_risk,
        )

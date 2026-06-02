"""Unit tests for the agent's deterministic (no-key) logic paths."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.adapters.enrichment import MockEnrichmentProvider
from app.agent import inbound
from app.agent import copywriter
from app.agent import scheduling
from app.agent.intents import classify_intent, classify_intent_result
from app.cadence.post_event import POST_EVENT
from app.cadence.rules import PRE_EVENT, Ctx
from app.config import Settings
from app.llm import embeddings
from app.llm.embeddings import embed_query
from app.models import (
    CadenceStep,
    Channel,
    Direction,
    Event,
    Intent,
    Lead,
    LeadStatus,
    Message,
    MessageStatus,
    Regua,
    StepStatus,
)


def _step(key):
    return next(s for s in PRE_EVENT if s.key == key)


# --- NLP intent classification (heuristic fallback) ---
def test_intent_confirm():
    assert classify_intent("Sim, confirmo minha presença!") == Intent.confirm


def test_intent_meeting_beats_confirm():
    # "sim" + "reunião": should resolve to meeting interest, not a bare confirm.
    assert classify_intent("Sim, podemos agendar uma reunião?") == Intent.interested_meeting


def test_intent_neutral_ack_stays_other():
    result = classify_intent_result("Recebi, obrigado por avisar.")

    assert result.intent == Intent.other
    assert result.source == "heuristic"


def test_intent_decline_and_unsubscribe():
    assert classify_intent("Infelizmente não vou conseguir ir") == Intent.decline
    assert classify_intent("Quero me descadastrar da lista") == Intent.unsubscribe


def test_intent_live_error_falls_back_to_heuristic(monkeypatch):
    import app.agent.intents as intents

    monkeypatch.setattr(intents.llm, "live", True)

    def broken_structured(*args, **kwargs):
        raise RuntimeError("rate limit")

    monkeypatch.setattr(intents.llm, "structured", broken_structured)

    assert classify_intent("Sim") == Intent.confirm


def test_intent_result_can_force_live_path(monkeypatch):
    import app.agent.intents as intents

    monkeypatch.setattr(intents.llm, "live", True)
    monkeypatch.setattr(intents.llm, "structured", lambda *_args, **_kwargs: {"intent": "decline"})

    result = classify_intent_result("SIM", force_llm=True, strict_live=True)

    assert result.intent == Intent.decline
    assert result.source == "llm"


# --- Enrichment inference ---
def test_enrichment_infers_sector_and_seniority():
    raw = MockEnrichmentProvider().fetch(
        name="Marina Alves", email="m@bancoorion.com.br", company="Banco Órion", role="CISO"
    )
    assert raw["sector"] == "financial"
    assert raw["seniority"] == "c-level"
    assert "ISO 27001" in raw["interest_signals"]


# --- Embeddings fallback ---
def test_embeddings_dim_and_determinism(monkeypatch):
    monkeypatch.setattr(embeddings, "settings", Settings(_env_file=None, gemini_api_key=None))
    monkeypatch.setattr(embeddings, "_gemini_unavailable", False)

    v1 = embed_query("priorização de risco por IA")
    v2 = embed_query("priorização de risco por IA")
    assert len(v1) == 3072
    assert v1 == v2  # deterministic


def test_embeddings_live_error_falls_back_to_hash(monkeypatch):
    monkeypatch.setattr(embeddings, "settings", Settings(_env_file=None, gemini_api_key="key"))
    monkeypatch.setattr(embeddings, "_gemini_unavailable", False)
    monkeypatch.setattr(embeddings, "_gemini_embed_once", lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("rate limit")))

    vector = embeddings.embed_query("priorização de risco por IA")

    assert len(vector) == 3072
    assert embeddings._gemini_unavailable is True


# --- Cadence branch logic (the anti-no-show nudge) ---
def test_nudge_only_for_non_opener():
    nudge = _step("pre_why_nudge_wa")
    lead = Lead(confirmed=False)

    opened_msg = Message(step_key="pre_why_matters")
    opened_msg.opened_at = __import__("datetime").datetime.now()
    ctx_opened = Ctx(lead=lead, intel=None, sent={"pre_why_matters": opened_msg})
    assert nudge.send_if(ctx_opened) is False  # opener -> skip

    unopened_msg = Message(step_key="pre_why_matters")
    ctx_unopened = Ctx(lead=lead, intel=None, sent={"pre_why_matters": unopened_msg})
    assert nudge.send_if(ctx_unopened) is True  # non-opener -> send


def test_rsvp_skipped_when_confirmed():
    rsvp = _step("pre_rsvp")
    assert rsvp.send_if(Ctx(lead=Lead(confirmed=True), intel=None, sent={})) is False
    assert rsvp.send_if(Ctx(lead=Lead(confirmed=False), intel=None, sent={})) is True


class _DummySession:
    def __init__(self, scalar_result=None):
        self.scalar_result = scalar_result
        self.added = []
        self.committed = False

    def scalar(self, _stmt):
        return self.scalar_result

    def add(self, obj):
        self.added.append(obj)

    def flush(self):
        pass

    def commit(self):
        self.committed = True


def _lead_with_event() -> Lead:
    now = datetime(2026, 6, 1, 12, tzinfo=timezone.utc)
    event = Event(
        id=1,
        slug="vigil-summit-2026",
        name="Vigil Summit",
        starts_at=now + timedelta(days=7),
        ends_at=now + timedelta(days=7, hours=8),
        location="Hotel Unique",
        capacity=120,
    )
    lead = Lead(
        id=1,
        event_id=1,
        name="Carlos Vinicios",
        email="carlos@example.com",
        phone="+5593991271984",
        company="Banco Atlas",
        role="CEO",
        confirmed=False,
        registered_at=now,
    )
    lead.event = event
    return lead


def _last_regua_message(lead: Lead, step_key: str = "pre_rsvp", regua: Regua = Regua.pre_event) -> Message:
    msg = Message(
        id=10,
        event_id=lead.event_id,
        lead_id=lead.id,
        direction=Direction.outbound,
        channel=Channel.whatsapp,
        status=MessageStatus.delivered,
        regua=regua,
        step_key=step_key,
        body="Responda SIM para confirmar sua presença.",
    )
    lead.messages = [msg]
    return msg


def test_confirm_sends_thanks_and_restores_useful_steps(monkeypatch):
    lead = _lead_with_event()
    last = _last_regua_message(lead)
    future = lead.event.starts_at - timedelta(days=1)
    lead.steps = [
        CadenceStep(step_key="pre_rsvp", regua=Regua.pre_event, channel=Channel.whatsapp,
                    scheduled_for=future, status=StepStatus.pending),
        CadenceStep(step_key="pre_logistics", regua=Regua.pre_event, channel=Channel.whatsapp,
                    scheduled_for=future, status=StepStatus.cancelled),
    ]
    sent = []

    monkeypatch.setattr(inbound, "classify_intent", lambda _text: Intent.confirm)

    def fake_send(*args, **kwargs):
        sent.append({"reply_type": args[3], **kwargs})

    monkeypatch.setattr(inbound, "_send_inbound_reply", fake_send)

    session = _DummySession(last)
    intent = inbound.handle_inbound(session, lead, Channel.whatsapp, "Sim")

    assert intent == Intent.confirm
    assert lead.confirmed is True
    assert lead.confirmed_at is not None
    assert {s.step_key: s.status for s in lead.steps} == {
        "pre_rsvp": StepStatus.skipped,
        "pre_logistics": StepStatus.pending,
    }
    assert sent[0]["reply_type"] == "confirm_thanks"
    assert session.committed is True


def test_decline_sends_one_retry_for_last_regua_message(monkeypatch):
    lead = _lead_with_event()
    lead.confirmed = True
    last = _last_regua_message(lead, "pre_logistics")
    lead.steps = [
        CadenceStep(step_key="pre_day_of", regua=Regua.pre_event, channel=Channel.whatsapp,
                    scheduled_for=lead.event.starts_at, status=StepStatus.pending),
    ]
    sent = []

    monkeypatch.setattr(inbound, "classify_intent", lambda _text: Intent.decline)

    def fake_send(*args, **kwargs):
        sent.append({"reply_type": args[3], **kwargs})

    monkeypatch.setattr(inbound, "_send_inbound_reply", fake_send)

    intent = inbound.handle_inbound(_DummySession(last), lead, Channel.whatsapp, "Não posso ir")

    assert intent == Intent.decline
    assert lead.confirmed is False
    assert lead.confirmed_at is None
    assert lead.steps[0].status == StepStatus.cancelled
    assert sent[0]["reply_type"] == "decline_retry"
    assert sent[0]["last_outbound"] is last


def test_decline_does_not_retry_same_regua_step_twice(monkeypatch):
    lead = _lead_with_event()
    last = _last_regua_message(lead, "pre_logistics")
    lead.messages.append(Message(
        id=11,
        event_id=lead.event_id,
        lead_id=lead.id,
        direction=Direction.outbound,
        channel=Channel.whatsapp,
        status=MessageStatus.delivered,
        step_key="reply_decline_retry",
        meta={"reply_type": "decline_retry", "retry_for_step_key": "pre_logistics"},
    ))
    sent = []

    monkeypatch.setattr(inbound, "classify_intent", lambda _text: Intent.decline)

    def fake_send(*args, **kwargs):
        sent.append({"reply_type": args[3], **kwargs})

    monkeypatch.setattr(inbound, "_send_inbound_reply", fake_send)

    inbound.handle_inbound(_DummySession(last), lead, Channel.whatsapp, "Não vou conseguir")

    assert sent == []


def test_confirm_after_post_event_cta_schedules_meeting(monkeypatch):
    lead = _lead_with_event()
    lead.status = LeadStatus.following_up
    lead.attended = True
    last = _last_regua_message(lead, "post_social_proof", Regua.post_event)
    scheduled = []

    monkeypatch.setattr(inbound, "classify_intent", lambda _text: Intent.confirm)

    def fake_offer(session, got_lead, channel):
        scheduled.append((got_lead.id, channel))
        got_lead.status = LeadStatus.meeting_scheduled

    monkeypatch.setattr(scheduling, "offer_meeting", fake_offer)

    intent = inbound.handle_inbound(_DummySession(last), lead, Channel.whatsapp, "Sim")

    assert intent == Intent.interested_meeting
    assert scheduled == [(lead.id, Channel.whatsapp)]
    assert lead.status == LeadStatus.meeting_scheduled


def test_negative_after_logistics_gets_help_not_cancellation(monkeypatch):
    lead = _lead_with_event()
    lead.confirmed = True
    last = _last_regua_message(lead, "pre_logistics", Regua.pre_event)
    lead.steps = [
        CadenceStep(step_key="pre_day_of", regua=Regua.pre_event, channel=Channel.whatsapp,
                    scheduled_for=lead.event.starts_at, status=StepStatus.pending),
    ]
    sent = []

    monkeypatch.setattr(inbound, "classify_intent", lambda _text: Intent.decline)

    def fake_send(*args, **kwargs):
        sent.append({"reply_type": args[3], **kwargs})

    monkeypatch.setattr(inbound, "_send_inbound_reply", fake_send)

    intent = inbound.handle_inbound(_DummySession(last), lead, Channel.whatsapp, "Não")

    assert intent == Intent.question
    assert lead.confirmed is True
    assert lead.steps[0].status == StepStatus.pending
    assert sent[0]["reply_type"] == "logistics_help"


def test_question_routes_to_inbound_reply_with_the_actual_text(monkeypatch):
    # A question must be answered via the inbound-reply path, which forwards the
    # lead's actual text to the model — not the old _send_reply path that pitched
    # over the question.
    lead = _lead_with_event()
    last = _last_regua_message(lead)
    sent = []

    monkeypatch.setattr(inbound, "classify_intent", lambda _text: Intent.question)

    def fake_inbound_send(*args, **kwargs):
        sent.append({"reply_type": args[3], **kwargs})

    monkeypatch.setattr(inbound, "_send_inbound_reply", fake_inbound_send)

    intent = inbound.handle_inbound(_DummySession(last), lead, Channel.whatsapp, "Tem estacionamento?")

    assert intent == Intent.question
    assert sent[0]["reply_type"] == "question"
    assert sent[0]["inbound_text"] == "Tem estacionamento?"


def test_question_stub_refuses_offtopic_and_answers_event_related():
    lead = _lead_with_event()
    # Event-related question → answers with what we know, no refusal.
    _subj, body = copywriter._inbound_stub(
        "question", lead, lead.event, Channel.whatsapp, "", "Tem estacionamento no local?"
    )
    assert "não consigo ajudar" not in body.lower()
    assert lead.event.location in body

    # Off-topic question → polite refusal + redirect to the event.
    _subj, off = copywriter._inbound_stub(
        "question", lead, lead.event, Channel.whatsapp, "", "Qual sua opinião sobre futebol?"
    )
    assert "não consigo ajudar" in off.lower()


def test_decline_after_post_event_cta_closes_without_retry(monkeypatch):
    lead = _lead_with_event()
    lead.status = LeadStatus.following_up
    lead.attended = True
    last = _last_regua_message(lead, "post_social_proof", Regua.post_event)
    lead.steps = [
        CadenceStep(step_key="post_last_call", regua=Regua.post_event, channel=Channel.email,
                    scheduled_for=lead.event.ends_at + timedelta(days=7), status=StepStatus.pending),
    ]
    sent = []

    monkeypatch.setattr(inbound, "classify_intent", lambda _text: Intent.decline)

    def fake_send(*args, **kwargs):
        sent.append({"reply_type": args[3], **kwargs})

    monkeypatch.setattr(inbound, "_send_inbound_reply", fake_send)

    intent = inbound.handle_inbound(_DummySession(last), lead, Channel.whatsapp, "Não, não gostaria")

    assert intent == Intent.decline
    assert lead.status == LeadStatus.closed_lost
    assert lead.steps[0].status == StepStatus.cancelled
    assert sent[0]["reply_type"] == "decline_ack"


def test_post_event_generation_blocks_future_event_language(monkeypatch):
    lead = _lead_with_event()
    lead.attended = True
    step = next(s for s in POST_EVENT if s.key == "post_connect")

    monkeypatch.setattr(copywriter, "_grounding", lambda *_args, **_kwargs: ("conteúdo pós-evento", ""))
    monkeypatch.setattr(copywriter.llm, "live", True)
    monkeypatch.setattr(
        copywriter.llm,
        "structured",
        lambda *_args, **_kwargs: {
            "subject": "Participe do Summit",
            "body": "Carlos, participe do evento e garanta sua presença. Responda SIM.",
        },
    )

    subject, body = copywriter.generate_message(_DummySession(), lead, lead.event, step)

    assert "participe do evento" not in body.lower()
    assert subject.endswith("próximo passo")
    assert "no Summit ficou claro" in body


def test_whatsapp_generation_enforces_channel_policy(monkeypatch):
    lead = _lead_with_event()
    step = _step("pre_rsvp")

    monkeypatch.setattr(copywriter, "_grounding", lambda *_args, **_kwargs: ("contexto", ""))
    monkeypatch.setattr(copywriter.llm, "live", True)
    monkeypatch.setattr(
        copywriter.llm,
        "structured",
        lambda *_args, **_kwargs: {
            "subject": "Assunto indevido",
            "body": "linha 1\nlinha 2\nlinha 3\nlinha 4\nlinha 5",
        },
    )

    subject, body = copywriter.generate_message(_DummySession(), lead, lead.event, step)

    assert subject == ""
    assert copywriter._line_count(body) <= 4
    assert "Responde *SIM*" in body


def test_email_generation_requires_subject(monkeypatch):
    lead = _lead_with_event()
    step = _step("pre_welcome")

    monkeypatch.setattr(copywriter, "_grounding", lambda *_args, **_kwargs: ("contexto", ""))
    monkeypatch.setattr(copywriter.llm, "live", True)
    monkeypatch.setattr(
        copywriter.llm,
        "structured",
        lambda *_args, **_kwargs: {"subject": "", "body": "Corpo ok, mas sem assunto."},
    )

    subject, body = copywriter.generate_message(_DummySession(), lead, lead.event, step)

    assert subject
    assert "Inscrição confirmada no Vigil Summit" == subject
    assert "inscrição confirmada" in body


def test_meeting_confirmation_requires_real_slot(monkeypatch):
    lead = _lead_with_event()
    slot = datetime(2026, 6, 10, 10, tzinfo=timezone.utc)
    step = copywriter.Step(
        key="meeting_confirm",
        regua=Regua.post_event,
        channel=Channel.whatsapp,
        anchor="event_end",
        offset=timedelta(0),
        objective="Confirmar a reunião agendada e antecipar o foco da conversa.",
    )

    monkeypatch.setattr(copywriter, "_grounding", lambda *_args, **_kwargs: ("contexto", ""))
    monkeypatch.setattr(copywriter.llm, "live", True)
    monkeypatch.setattr(
        copywriter.llm,
        "structured",
        lambda *_args, **_kwargs: {"subject": "", "body": "Reunião confirmada. Até lá!"},
    )

    _subject, body = copywriter.generate_message(
        _DummySession(),
        lead,
        lead.event,
        step,
        runtime_context={"meeting_scheduled_for": slot},
    )

    assert "10/06/2026 às 10h00" in body


def test_meeting_confirmation_does_not_ask_for_confirmation(monkeypatch):
    lead = _lead_with_event()
    slot = datetime(2026, 6, 10, 10, tzinfo=timezone.utc)
    step = copywriter.Step(
        key="meeting_confirm",
        regua=Regua.post_event,
        channel=Channel.whatsapp,
        anchor="event_end",
        offset=timedelta(0),
        objective="Confirmar a reunião agendada e antecipar o foco da conversa.",
    )

    monkeypatch.setattr(copywriter, "_grounding", lambda *_args, **_kwargs: ("contexto", ""))
    monkeypatch.setattr(copywriter.llm, "live", True)
    monkeypatch.setattr(
        copywriter.llm,
        "structured",
        lambda *_args, **_kwargs: {
            "subject": "",
            "body": "Carlos, pode confirmar presença na reunião agendada para 10/06/2026 às 10h00?",
        },
    )

    result = copywriter.generate_message_result(
        _DummySession(),
        lead,
        lead.event,
        step,
        runtime_context={"meeting_scheduled_for": slot},
    )

    assert "pode confirmar" not in result.body.lower()
    assert "10/06/2026 às 10h00" in result.body
    assert result.meta["copy_source"] == "fallback:validation"
    assert "meeting_confirm_asks_for_confirmation" in result.meta["copy_validation_reasons"]


def test_day_of_blocks_speaker_role_hallucination(monkeypatch):
    lead = _lead_with_event()
    step = _step("pre_day_of")

    monkeypatch.setattr(copywriter, "_grounding", lambda *_args, **_kwargs: ("contexto", ""))
    monkeypatch.setattr(copywriter.llm, "live", True)
    monkeypatch.setattr(
        copywriter.llm,
        "structured",
        lambda *_args, **_kwargs: {
            "subject": "",
            "body": "Carlos, o Summit é hoje às 09h no Hotel Unique. Sua keynote está na abertura.",
        },
    )

    result = copywriter.generate_message_result(_DummySession(), lead, lead.event, step)

    assert "keynote" not in result.body.lower()
    assert result.meta["copy_source"] == "fallback:validation"
    assert "unsupported_lead_role_claim" in result.meta["copy_validation_reasons"]


def test_post_thanks_blocks_commercial_cta(monkeypatch):
    lead = _lead_with_event()
    lead.attended = True
    step = next(s for s in POST_EVENT if s.key == "post_thanks")

    monkeypatch.setattr(copywriter, "_grounding", lambda *_args, **_kwargs: ("contexto", ""))
    monkeypatch.setattr(copywriter.llm, "live", True)
    monkeypatch.setattr(
        copywriter.llm,
        "structured",
        lambda *_args, **_kwargs: {
            "subject": "Recap do Summit",
            "body": "Carlos, obrigado por participar. Posso agendar um assessment de 30 minutos?",
        },
    )

    result = copywriter.generate_message_result(_DummySession(), lead, lead.event, step)

    assert "assessment" not in result.body.lower()
    assert result.meta["copy_source"] == "fallback:validation"
    assert "post_thanks_commercial_cta_forbidden" in result.meta["copy_validation_reasons"]


def test_decline_retry_blocks_side_cta(monkeypatch):
    lead = _lead_with_event()
    last = _last_regua_message(lead, "pre_rsvp")

    monkeypatch.setattr(copywriter, "_grounding_for_inbound", lambda *_args, **_kwargs: ("contexto", ""))
    monkeypatch.setattr(copywriter.llm, "live", True)
    monkeypatch.setattr(
        copywriter.llm,
        "structured",
        lambda *_args, **_kwargs: {
            "subject": "",
            "body": "Carlos, entendo. Vale 5 minutos do seu dia? Posso manter sua vaga?",
        },
    )

    result = copywriter.generate_inbound_reply_result(
        _DummySession(),
        lead,
        Channel.whatsapp,
        "decline_retry",
        inbound_text="não vou",
        last_outbound=last,
    )

    assert "5 minutos" not in result.body.lower()
    assert result.meta["copy_source"] == "fallback:validation"
    assert "decline_retry_multiple_questions" in result.meta["copy_validation_reasons"]


def test_copy_result_records_llm_source(monkeypatch):
    lead = _lead_with_event()
    step = _step("pre_rsvp")

    monkeypatch.setattr(copywriter, "_grounding", lambda *_args, **_kwargs: ("contexto", ""))
    monkeypatch.setattr(copywriter.llm, "live", True)
    monkeypatch.setattr(
        copywriter.llm,
        "structured",
        lambda *_args, **_kwargs: {
            "subject": "",
            "body": "Carlos, pelo foco do Banco Atlas em postura de segurança, mantenho sua vaga no Summit? Responde SIM.",
        },
    )

    result = copywriter.generate_message_result(_DummySession(), lead, lead.event, step)

    assert result.meta["copy_source"] == "llm"
    assert result.meta["llm_provider"]


def test_post_event_meeting_slot_is_after_event_end():
    lead = _lead_with_event()
    lead.status = LeadStatus.attended
    lead.event.ends_at = datetime(2026, 6, 8, 18, tzinfo=timezone.utc)
    lead.event.clock_now = datetime(2026, 6, 1, 12, tzinfo=timezone.utc)

    anchor = scheduling._meeting_anchor_now(lead)
    slot = scheduling._next_slot(anchor)

    assert anchor == lead.event.ends_at
    assert slot > lead.event.ends_at

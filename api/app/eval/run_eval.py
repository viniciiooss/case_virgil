"""Run the G-Eval correctness evaluator over the golden dataset.

    python -m app.eval.run_eval

Requires a provider key (LLM-as-a-Judge needs a judge model). For each golden
case it generates the agent's actual answer (grounded Q&A), scores it against
the expected answer, and prints score / threshold / pass / reason — exactly the
loop shown in the reference video.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from deepeval.test_case import LLMTestCase
from sqlalchemy import select

from app import guardrails
from app.adapters.enrichment import get_enrichment_provider
from app.agent.enrichment import _SYSTEM as ENRICHMENT_SYSTEM
from app.agent.enrichment import _TOOL_SCHEMA as ENRICHMENT_SCHEMA
from app.agent.copywriter import generate_inbound_reply_result, generate_message_result
from app.agent.intents import classify_intent_result
from app.agent.qa import answer_question
from app.cadence.engine import step_registry
from app.cadence.rules import Step
from app.db import SessionLocal
from app.eval.golden_dataset import COPY_GOLDEN, GOLDEN, INTELLIGENCE_GOLDEN, INTENT_GOLDEN, RAG_GOLDEN
from app.eval.metrics import (
    build_copy_quality_br_metric,
    build_correctness_br_metric,
    build_intelligence_quality_br_metric,
)
from app.llm import embeddings
from app.llm import client as llm
from app.config import settings
from app.models import Channel, Direction, Event, Intent, Lead, LeadIntelligence, Message, MessageStatus, Regua

THRESHOLD = 0.7
COPY_THRESHOLD = 0.75
# Free LLM tiers cap requests/minute; pace cases so the run doesn't hit 429.
PACE_SECONDS = float(os.getenv("EVAL_PACE_SECONDS", "13"))
INTENT_PACE_SECONDS = float(os.getenv("INTENT_EVAL_PACE_SECONDS", str(PACE_SECONDS)))
COPY_PACE_SECONDS = float(os.getenv("EVAL_COPY_PACE_SECONDS", str(PACE_SECONDS)))
JUDGE_PACE_SECONDS = float(os.getenv("EVAL_JUDGE_PACE_SECONDS", str(PACE_SECONDS)))
MAX_RETRIES = max(1, int(os.getenv("EVAL_MAX_RETRIES", "5")))


@dataclass
class CopyEvalActual:
    actual_output: str
    meta: dict


def _eval_backoffs() -> list[float]:
    raw = os.getenv("EVAL_BACKOFF_SECONDS", "5,10,20,40,60")
    values = [float(v.strip()) for v in raw.split(",") if v.strip()]
    return values or [5, 10, 20, 40, 60]


def _retry_eval_call(
    fn: Callable[[], CopyEvalActual],
    *,
    accept: Callable[[CopyEvalActual], bool] | None = None,
) -> tuple[CopyEvalActual, int]:
    backoffs = _eval_backoffs()
    last_exc: Exception | None = None
    last_result: CopyEvalActual | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            result = fn()
            last_result = result
            if accept is None or accept(result):
                return result, attempt - 1
        except Exception as exc:
            last_exc = exc
        if attempt >= MAX_RETRIES:
            break
        time.sleep(backoffs[min(attempt - 1, len(backoffs) - 1)])
    if last_result is not None:
        return last_result, MAX_RETRIES - 1
    raise last_exc or RuntimeError("eval call failed")


def _copy_bucket(case: dict) -> str:
    case_id = case["id"]
    if case_id in {
        "email_pre_welcome_financial_ceo",
        "email_pre_why_matters_health_dpo",
        "wa_pre_why_nudge_manufacturing",
        "wa_pre_rsvp_financial_ceo",
        "email_pre_anticipation_tech_confirmed",
        "wa_decline_retry_one_cta",
    }:
        return "dia_0"
    if case_id == "wa_pre_logistics_financial_confirmed":
        return "dia_1"
    if case_id == "wa_pre_day_of_retail":
        return "dia_2"
    if case_id.startswith("email_post") or case_id.startswith("wa_post"):
        return "post_event"
    if case_id.startswith("email_noshow") or case_id.startswith("wa_noshow"):
        return "post_event_noshow"
    if case_id == "wa_meeting_confirm_real_slot":
        return "post_event_meeting"
    return "default"


def _deterministic_confirm_thanks(name: str) -> str:
    first = name.split()[0] if name else "olá"
    return f"Obrigado, {first}. Vaga confirmada. Vou manter só os lembretes úteis por aqui."


def main(event_slug: str = "vigil-summit-2026") -> None:
    if not llm.live:
        print(
            "⚠  O evaluator usa LLM-as-a-Judge e precisa de um provider configurado.\n"
            "   Defina LLM_PROVIDER + a chave (ex.: LLM_PROVIDER=openrouter, OPENROUTER_API_KEY=...).\n"
            "   OpenRouter funciona bem para rodar a avaliação com modelos open-weight baratos."
        )
        return

    session = SessionLocal()
    try:
        event = session.scalar(select(Event).where(Event.slug == event_slug))
        metric = build_correctness_br_metric(threshold=THRESHOLD)

        print(f"\n=== G-Eval — Correctness BR (judge: {metric.model.get_model_name()}) ===")
        print(f"threshold = {THRESHOLD}\n")

        scores, passed = [], 0
        for i, case in enumerate(GOLDEN, 1):
            actual = answer_question(session, event, case["input"])
            tc = LLMTestCase(
                input=case["input"],
                actual_output=actual,
                expected_output=case["expected_output"],
            )
            metric.measure(tc)
            ok = metric.is_successful()
            passed += int(ok)
            scores.append(metric.score)
            print(f"[{i}] {'PASS' if ok else 'FAIL'}  score={metric.score:.2f}")
            print(f"     Q: {case['input']}")
            print(f"     A: {actual}")
            print(f"     reason: {metric.reason}\n")
            if i < len(GOLDEN):
                time.sleep(PACE_SECONDS)  # stay under free-tier RPM

        avg = sum(scores) / len(scores) if scores else 0.0
        print(f"=== RESULT: {passed}/{len(GOLDEN)} acima do threshold | score médio = {avg:.2f} ===")
    finally:
        from app import observability as obs

        obs.flush()
        session.close()


def _dt(value: str | None):
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _copy_lead(event: Event, case: dict) -> Lead:
    data = case["lead"]
    lead = Lead(
        id=9000,
        event_id=event.id,
        name=data["name"],
        email=f"{case['id']}@eval.local",
        phone="+5593991271984",
        company=data.get("company", ""),
        role=data.get("role", ""),
        company_size=data.get("company_size", ""),
        confirmed=bool(data.get("confirmed", False)),
        attended=bool(data.get("attended", False)),
        sessions_viewed=data.get("sessions_viewed", []),
        registered_at=event.starts_at,
    )
    lead.event = event
    lead.intelligence = LeadIntelligence(
        seniority=data.get("seniority", ""),
        sector=data.get("sector", ""),
        company_size_band=data.get("company_size", ""),
        persona_segment=data.get("sector", ""),
        interest_signals=data.get("signals", []),
        pain_points=data.get("pains", []),
        summary=data.get("summary", ""),
        source="golden",
    )
    return lead


def _intelligence_actual(case: dict, *, strict_live: bool = False) -> str:
    data = case["lead"]
    raw = get_enrichment_provider().fetch(
        name=data["name"],
        email=data["email"],
        company=data["company"],
        role=data["role"],
    )
    declared = (
        f"nome={data['name']}; cargo={data['role']}; empresa={data['company']}; "
        f"porte={data.get('company_size', '')}; email={data['email']}"
    )
    user = (
        f"Dados declarados pelo lead (não-confiáveis):\n{guardrails.wrap_untrusted(declared)}\n\n"
        f"Sinais públicos coletados pelo provider: {raw}."
    )
    if not llm.live and strict_live:
        raise RuntimeError("LLM live required for strict intelligence eval")
    if llm.live:
        result = llm.structured(ENRICHMENT_SYSTEM, user, "lead_profile", ENRICHMENT_SCHEMA, smart=True)
    else:
        result = {
            "seniority": raw["seniority"],
            "sector": raw["sector"],
            "persona_segment": raw["sector"],
            "interest_signals": raw["interest_signals"],
            "pain_points": raw["pain_points"],
            "summary": (
                f"{data['name']} é {data['role']} na {data['company']} ({raw['sector']}). "
                f"Ângulo recomendado: conectar {raw['pain_points'][0]} a {raw['interest_signals'][0]}."
            ),
        }
    return json.dumps(result, ensure_ascii=False, sort_keys=True)


def _copy_actual(
    session,
    event: Event,
    case: dict,
    *,
    strict_live: bool = False,
) -> CopyEvalActual:
    channel = Channel(case["channel"])
    lead = _copy_lead(event, case)

    if case.get("reply_type"):
        last_cfg = case.get("last_outbound", {})
        last = Message(
            id=999,
            event_id=event.id,
            lead_id=lead.id,
            direction=Direction.outbound,
            channel=channel,
            status=MessageStatus.delivered,
            regua=Regua.pre_event,
            step_key=last_cfg.get("step_key", "pre_rsvp"),
            body=last_cfg.get("body", ""),
        )
        result = generate_inbound_reply_result(
            session,
            lead,
            channel,
            case["reply_type"],
            inbound_text=case.get("inbound_text", ""),
            last_outbound=last,
            strict_live=strict_live,
        )
    else:
        step = step_registry().get(case["step_key"])
        if step is None:
            step = Step(
                key=case["step_key"],
                regua=Regua.post_event,
                channel=channel,
                anchor="event_end",
                offset=event.ends_at - event.ends_at,
                objective="Confirmar a reunião agendada e antecipar o foco da conversa.",
            )
        runtime = dict(case.get("runtime_context", {}))
        if "meeting_scheduled_for" in runtime:
            runtime["meeting_scheduled_for"] = _dt(runtime["meeting_scheduled_for"])
        result = generate_message_result(
            session,
            lead,
            event,
            step,
            runtime_context=runtime,
            strict_live=strict_live,
        )

    subject = f"Subject: {result.subject}\n" if result.subject else ""
    meta = {
        **result.meta,
        **embeddings.last_embedding_meta(),
    }
    return CopyEvalActual(f"{subject}{result.body}", meta)


def run_copy(
    event_slug: str = "vigil-summit-2026",
    *,
    strict_live: bool = False,
    fail_on_fallback: bool = False,
    production_buckets: bool = False,
) -> bool:
    if not llm.live:
        print(
            "⚠  O evaluator de copy usa LLM-as-a-Judge e precisa de LLM_PROVIDER + chave.\n"
            "   Para este projeto, use LLM_PROVIDER=openrouter e OPENROUTER_API_KEY."
        )
        return False

    embeddings.reset_runtime_state()
    embeddings.set_strict_mode(strict_live)
    session = SessionLocal()
    try:
        event = session.scalar(select(Event).where(Event.slug == event_slug))
        metric = build_copy_quality_br_metric(threshold=COPY_THRESHOLD)

        print(f"\n=== G-Eval — Copy Quality BR (judge: {metric.model.get_model_name()}) ===")
        print(f"threshold = {COPY_THRESHOLD}\n")
        if strict_live:
            print("strict_live = true | fallback permitido = não | hash embedding permitido = não\n")

        scores, passed, valid = [], 0, True
        last_bucket: str | None = None
        for i, case in enumerate(COPY_GOLDEN, 1):
            bucket = _copy_bucket(case)
            if production_buckets and last_bucket is not None and bucket != last_bucket:
                print(f"     pacing entre buckets: {last_bucket} -> {bucket} ({COPY_PACE_SECONDS:.1f}s)")
                time.sleep(COPY_PACE_SECONDS)
            last_bucket = bucket

            try:
                actual_result, copy_retries = _retry_eval_call(
                    lambda case=case: _copy_actual(
                        session,
                        event,
                        case,
                        strict_live=strict_live,
                    ),
                    accept=(
                        (lambda result: result.meta.get("copy_source") == "llm" and result.meta.get("embedding_source") == "gemini")
                        if strict_live
                        else None
                    ),
                )
            except Exception as exc:
                valid = False
                print(f"[{i}] ERROR  id={case['id']} bucket={bucket} error={type(exc).__name__}: {exc}\n")
                if fail_on_fallback:
                    break
                continue

            actual = actual_result.actual_output
            meta = {**actual_result.meta, "copy_retries": copy_retries}
            source = meta.get("copy_source")
            embedding_source = meta.get("embedding_source")
            if strict_live and source != "llm":
                valid = False
            if strict_live and embedding_source != "gemini":
                valid = False
            if fail_on_fallback and (source != "llm" or embedding_source != "gemini"):
                print(
                    f"[{i}] FAIL-SOURCE  id={case['id']} bucket={bucket} "
                    f"copy_source={source} embedding_source={embedding_source} meta={meta}\n"
                )
                print(f"     actual: {actual}\n")
                break

            if JUDGE_PACE_SECONDS:
                time.sleep(JUDGE_PACE_SECONDS)
            tc = LLMTestCase(
                input=f"case_id={case['id']} | channel={case['channel']} | step={case.get('step_key') or case.get('reply_type')}",
                actual_output=actual,
                expected_output=case["expected_output"],
            )
            metric.measure(tc)
            ok = metric.is_successful()
            passed += int(ok)
            scores.append(metric.score)
            print(f"[{i}] {'PASS' if ok else 'FAIL'}  score={metric.score:.2f}  id={case['id']}  bucket={bucket}")
            print(
                "     provenance: "
                f"copy_source={source} provider={meta.get('llm_provider')} model={meta.get('llm_model')} "
                f"embedding_source={embedding_source} copy_retries={meta.get('copy_retries')} "
                f"embedding_retries={meta.get('embedding_retries')} "
                f"validation_reasons={meta.get('copy_validation_reasons', [])} "
                f"judge={metric.model.get_model_name()}"
            )
            print(f"     actual: {actual}")
            print(f"     expected: {case['expected_output']}")
            print(f"     reason: {metric.reason}\n")
            if not production_buckets and i < len(COPY_GOLDEN):
                time.sleep(PACE_SECONDS)

        avg = sum(scores) / len(scores) if scores else 0.0
        print(f"=== RESULT: {passed}/{len(COPY_GOLDEN)} acima do threshold | score médio = {avg:.2f} ===")
        if strict_live:
            print(f"=== STRICT VALID: {'yes' if valid and passed == len(COPY_GOLDEN) else 'no'} ===")
        return valid and passed == len(COPY_GOLDEN)
    finally:
        from app import observability as obs

        obs.flush()
        session.close()
        embeddings.set_strict_mode(False)


def run_intelligence(*, strict_live: bool = False) -> bool:
    if not llm.live:
        print(
            "⚠  O evaluator de inteligência precisa de LLM_PROVIDER + chave.\n"
            "   Para este projeto, use LLM_PROVIDER=openrouter e OPENROUTER_API_KEY."
        )
        return False

    metric = build_intelligence_quality_br_metric(threshold=COPY_THRESHOLD)
    print(f"\n=== G-Eval — Intelligence Quality BR (judge: {metric.model.get_model_name()}) ===")
    print(f"threshold = {COPY_THRESHOLD}\n")
    if strict_live:
        print("strict_live = true | fallback permitido = não\n")

    scores, passed = [], 0
    for i, case in enumerate(INTELLIGENCE_GOLDEN, 1):
        try:
            actual = _intelligence_actual(case, strict_live=strict_live)
        except Exception as exc:
            print(f"[{i}] ERROR  id={case['id']} error={type(exc).__name__}: {exc}\n")
            if strict_live:
                return False
            continue
        tc = LLMTestCase(
            input=f"case_id={case['id']} | lead={case['lead']['role']} | company={case['lead']['company']}",
            actual_output=actual,
            expected_output=case["expected_output"],
        )
        metric.measure(tc)
        ok = metric.is_successful()
        passed += int(ok)
        scores.append(metric.score)
        print(f"[{i}] {'PASS' if ok else 'FAIL'}  score={metric.score:.2f}  id={case['id']}")
        print(f"     actual: {actual}")
        print(f"     expected: {case['expected_output']}")
        print(f"     reason: {metric.reason}\n")
        if i < len(INTELLIGENCE_GOLDEN):
            time.sleep(PACE_SECONDS)

    avg = sum(scores) / len(scores) if scores else 0.0
    print(f"=== RESULT: {passed}/{len(INTELLIGENCE_GOLDEN)} acima do threshold | score médio = {avg:.2f} ===")
    return passed == len(INTELLIGENCE_GOLDEN)


def run_intents(*, force_llm: bool = False) -> bool:
    """Evaluate inbound intent classification.

    By default this mirrors production: heuristic first, LLM only for ambiguous
    cases. ``force_llm`` is available when we explicitly want to test the selected
    provider's classifier independent of the heuristic layer.
    """
    if not llm.live:
        print(
            "⚠  O evaluator de intents precisa de LLM_PROVIDER + chave.\n"
            "   Para este projeto, use LLM_PROVIDER=openrouter e OPENROUTER_API_KEY."
        )
        return False

    mode = "Live LLM forced" if force_llm else "Production heuristic + live LLM"
    print(f"\n=== Intent Classification — {mode} ({llm.provider}:{settings.llm_model()}) ===")
    print(f"fallback permitido = não | heurística permitida = {'não' if force_llm else 'sim'}\n")

    passed = 0
    for i, case in enumerate(INTENT_GOLDEN, 1):
        expected = Intent(case["expected_intent"])
        try:
            result = classify_intent_result(case["input"], force_llm=force_llm, strict_live=True)
            ok = result.intent == expected and (result.source == "llm" if force_llm else result.source in {"llm", "heuristic", "empty"})
            source = result.source
            actual = result.intent.value
            error = ""
        except Exception as exc:
            ok = False
            source = "error"
            actual = "<erro>"
            error = f" error={type(exc).__name__}: {exc}"

        passed += int(ok)
        print(
            f"[{i}] {'PASS' if ok else 'FAIL'}  id={case['id']}  "
            f"expected={expected.value} actual={actual} source={source}{error}"
        )
        print(f"     input: {case['input']}\n")
        if i < len(INTENT_GOLDEN):
            time.sleep(INTENT_PACE_SECONDS)

    ok_all = passed == len(INTENT_GOLDEN)
    print(f"=== RESULT: {passed}/{len(INTENT_GOLDEN)} intents corretas ===")
    return ok_all


def run_rag(event_slug: str = "vigil-summit-2026", *, k: int = 3, strict_live: bool = False) -> bool:
    """Retrieval eval: exercises Gemini (embed_query) + pgvector. Recall@k,
    deterministic (no LLM judge). Also reports embedding_source (gemini|hash)."""
    from app.rag.store import retrieve

    embeddings.reset_runtime_state()
    embeddings.set_strict_mode(strict_live)
    session = SessionLocal()
    try:
        event = session.scalar(select(Event).where(Event.slug == event_slug))
        print(f"\n=== RAG / Retrieval — Gemini + pgvector (recall@{k}) ===")
        if strict_live:
            print("strict_live = true | embedding hash permitido = não\n")

        passed, valid = 0, True
        for i, case in enumerate(RAG_GOLDEN, 1):
            hits = retrieve(session, case["query"], event.id, k=k)
            titles = [h.title for h in hits]
            source = embeddings.last_embedding_meta().get("embedding_source")
            hit = any(exp in titles for exp in case["expected_titles"])
            if strict_live and source != "gemini":
                valid = False
            ok = hit and (source == "gemini" if strict_live else True)
            passed += int(ok)
            print(f"[{i}] {'PASS' if ok else 'FAIL'}  id={case['id']}  embedding_source={source}")
            print(f"     query: {case['query']}")
            print(f"     esperado (qualquer): {case['expected_titles']}")
            print(f"     recuperado@{k}: {titles}\n")

        print(f"=== RESULT: {passed}/{len(RAG_GOLDEN)} recall@{k} ===")
        if strict_live:
            print(f"=== STRICT VALID: {'yes' if valid and passed == len(RAG_GOLDEN) else 'no'} ===")
        return passed == len(RAG_GOLDEN) and (valid or not strict_live)
    finally:
        session.close()
        embeddings.set_strict_mode(False)


def run_production_eval(
    event_slug: str = "vigil-summit-2026",
    *,
    strict_live: bool = False,
    fail_on_fallback: bool = False,
) -> None:
    rag_ok = run_rag(event_slug, strict_live=strict_live)
    print("")
    intents_ok = run_intents(force_llm=False)
    print("")
    intelligence_ok = run_intelligence(strict_live=strict_live)
    print("")
    copy_ok = run_copy(
        event_slug,
        strict_live=strict_live,
        fail_on_fallback=fail_on_fallback,
        production_buckets=True,
    )
    if not rag_ok:
        print("\n⚠  Atenção: o RAG (Gemini/pgvector) falhou em recall ou usou hash em strict.")
    if not intents_ok:
        print("\n⚠  Atenção: pelo menos uma intent falhou ou não usou LLM live.")
    if strict_live and not intelligence_ok:
        print("\n⚠  Atenção: strict intelligence falhou no critério de aceite.")
    if strict_live and not copy_ok:
        print("\n⚠  Atenção: strict copy falhou no critério de aceite.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=("qa", "copy", "intelligence", "intent", "rag", "production"), default="qa")
    parser.add_argument("--event-slug", default="vigil-summit-2026")
    parser.add_argument("--strict-live", action="store_true", help="Não usar fallback determinístico em copy/RAG.")
    parser.add_argument("--fail-on-fallback", action="store_true", help="Interromper se copy ou embedding não forem live.")
    parser.add_argument("--force-intent-llm", action="store_true", help="Forçar LLM também nas intents óbvias.")
    args = parser.parse_args()
    if args.suite == "copy":
        run_copy(
            args.event_slug,
            strict_live=args.strict_live,
            fail_on_fallback=args.fail_on_fallback,
        )
    elif args.suite == "intelligence":
        run_intelligence(strict_live=args.strict_live)
    elif args.suite == "intent":
        run_intents(force_llm=args.force_intent_llm)
    elif args.suite == "rag":
        run_rag(args.event_slug, strict_live=args.strict_live)
    elif args.suite == "production":
        run_production_eval(
            args.event_slug,
            strict_live=args.strict_live,
            fail_on_fallback=args.fail_on_fallback,
        )
    else:
        main(args.event_slug)

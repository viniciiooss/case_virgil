"""LangGraph agent graph.

Models a single *agent turn* as an inspectable graph of decisions. The durable
funnel state lives in Postgres; the graph orchestrates what the agent does on a
trigger and writes effects back via the DB session (passed through config, not
serialised into state).

Onboarding turn (on registration):  enrich -> plan_cadence -> END

The same pattern extends to tick/inbound turns; those are driven by the cadence
engine and inbound handler respectively and can be folded in as nodes here.
"""
from __future__ import annotations

from typing import TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app import observability as obs
from app.agent.enrichment import enrich_lead
from app.cadence.engine import plan_pre_event
from app.models import Lead


class TurnState(TypedDict, total=False):
    lead_id: int
    trigger: str
    actions: list[str]


def _session(config: RunnableConfig) -> Session:
    return config["configurable"]["session"]


def _enrich_node(state: TurnState, config: RunnableConfig) -> TurnState:
    session = _session(config)
    lead = session.get(Lead, state["lead_id"])
    with obs.turn("tool.enrichment.profile", {"lead_id": lead.id, "provider": "mock"}):
        intel = enrich_lead(session, lead)
    return {"actions": [*state.get("actions", []), f"enriched:{intel.persona_segment}"]}


def _plan_node(state: TurnState, config: RunnableConfig) -> TurnState:
    session = _session(config)
    lead = session.get(Lead, state["lead_id"])
    with obs.turn("tool.cadence.plan_pre_event", {"lead_id": lead.id}):
        n = plan_pre_event(session, lead)
    return {"actions": [*state.get("actions", []), f"planned_pre_event:{n}"]}


def _build_onboarding_graph():
    builder = StateGraph(TurnState)
    builder.add_node("enrich", _enrich_node)
    builder.add_node("plan", _plan_node)
    builder.add_edge(START, "enrich")
    builder.add_edge("enrich", "plan")
    builder.add_edge("plan", END)
    return builder.compile()


onboarding_graph = _build_onboarding_graph()


def run_onboarding(session: Session, lead: Lead) -> list[str]:
    final = onboarding_graph.invoke(
        {"lead_id": lead.id, "trigger": "registered", "actions": []},
        config={"configurable": {"session": session}},
    )
    return final.get("actions", [])

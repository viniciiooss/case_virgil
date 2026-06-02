"""Declarative cadence rules — the two réguas as data, not code.

A régua is a list of ``Step``s. Each step says *when* to reach out (anchor +
offset), *on which channel*, *whether* to send it for a given lead (``send_if``
branch), and *what the message must accomplish* (``objective`` — the brief the
copywriter turns into grounded, personalised copy).

Keeping this declarative is what enables the scale bonus: a new event/segment
ships a different rules table (or per-event overrides) without touching the
agent. The business rules below encode the anti-no-show logic the case asks for.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from typing import Callable

from app.models import Channel, Lead, LeadIntelligence, Message, Regua


@dataclass
class Ctx:
    """Evaluation context for a step's condition, for one lead."""

    lead: Lead
    intel: LeadIntelligence | None
    sent: dict[str, Message]  # step_key -> already-sent outbound message
    has_meeting: bool = False

    def sent_already(self, key: str) -> bool:
        return key in self.sent

    def opened(self, key: str) -> bool:
        m = self.sent.get(key)
        return bool(m and m.opened_at is not None)

    def replied(self, key: str) -> bool:
        m = self.sent.get(key)
        return bool(m and m.replied_at is not None)


@dataclass
class Step:
    key: str
    regua: Regua
    channel: Channel
    anchor: str  # 'registration' | 'event_start' | 'event_end'
    offset: timedelta
    objective: str
    send_if: Callable[[Ctx], bool] = field(default=lambda ctx: True)


# --------------------------------------------------------------------------- #
# Régua PRÉ-EVENTO — confirmação / anti no-show (meta: comparecimento > 70%)
# --------------------------------------------------------------------------- #
PRE_EVENT: list[Step] = [
    Step(
        key="pre_welcome",
        regua=Regua.pre_event,
        channel=Channel.email,
        anchor="registration",
        offset=timedelta(0),
        objective=(
            "Confirmar a inscrição e dar boas-vindas. Destacar 1-2 sessões da agenda mais "
            "relevantes ao CARGO e SETOR do lead. Tom consultivo. Sem pedir nada ainda."
        ),
    ),
    Step(
        key="pre_why_matters",
        regua=Regua.pre_event,
        channel=Channel.email,
        anchor="event_start",
        offset=timedelta(days=-7),
        objective=(
            "Explicar por que o conteúdo do evento importa AGORA para a empresa do lead, "
            "conectando uma dor do setor a uma sessão específica da agenda. Criar antecipação."
        ),
    ),
    # Branch: se o e-mail acima NÃO foi aberto, muda de canal (WhatsApp) e de ângulo.
    Step(
        key="pre_why_nudge_wa",
        regua=Regua.pre_event,
        channel=Channel.whatsapp,
        anchor="event_start",
        offset=timedelta(days=-5),
        objective=(
            "Nudge curto e pessoal por WhatsApp, ângulo diferente do e-mail, retomando o valor "
            "da sessão mais relevante ao lead. Máx. 3 linhas."
        ),
        send_if=lambda ctx: ctx.sent_already("pre_why_matters") and not ctx.opened("pre_why_matters"),
    ),
    # Branch principal de confirmação: só pede RSVP para quem ainda não confirmou.
    Step(
        key="pre_rsvp",
        regua=Regua.pre_event,
        channel=Channel.whatsapp,
        anchor="event_start",
        offset=timedelta(days=-3),
        objective=(
            "Pedido explícito de confirmação de presença (RSVP) com 1 clique ('responda SIM'). "
            "Reforçar exclusividade (vagas limitadas, público de decisores). Curto e direto."
        ),
        send_if=lambda ctx: not ctx.lead.confirmed,
    ),
    # Branch oposto: quem JÁ confirmou recebe antecipação de conteúdo, não pedido de RSVP.
    # Agendado 1 dia após o RSVP para capturar quem acabou de confirmar.
    Step(
        key="pre_anticipation",
        regua=Regua.pre_event,
        channel=Channel.email,
        anchor="event_start",
        offset=timedelta(days=-2),
        objective=(
            "Para quem já confirmou: criar antecipação entregando 1 insight/preview do conteúdo "
            "alinhado ao interesse do lead. Reforçar que a presença vale a pena."
        ),
        send_if=lambda ctx: ctx.lead.confirmed,
    ),
    Step(
        key="pre_logistics",
        regua=Regua.pre_event,
        channel=Channel.whatsapp,
        anchor="event_start",
        offset=timedelta(days=-1),
        objective=(
            "Lembrete logístico véspera: local, horário, como chegar e a sessão de interesse do "
            "lead. Tom acolhedor. Intensifica pela proximidade da data."
        ),
    ),
    Step(
        key="pre_day_of",
        regua=Regua.pre_event,
        channel=Channel.whatsapp,
        anchor="event_start",
        offset=timedelta(hours=-2),
        objective=(
            "Mensagem da manhã do evento: 'te vejo hoje', local e horário, animação. 2 linhas."
        ),
    ),
]


def steps_for(regua: Regua) -> list[Step]:
    from app.cadence.post_event import POST_EVENT

    return PRE_EVENT if regua == Regua.pre_event else POST_EVENT

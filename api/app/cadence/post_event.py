"""Régua PÓS-EVENTO — follow-up comercial (objetivo: agendar reunião).

Dois ramos, gerados pelas mesmas regras e separados por ``send_if``:
  * Quem COMPARECEU -> recap personalizado -> conexão dor↔valor + CTA reunião ->
    prova social do setor -> última chamada com oferta.
  * Quem FALTOU (no-show) -> "sentimos sua falta" + gravação/resumo + convite 1:1.

Qualquer lead que demonstre interesse a qualquer momento é roteado direto para
agendamento (ver agent/scheduling.offer_meeting) e sai da régua.
"""
from __future__ import annotations

from datetime import timedelta

from app.cadence.rules import Ctx, Step
from app.models import Channel, Regua


def _attended_open(ctx: Ctx) -> bool:
    return ctx.lead.attended and not ctx.has_meeting and not ctx.lead.unsubscribed


def _noshow_open(ctx: Ctx) -> bool:
    return (not ctx.lead.attended) and not ctx.has_meeting and not ctx.lead.unsubscribed


POST_EVENT: list[Step] = [
    # ---------- Ramo COMPARECEU ----------
    Step(
        key="post_thanks",
        regua=Regua.post_event,
        channel=Channel.email,
        anchor="event_end",
        offset=timedelta(hours=2),
        objective=(
            "Agradecer a presença no mesmo dia e fazer um recap personalizado das sessões que o "
            "lead acompanhou (use 'sessões assistidas'). CTA suave (material complementar). "
            "Sem pressão de venda ainda."
        ),
        send_if=_attended_open,
    ),
    Step(
        key="post_connect",
        regua=Regua.post_event,
        channel=Channel.email,
        anchor="event_end",
        offset=timedelta(days=1),
        objective=(
            "Conectar o conteúdo do evento à dor específica do setor/cargo do lead e convidar para "
            "uma reunião comercial (Security Posture Assessment gratuito). Incluir o link de "
            "agendamento. CTA claro e único."
        ),
        send_if=_attended_open,
    ),
    Step(
        key="post_social_proof",
        regua=Regua.post_event,
        channel=Channel.whatsapp,
        anchor="event_end",
        offset=timedelta(days=3),
        objective=(
            "Enviar prova social do SETOR do lead (case relevante) e reforçar o convite para a "
            "reunião. Curto, por WhatsApp."
        ),
        # só para quem compareceu, não agendou e não respondeu o e-mail anterior
        send_if=lambda ctx: _attended_open(ctx) and not ctx.replied("post_connect"),
    ),
    Step(
        key="post_last_call",
        regua=Regua.post_event,
        channel=Channel.email,
        anchor="event_end",
        offset=timedelta(days=7),
        objective=(
            "Última chamada com oferta específica e tangível (assessment gratuito de postura de "
            "segurança), com prazo suave. Reforçar valor para a empresa do lead."
        ),
        send_if=_attended_open,
    ),
    # ---------- Ramo NO-SHOW ----------
    Step(
        key="noshow_recap",
        regua=Regua.post_event,
        channel=Channel.email,
        anchor="event_end",
        offset=timedelta(days=1),
        objective=(
            "Para quem não compareceu: tom acolhedor ('sentimos sua falta'), oferecer o resumo/"
            "gravação das sessões mais relevantes ao perfil do lead e abrir para uma conversa 1:1."
        ),
        send_if=_noshow_open,
    ),
    Step(
        key="noshow_meeting",
        regua=Regua.post_event,
        channel=Channel.whatsapp,
        anchor="event_end",
        offset=timedelta(days=4),
        objective=(
            "Para no-show que não agendou: convidar para uma demo/assessment 1:1 como forma de "
            "recuperar o conteúdo perdido. Incluir link de agendamento. Curto."
        ),
        send_if=lambda ctx: _noshow_open(ctx) and not ctx.replied("noshow_recap"),
    ),
]

"""Vigil Summit event definition + agenda.

The agenda chunks are ingested as *event-scoped* KB so the pre-event régua can
say "the [track] session is relevant to a [role] in [sector]" and the
post-event régua can reference exactly what a lead saw.
"""
from datetime import datetime, timedelta, timezone

# The campaign starts "today" in the simulation; the event is 10 days out so the
# full pre-event régua (T0, E-7, E-3, E-1, E-day) has room to play out.
_BASE = datetime.now(timezone.utc).replace(hour=9, minute=0, second=0, microsecond=0)
EVENT_START = _BASE + timedelta(days=10)
EVENT_END = EVENT_START + timedelta(hours=9)

EVENT = {
    "slug": "vigil-summit-2026",
    "name": "Vigil Summit — Segurança para a Era da IA",
    "segment": "cybersecurity",
    "starts_at": EVENT_START,
    "ends_at": EVENT_END,
    "location": "São Paulo, SP — Hotel Unique (presencial)",
    "capacity": 120,
    "description": (
        "Evento corporativo exclusivo e presencial para CISOs, CTOs, diretores de TI e gestores "
        "de risco de empresas com mais de 200 funcionários. Objetivo: educar e gerar reuniões "
        "comerciais qualificadas com decisores."
    ),
    # Per-event config object — everything that varies by event lives here, so the
    # SAME agent code serves other events by swapping this config (scale bonus).
    "config": {
        "icp": "CISO, CTO, Diretor de TI, Gestor de Risco em empresas 200+ funcionários",
        "channels": {"pre_event_primary": "whatsapp", "post_event_primary": "email"},
        "attendance_goal": 0.70,
        "booking_link": "https://cal.com/vigil-ai/posture-assessment",
        "offer": "Security Posture Assessment gratuito de 30 min",
        "tone": "consultivo, executivo, direto ao ponto; respeita o tempo de um C-level",
        "persona_segments": ["financial", "health", "manufacturing", "retail", "government", "tech"],
    },
}

AGENDA: list[dict] = [
    {
        "title": "Informações do Vigil Summit (formato, local, público)",
        "source": "event_info",
        "tags": ["agenda", "event_info", "logistics"],
        "content": (
            "O Vigil Summit é um evento PRESENCIAL e exclusivo, realizado em São Paulo, no Hotel "
            "Unique. É voltado a decisores — CISOs, CTOs, diretores de TI e gestores de risco de "
            "empresas com mais de 200 funcionários. Capacidade limitada a 120 participantes. A "
            "programação inclui keynote, trilhas executiva/técnica/compliance, demo ao vivo da "
            "plataforma e painel setorial, seguidos de networking."
        ),
    },
    {
        "title": "Keynote — Segurança para a Era da IA",
        "source": "agenda",
        "tags": ["agenda", "keynote", "ai"],
        "content": (
            "Abertura (09h): como a IA mudou o jogo para atacantes e defensores, e por que postura "
            "contínua virou requisito de board. Relevante para todos os perfis, especialmente "
            "CISOs e CTOs que precisam levar a narrativa para a diretoria."
        ),
    },
    {
        "title": "Track Executivo — Quantificação de risco para o board",
        "source": "agenda",
        "tags": ["agenda", "ciso", "board", "risk"],
        "content": (
            "Sessão (10h30) para CISOs e gestores de risco: como traduzir risco técnico em "
            "exposição financeira e comunicar com o board. Inclui framework de quantificação e "
            "exemplos de relatório executivo."
        ),
    },
    {
        "title": "Track Técnico — Priorização de vulnerabilidades por IA",
        "source": "agenda",
        "tags": ["agenda", "cto", "technical", "vuln"],
        "content": (
            "Sessão (11h30) para CTOs e líderes técnicos: como a priorização por IA reduz o MTTR "
            "em até 60% focando nos 5% de riscos que importam. Inclui arquitetura de ingestão e "
            "correlação de sinais."
        ),
    },
    {
        "title": "Track Compliance — Evidências contínuas ISO 27001 / SOC 2 / LGPD",
        "source": "agenda",
        "tags": ["agenda", "compliance", "iso27001", "soc2", "lgpd"],
        "content": (
            "Sessão (14h) para times de GRC e DPOs: como gerar evidências de auditoria contínuas e "
            "encurtar ciclos de certificação. Mapeamento automático de controles."
        ),
    },
    {
        "title": "Demo ao vivo — Plataforma Vigil.AI",
        "source": "agenda",
        "tags": ["agenda", "demo", "platform"],
        "content": (
            "Demo (15h30): tour pela plataforma — dashboard em tempo real, alertas, priorização "
            "por IA e relatório executivo. Momento-chave para decisores avaliarem fit."
        ),
    },
    {
        "title": "Painel setorial — Riscos por indústria",
        "source": "agenda",
        "tags": ["agenda", "panel", "sector", "financial", "health"],
        "content": (
            "Painel (16h30): riscos e prioridades específicas de setores regulados (financeiro, "
            "saúde) e de ambientes OT (manufatura). Networking e happy hour na sequência."
        ),
    },
]

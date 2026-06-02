"""Vigil.AI knowledge base — the retrievable ground truth for the agent.

Covers the event (agenda, speakers, logistics), the platform value props,
compliance topics and sector-specific proof so messages can be grounded and
personalised instead of generic.
"""

KNOWLEDGE_BASE: list[dict] = [
    # --- Platform value props ---
    {
        "title": "Vigil.AI — o que a plataforma faz",
        "source": "platform",
        "tags": ["platform", "value_prop"],
        "content": (
            "A Vigil.AI é uma plataforma SaaS de monitoramento contínuo de postura de "
            "segurança cibernética (CSPM/continuous security posture) para médias e grandes "
            "empresas. Entrega dashboards em tempo real, alertas de vulnerabilidades, "
            "relatórios de conformidade (ISO 27001, LGPD, SOC 2) e recomendações automatizadas "
            "de remediação. Uma camada de IA prioriza riscos por impacto no negócio e antecipa "
            "ameaças antes da exploração."
        ),
    },
    {
        "title": "Diferencial — priorização de risco por IA",
        "source": "platform",
        "tags": ["platform", "ai", "risk"],
        "content": (
            "O maior diferencial da Vigil.AI é a priorização de risco por IA: em vez de uma lista "
            "infinita de CVEs, a plataforma correla­ciona exposição, criticidade do ativo e "
            "contexto de negócio para mostrar os 5% de riscos que realmente importam. Times de "
            "segurança reduzem o tempo médio de remediação (MTTR) em até 60%."
        ),
    },
    {
        "title": "ROI e métricas de valor",
        "source": "platform",
        "tags": ["platform", "roi", "metrics"],
        "content": (
            "Clientes Vigil.AI reportam: redução de ~60% no MTTR, visibilidade unificada de "
            "postura em nuvem e on-prem, e auditorias de conformidade que passam de semanas para "
            "horas. O painel executivo traduz risco técnico em linguagem de board (exposição "
            "financeira estimada), útil para CISOs justificarem investimento."
        ),
    },
    # --- Compliance topics ---
    {
        "title": "Conformidade ISO 27001 e SOC 2",
        "source": "compliance",
        "tags": ["iso27001", "soc2", "compliance"],
        "content": (
            "A Vigil.AI mapeia controles automaticamente para ISO 27001 (Anexo A) e SOC 2 "
            "(Trust Services Criteria), gerando evidências de auditoria contínuas. Reduz o "
            "esforço manual de coleta de evidências e elimina a 'corrida' pré-auditoria."
        ),
    },
    {
        "title": "LGPD e proteção de dados",
        "source": "compliance",
        "tags": ["lgpd", "privacy", "compliance"],
        "content": (
            "Para LGPD, a plataforma identifica ativos que processam dados pessoais, monitora "
            "exposição desses ativos e documenta medidas técnicas (Art. 46). Apoia o DPO com "
            "relatórios de risco de privacidade e trilhas de auditoria."
        ),
    },
    # --- Threat trends ---
    {
        "title": "Tendência — ataques acelerados por IA",
        "source": "threat_intel",
        "tags": ["ai", "threat", "trend"],
        "content": (
            "Em 2025-2026, adversários usam IA generativa para acelerar reconhecimento, criar "
            "phishing hiper-personalizado e descobrir caminhos de exploração mais rápido. A "
            "janela entre divulgação de CVE e exploração ativa caiu para horas. Postura "
            "contínua e priorização automática deixam de ser luxo e viram requisito."
        ),
    },
    {
        "title": "Tendência — ransomware e cadeia de suprimentos",
        "source": "threat_intel",
        "tags": ["ransomware", "supply_chain", "threat"],
        "content": (
            "Ransomware migrou para dupla/tripla extorsão e ataques de cadeia de suprimentos "
            "(terceiros e dependências). Visibilidade de exposição de terceiros e segmentação "
            "viram prioridade de board."
        ),
    },
    # --- Sector proof (drives post-event social proof per segment) ---
    {
        "title": "Case — setor financeiro",
        "source": "case_study",
        "tags": ["financial", "case", "sector"],
        "content": (
            "Um banco médio reduziu o backlog de vulnerabilidades críticas em 70% em 90 dias com "
            "a priorização por IA da Vigil.AI, e automatizou as evidências de SOC 2 exigidas por "
            "parceiros e reguladores. Resultado direto: aprovação mais rápida em due diligence de "
            "clientes corporativos."
        ),
    },
    {
        "title": "Case — setor de saúde",
        "source": "case_study",
        "tags": ["health", "case", "sector"],
        "content": (
            "Uma operadora de saúde usou a Vigil.AI para mapear ativos que tratam dados sensíveis "
            "de pacientes (LGPD dados sensíveis) e priorizar a remediação por risco de exposição. "
            "Reduziu superfície de ataque crítica e ganhou trilha de auditoria para o DPO."
        ),
    },
    {
        "title": "Case — manufatura / OT",
        "source": "case_study",
        "tags": ["manufacturing", "ot", "case", "sector"],
        "content": (
            "Uma indústria com ambiente OT/TI convergente ganhou visibilidade unificada de "
            "postura e passou a priorizar riscos que afetavam linhas de produção, reduzindo o "
            "risco de parada não planejada por incidente cibernético."
        ),
    },
    {
        "title": "Case — varejo",
        "source": "case_study",
        "tags": ["retail", "case", "sector"],
        "content": (
            "Um varejista com alta sazonalidade usou a Vigil.AI para blindar a janela de Black "
            "Friday: monitoramento contínuo de exposição de e-commerce e priorização de riscos "
            "de pagamento (PCI), evitando indisponibilidade em pico de vendas."
        ),
    },
    # --- The offer used in the post-event cadence ---
    {
        "title": "Oferta — Security Posture Assessment gratuito",
        "source": "offer",
        "tags": ["offer", "assessment", "post_event"],
        "content": (
            "Pós-evento, a Vigil.AI oferece um Security Posture Assessment gratuito de 30 minutos: "
            "um especialista roda um diagnóstico inicial da postura de segurança da empresa do "
            "lead e apresenta os 3 principais riscos priorizados por IA. É a porta de entrada "
            "natural para a reunião comercial."
        ),
    },
]

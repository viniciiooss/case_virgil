"""Enrichment provider.

The mock infers public-profile signals (sector, seniority, likely interests)
from the declared data + email domain — the same shape a real provider
(Apollo / People Data Labs / Clearbit + web search) would return. It only
derives *professional/public* attributes, in line with the LGPD posture.
"""
from __future__ import annotations

from app.adapters.base import EnrichmentProvider

_SECTOR_KEYWORDS = {
    "financial": ["banco", "bank", "credito", "credit", "fin", "segura", "pagamento", "pay"],
    "health": ["saude", "health", "hospital", "clinica", "med", "pharma", "farma", "plus"],
    "manufacturing": ["metal", "indu", "forja", "manufatura", "forte", "fabrica", "ot"],
    "retail": ["varejo", "retail", "loja", "maxx", "commerce", "shop"],
    "government": ["gov", "prefeitura", "ministerio", "publico", "estad"],
    "tech": ["tech", "cloud", "wave", "soft", "data", "io", "ai", "digital"],
}

_SENIORITY = {
    "c-level": ["ciso", "cto", "cio", "ceo", "cfo", "chief"],
    "director": ["diretor", "director", "head", "vp"],
    "manager": ["gerente", "manager", "coordenad", "lead", "líder", "lider"],
    "specialist": ["analista", "analyst", "specialist", "encarregad", "dpo"],
}

# Interest signals & pain points seeded per sector (refined by the LLM when live).
_SECTOR_PROFILE = {
    "financial": {
        "interest_signals": ["SOC 2", "ISO 27001", "quantificação de risco", "fraude"],
        "pain_points": ["pressão regulatória", "due diligence de clientes", "backlog de CVEs críticos"],
    },
    "health": {
        "interest_signals": ["LGPD dados sensíveis", "exposição de ativos", "ISO 27001"],
        "pain_points": ["proteção de dados de pacientes", "superfície de ataque", "auditoria para o DPO"],
    },
    "manufacturing": {
        "interest_signals": ["OT/TI", "continuidade de produção", "ransomware"],
        "pain_points": ["parada não planejada", "visibilidade OT", "exposição de terceiros"],
    },
    "retail": {
        "interest_signals": ["PCI", "disponibilidade em pico", "exposição de e-commerce"],
        "pain_points": ["indisponibilidade na Black Friday", "fraude de pagamento"],
    },
    "government": {
        "interest_signals": ["LGPD", "conformidade", "exposição de serviços públicos"],
        "pain_points": ["dados de cidadãos", "orçamento", "auditoria"],
    },
    "tech": {
        "interest_signals": ["priorização por IA", "redução de MTTR", "postura em nuvem"],
        "pain_points": ["velocidade de remediação", "exposição multi-cloud", "SOC 2 para vendas"],
    },
}


def _match(text: str, table: dict[str, list[str]], default: str) -> str:
    low = text.lower()
    for label, kws in table.items():
        if any(kw in low for kw in kws):
            return label
    return default


class MockEnrichmentProvider:
    name = "mock"

    def fetch(self, *, name: str, email: str, company: str, role: str) -> dict:
        domain = email.split("@")[-1] if "@" in email else ""
        haystack = f"{company} {domain}"
        sector = _match(haystack, _SECTOR_KEYWORDS, "tech")
        seniority = _match(role, _SENIORITY, "manager")
        profile = _SECTOR_PROFILE[sector]
        return {
            "provider": self.name,
            "sector": sector,
            "seniority": seniority,
            "company_domain": domain,
            "linkedin": f"https://www.linkedin.com/in/{name.lower().replace(' ', '-')}",
            "interest_signals": profile["interest_signals"],
            "pain_points": profile["pain_points"],
            "public_note": (
                f"{role or 'Executivo(a)'} em {company or 'empresa B2B'} "
                f"({sector}); decisor de segurança/TI."
            ),
        }


def get_enrichment_provider() -> EnrichmentProvider:
    # To go live: return ApolloProvider()/PeopleDataLabsProvider() when configured.
    return MockEnrichmentProvider()

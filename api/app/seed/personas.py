"""Synthetic personas for the end-to-end simulation.

Each persona carries a latent ``behavior`` profile (probabilities) that the
conversation simulator uses to decide whether the lead opens, confirms, attends
and engages — producing a realistic funnel with a measurable no-show rate.
The agent never sees ``behavior``; it only reacts to the resulting signals.
"""

PERSONAS: list[dict] = [
    {
        "name": "Marina Alves", "email": "marina.alves@bancoorion.com.br",
        "company": "Banco Órion", "role": "CISO", "company_size": "1000-5000", "phone": "+5511990000001",
        "behavior": {"open": 0.95, "confirm": 0.9, "attend": 0.95, "reply": 0.8, "meeting": 0.8},
    },
    {
        "name": "Rafael Souza", "email": "rafael.souza@finlevecredito.com",
        "company": "FinLeve Crédito", "role": "Diretor de TI", "company_size": "500-1000", "phone": "+5511990000002",
        "behavior": {"open": 0.8, "confirm": 0.6, "attend": 0.7, "reply": 0.5, "meeting": 0.5},
    },
    {
        "name": "Patrícia Lima", "email": "patricia.lima@saudeviva.com.br",
        "company": "SaúdeViva Operadora", "role": "Gerente de Risco", "company_size": "1000-5000", "phone": "+5511990000003",
        "behavior": {"open": 0.85, "confirm": 0.7, "attend": 0.8, "reply": 0.6, "meeting": 0.6},
    },
    {
        "name": "Carlos Mendes", "email": "carlos.mendes@hospitalsantamaria.com.br",
        "company": "Hospital Santa Maria", "role": "CTO", "company_size": "500-1000", "phone": "+5511990000004",
        "behavior": {"open": 0.6, "confirm": 0.3, "attend": 0.4, "reply": 0.3, "meeting": 0.3},
    },
    {
        "name": "Juliana Castro", "email": "juliana.castro@metalforjaind.com.br",
        "company": "MetalForja Indústria", "role": "Diretora de TI", "company_size": "1000-5000", "phone": "+5511990000005",
        "behavior": {"open": 0.75, "confirm": 0.65, "attend": 0.75, "reply": 0.55, "meeting": 0.55},
    },
    {
        "name": "Bruno Tavares", "email": "bruno.tavares@varejomaxx.com",
        "company": "VarejoMaxx", "role": "Head de Segurança da Informação", "company_size": "5000+", "phone": "+5511990000006",
        "behavior": {"open": 0.9, "confirm": 0.8, "attend": 0.85, "reply": 0.7, "meeting": 0.7},
    },
    {
        "name": "Fernanda Rocha", "email": "fernanda.rocha@govtechsp.com.br",
        "company": "GovTech SP", "role": "Coordenadora de Segurança", "company_size": "5000+", "phone": "+5511990000007",
        "behavior": {"open": 0.7, "confirm": 0.45, "attend": 0.55, "reply": 0.4, "meeting": 0.4},
    },
    {
        "name": "Diego Nunes", "email": "diego.nunes@cloudwavetech.com",
        "company": "CloudWave Tech", "role": "CTO", "company_size": "200-500", "phone": "+5511990000008",
        "behavior": {"open": 0.88, "confirm": 0.75, "attend": 0.8, "reply": 0.65, "meeting": 0.7},
    },
    {
        "name": "Aline Pereira", "email": "aline.pereira@segurabank.com.br",
        "company": "SeguraBank", "role": "CISO", "company_size": "5000+", "phone": "+5511990000009",
        "behavior": {"open": 0.92, "confirm": 0.85, "attend": 0.9, "reply": 0.75, "meeting": 0.75},
    },
    {
        "name": "Thiago Barros", "email": "thiago.barros@logisfast.com",
        "company": "LogisFast", "role": "Gerente de TI", "company_size": "500-1000", "phone": "+5511990000010",
        "behavior": {"open": 0.5, "confirm": 0.25, "attend": 0.3, "reply": 0.25, "meeting": 0.25},
    },
    {
        "name": "Camila Duarte", "email": "camila.duarte@healthplus.com.br",
        "company": "HealthPlus", "role": "DPO / Encarregada de Dados", "company_size": "1000-5000", "phone": "+5511990000011",
        "behavior": {"open": 0.8, "confirm": 0.7, "attend": 0.75, "reply": 0.6, "meeting": 0.5},
    },
    {
        "name": "Eduardo Lima", "email": "eduardo.lima@indufortemanufatura.com",
        "company": "InduForte", "role": "Diretor de Tecnologia", "company_size": "1000-5000", "phone": "+5511990000012",
        "behavior": {"open": 0.65, "confirm": 0.4, "attend": 0.5, "reply": 0.4, "meeting": 0.4},
    },
]

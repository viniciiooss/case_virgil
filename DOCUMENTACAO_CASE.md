---
title: "Documentação Técnica — Case AI Engineer Pareto 2026"
subtitle: "Vigil Funnel Agent — Agente autônomo para funil de evento B2B"
author: "Carlos Vinicios"
date: "2026-06-02"
lang: "pt-BR"
geometry: "margin=2.2cm"
toc: true
---

# Vigil Funnel Agent — Documentação Técnica

**Projeto:** Vigil Funnel Agent  
**Cliente fictício do case:** Vigil.AI  
**Evento:** Vigil Summit — Segurança para a Era da IA  
**Candidato:** Carlos Vinicios  
**Data:** 2026-06-02

---

## Sumário Executivo

O **Vigil Funnel Agent** é uma aplicação full-stack com agente de IA que conduz o lead desde a inscrição no evento Vigil Summit até a reunião comercial agendada. A solução foi construída para resolver três problemas reais de eventos B2B corporativos: captação qualificada, redução de no-show e follow-up comercial personalizado.

A arquitetura combina:

- Landing pública para captação e consentimento LGPD.
- LangGraph para o primeiro turno do agente: enriquecimento e planejamento da régua.
- Réguas pré e pós-evento com regras de negócio declarativas e estado durável em banco.
- RAG com pgvector para mensagens fundamentadas no conteúdo real da Vigil.AI.
- LLM via OpenRouter para geração de copy, classificação de intenção e enriquecimento; Claude pode ser escolhido pelo model id `anthropic/claude-...`.
- WhatsApp e e-mail como canais complementares, com adapters reais e mock.
- Dashboard administrativo protegido por senha com simulação completa.
- Avaliação automatizada com DeepEval/G-Eval para copy, inteligência, intenção e RAG.

O sistema é demonstrável ponta a ponta sem WhatsApp real, usando simulação headless com personas sintéticas, e também suporta fluxo live controlado com número permitido via Evolution API.

---

## 1. Leitura do Problema

A Vigil.AI vende uma plataforma SaaS de monitoramento contínuo de postura de segurança cibernética. O Vigil Summit é seu principal evento do ano: presencial, 120 vagas para decisores (CISOs, CTOs, diretores de TI e gestores de risco de empresas com mais de 200 funcionários). O objetivo do evento não é educativo — é comercial: sair com o maior número possível de reuniões agendadas com quem assistiu às apresentações e vivenciou a demo da plataforma.

O PDF identifica três gargalos clássicos:

| Gargalo | Impacto estimado |
|---|---|
| **Captação de leads qualificados** | Dificuldade em encontrar e capturar o contato certo no perfil de decisor. |
| **No-show** | Eventos B2B perdem 40–60% dos inscritos sem uma régua de engajamento eficaz. |
| **Follow-up frio** | A maioria dos contatos pós-evento é genérica, sem personalização real, e converte pouco. |

A solução implementada cobre o funil completo:

1. Captação do lead com consentimento LGPD.
2. Enriquecimento com inteligência do perfil antes de qualquer comunicação.
3. Régua pré-evento para confirmação, antecipação de conteúdo e redução de no-show.
4. Inbound autônomo por WhatsApp/e-mail com classificação de intenção e ação imediata.
5. Régua pós-evento orientada a agendar reunião comercial.
6. Dashboard administrativo com monitoramento, simulação e inspeção do funil.

---

## 2. Cobertura dos Requisitos do PDF

### Obrigatórios

| # | Requisito | Como a aplicação atende |
|---|---|---|
| 1 | Agente funcional e testável | API FastAPI operacional, landing pública, dashboard admin, worker Celery, simulador headless e fluxo live controlado por WhatsApp. |
| 2 | Banco de dados comprovado | PostgreSQL + pgvector com migrations Alembic. Tabelas relacionais para eventos, leads, mensagens, passos de régua, consentimentos, reuniões e KB vetorial. Consultável via SQL ou MCP. |
| 3 | Documentação técnica | Este documento + `README.md`, `PRODUCT.md` e `DESIGN.md`. |
| 4 | Acesso para teste | Docker Compose sobe API, banco, Redis, Mailpit, frontend público e painel admin. Instruções detalhadas na seção "Como Testar". |
| 5 | Conversas demonstráveis | Simulação completa com personas sintéticas e fluxo live via Evolution API para número autorizado. |
| 6 | Stack com LLM | OpenRouter como gateway único. Claude continua disponível indiretamente por model id Anthropic no OpenRouter. Structured output, fallback determinístico e observabilidade por chamada. |

### Opcionais (todos implementados)

| Opcional | Como foi entregue |
|---|---|
| Interface web com senha | Landing em `localhost:3000` e painel admin em `localhost:3001/dashboard`. |
| Painel de monitoramento | Métricas, pipeline de leads, timeline por lead, intenção inbound e controles de simulação. |
| Uso criativo de tooling para UI | Frontend refinado com **Impeccable** para hierarquia visual, anti-referências de dashboard SaaS genérico, acessibilidade e experiência operacional. |

---

## 3. Arquitetura da Solução

```mermaid
flowchart LR
    A["Landing pública\nNext.js :3000"] -->|"POST /leads"| B["FastAPI\napi :8000"]
    B --> C["PostgreSQL + pgvector\nestado do funil + KB vetorial"]
    B --> D["LangGraph\nonboarding: enrich → plan"]
    D --> E["Enriquecimento\nmock provider + LLM"]
    D --> F["Planejamento da régua\ncadence_steps"]
    G["Celery worker + Redis"] -->|"tick"| H["Motor de cadência"]
    H --> C
    H --> I["Copywriter\nLLM + RAG + policy de canal"]
    I --> J["Adapters de canal\nEmail / WhatsApp"]
    J --> K["Mailpit / SMTP\nEvolution / Meta"]
    K -->|"webhook WhatsApp"| L["Inbound API"]
    L --> M["Guardrails + Intent"]
    M --> N["Ações autônomas\nconfirmar, retry, responder, agendar"]
    N --> C
    C --> O["Dashboard admin\nNext.js :3001"]
    C --> P["MCP read-only\ntools para inspeção"]
    I --> Q["Langfuse\ntraces e generations"]
```

### Camadas e Arquivos Principais

**Entrada de dados**

- `web/app/page.tsx` — landing pública com formulário de captação.
- `api/app/api/leads.py` — endpoint `POST /leads`.
- `api/app/services/leads.py` — registro, validação e disparo do agente.
- `api/app/guardrails.py` — sanitização e prevenção de prompt injection na entrada.

**Processamento do agente (LangGraph)**

- `api/app/agent/graph.py` — grafo de onboarding com dois nós: `enrich` → `plan`.
- `api/app/agent/enrichment.py` — geração de inteligência do lead.
- `api/app/adapters/enrichment.py` — provider de enriquecimento (mock ou externo).

**Banco de dados**

- `api/app/models.py` — modelo principal com 8 entidades relacionais.
- `api/alembic/versions/` — migrations versionadas.
- `api/app/seed/` — seed de evento, KB e personas de simulação.

**LLM e RAG**

- `api/app/llm/client.py` — cliente LLM com structured output e fallback.
- `api/app/llm/embeddings.py` — embeddings (Gemini ou hash determinístico).
- `api/app/rag/store.py` — busca semântica por similaridade cossenoidal via pgvector.
- `api/app/agent/copywriter.py` — geração de copy com RAG, contratos de etapa, policy de canal e validação de output.

**Orquestração da régua**

- `api/app/worker.py` — worker Celery com beat.
- `api/app/cadence/engine.py` — motor que processa passos vencidos e envia mensagens.
- `api/app/cadence/rules.py` — regras declarativas da régua pré-evento.
- `api/app/cadence/post_event.py` — régua pós-evento e ramo no-show.

**Canais**

- `api/app/adapters/channels.py` — adapters de e-mail (SMTP/Mailpit) e WhatsApp (Evolution/Meta/mock).

**Inbound**

- `api/app/api/webhooks.py` — webhook WhatsApp.
- `api/app/api/inbound.py` — endpoint de inbound simulável.
- `api/app/agent/inbound.py` — lógica de decisão autônoma por intenção.
- `api/app/agent/intents.py` — classificação de intenção com heurística + LLM.

**Interface administrativa**

- `web/app/dashboard/page.tsx` — painel admin.
- `api/app/api/dashboard.py` — APIs de métricas, pipeline e timeline.
- `api/app/api/simulation.py` — controles de simulação.
- `web/middleware.ts` — separação de host público (`:3000`) e admin (`:3001`).

**Avaliação**

- `api/app/eval/golden_dataset.py` — casos esperados para cada situação do funil.
- `api/app/eval/run_eval.py` — execução e pontuação via DeepEval/G-Eval.
- `api/app/eval/metrics.py` — critérios objetivos de qualidade.
- `api/app/eval/judge_model.py` — LLM-as-judge com G-Eval.

**Observabilidade e MCP**

- `api/app/observability.py` — integração com Langfuse para traces e generations.
- `api/app/mcp_server.py` — servidor MCP com tools read-only para inspeção externa.

---

## 4. Fluxo Ponta a Ponta

### Fase 1 — Captação

O lead entra pela landing pública ou diretamente pela API.

**Fluxo:**

1. O lead preenche nome, empresa, cargo, tamanho da empresa, e-mail, WhatsApp e aceita os termos LGPD.
2. O frontend valida os campos obrigatórios, máscara de telefone e formato de e-mail.
3. A API sanitiza todos os campos com guardrails antes de persistir.
4. O lead é salvo com status `registered` e um registro de consentimento é criado em `consents`.
5. O orquestrador dispara o primeiro turno do agente de forma assíncrona.

**Justificativa da landing:**

O público-alvo é executivo B2B. Uma landing com formulário é o canal mais previsível, auditável e de baixa fricção para esse perfil. O formulário também captura o consentimento explícito necessário para LGPD. A mesma API aceita integrações futuras com LinkedIn Ads, CRM ou listas enriquecidas.

---

### Fase 2 — Enriquecimento

Antes de qualquer comunicação, o agente monta a inteligência do lead.

**Fluxo:**

1. O provider de enriquecimento infere setor, senioridade, sinais de interesse e dores com base em empresa e cargo.
2. O LLM estrutura esses dados em `lead_intelligence`.
3. O perfil enriquecido alimenta todos os prompts, contratos de etapa e recuperações RAG seguintes.

**Exemplo de inteligência gerada (persona: Banco Atlas, CISO):**

```
Setor: financeiro
Senioridade: C-level
Sinais: SOC 2, ISO 27001, quantificação de risco, fraude
Dores: pressão regulatória, due diligence de clientes, backlog de CVEs críticos
Ângulo recomendado: conectar monitoramento contínuo, gestão de vulnerabilidades,
  certificações e risco quantificado para o board
```

**Em produção**, o provider mock deve ser substituído ou complementado por:

- CRM da Vigil.AI.
- LinkedIn / Sales Navigator.
- Clearbit, Apollo ou People Data Labs.
- Histórico de interações comerciais.

---

### Fase 3 — Régua Pré-Evento

A régua pré-evento reduz no-show e cria relevância antes do evento.

| Step | Quando | Canal | Condição |
|---|---:|---|---|
| `pre_welcome` | Registro +0 | E-mail | Sempre; boas-vindas e confirmação de inscrição. |
| `pre_why_matters` | E–7 dias | E-mail | Sempre; conecta uma dor do lead ao conteúdo do evento. |
| `pre_why_nudge_wa` | E–5 dias | WhatsApp | Só se o lead não abriu nem respondeu o e-mail anterior. |
| `pre_rsvp` | E–3 dias | WhatsApp | Só se ainda não confirmou; pede RSVP direto. |
| `pre_anticipation` | E–2 dias | E-mail | Só se confirmou; antecipa sessão/conteúdo relevante. |
| `pre_logistics` | E–1 dia | WhatsApp | Lembrete logístico com local, horário e sessão-chave. |
| `pre_day_of` | Dia do evento | WhatsApp | Lembrete curto na manhã do evento. |

**Como cada mensagem é gerada:**

1. O motor identifica um `cadence_step` vencido.
2. A regra `send_if` é avaliada (ex.: `confirmed == False` para `pre_rsvp`).
3. O copywriter monta um brief com: perfil do lead, objetivo da etapa, canal, última interação relevante e trechos recuperados da KB via RAG semântico.
4. O LLM gera a mensagem dentro do contrato da etapa (objetivo, CTA permitido, fatos obrigatórios, fatos proibidos, tom, exemplos).
5. A policy de canal valida o output: WhatsApp ≤ 4 linhas, CTA único, sem assunto; e-mail com assunto ≤ 6 palavras, corpo, P.S. quando fizer sentido.
6. O adapter envia e persiste a mensagem em `messages` com proveniência (modelo, provider, fallback ou LLM, motivos de validação).
7. A geração é registrada no Langfuse quando configurado.

**Regras de negócio chave:**

- `pre_why_nudge_wa` só dispara se o e-mail anterior não foi aberto/respondido — evita pressão desnecessária.
- `pre_rsvp` cancela a si mesmo se `confirmed == True` antes de disparar.
- `pre_anticipation` só existe para quem confirmou — reforça o valor, não repete o convite.
- Um único retry por decline por etapa — o agente não entra em loop de insistência.

---

### Inbound Durante a Régua

Quando o lead responde pelo WhatsApp ou e-mail:

**Fluxo:**

1. A Evolution API ou Meta WhatsApp envia webhook para `POST /webhooks/whatsapp`.
2. A API extrai telefone e texto, localiza o lead e persiste a mensagem inbound.
3. Guardrails sanitizam o texto e detectam tentativas de prompt injection.
4. A intenção é classificada (heurística por keyword-first, LLM quando necessário):
   - `confirm` — confirma presença.
   - `decline` — não vai; comportamento diferente pré e pós-evento.
   - `reschedule` — quer remarcar.
   - `question` — tem dúvida sobre o evento.
   - `interested_meeting` — quer reunião/demo/proposta.
   - `unsubscribe` — quer sair da comunicação.
   - `other` — contexto insuficiente para ação.

**Ações autônomas por intenção:**

| Intenção | Ação do agente |
|---|---|
| `confirm` | Marca `confirmed = True`, reativa passos úteis (`pre_anticipation`, `pre_logistics`, `pre_day_of`), cancela o `pre_rsvp`, envia agradecimento. |
| `decline` (pré) | Cancela passos pendentes da régua pré-evento, envia um retry consultivo gerado por LLM — limitado a um retry por etapa. |
| `decline` (pós) | Encerra follow-up comercial, não insiste. |
| `question` | Responde diretamente à pergunta com RAG, sem desviar para pitch. |
| `interested_meeting` | Oferece horários e agenda a reunião. |
| `unsubscribe` | Cancela toda a comunicação e atualiza status. |

**Tratamento de perguntas (`question`):**

Quando o lead pergunta algo sobre o evento (ex.: "Tem estacionamento?", "Qual o endereço exato?"), o agente responde a pergunta diretamente usando a KB do evento. O system prompt do copywriter para `reply_question` instrui o LLM a **responder primeiro** o que foi perguntado, sem redirecionar para pitch ou CTA comercial imediato. Se a informação não estiver na KB, o agente declara que vai verificar em vez de inventar.

---

### Fase 4 — Pós-Evento

Após o evento, a presença é resolvida e a régua comercial é planejada automaticamente.

| Step | Quando | Canal | Branch |
|---|---:|---|---|
| `post_thanks` | E+2h | E-mail | Lead compareceu; recap personalizado. |
| `post_connect` | E+1 dia | E-mail | Lead compareceu; conecta dor ao valor e CTA de reunião. |
| `post_social_proof` | E+3 dias | WhatsApp | Compareceu, não respondeu e sem reunião marcada. |
| `post_last_call` | E+7 dias | E-mail | Última tentativa comercial. |
| `noshow_recap` | E+1 dia | E-mail | Lead não compareceu; recap/gravação. |
| `noshow_meeting` | E+4 dias | WhatsApp | Recupera no-show com convite 1:1. |

**Quando há interesse em reunião:**

1. `agent/scheduling.py` chama o adapter de agendamento (Cal.com ou mock).
2. Uma linha `Meeting` é criada com data/hora.
3. O lead muda para `meeting_scheduled`.
4. Passos comerciais pendentes são cancelados para evitar duplicidade.
5. A confirmação da reunião é enviada com data, hora e foco da conversa.
6. O registro `Meeting` vira o handoff formal para a equipe de vendas.

---

## 5. Stack Tecnológico Justificado

### LLM

O projeto usa **OpenRouter como gateway único de LLM**:

- `LLM_PROVIDER=openrouter` — mantido por clareza e compatibilidade.
- `OPENROUTER_MODEL_FAST` — modelo para copy curta e intent classification.
- `OPENROUTER_MODEL_SMART` — modelo para enriquecimento e tarefas mais complexas.
- `OPENROUTER_JUDGE_MODEL` — modelo usado como juiz no DeepEval/G-Eval.

Para usar Claude, não é mais necessário `ANTHROPIC_API_KEY`. Basta selecionar um modelo Claude disponível no OpenRouter, por exemplo `anthropic/claude-...`, nas variáveis `OPENROUTER_MODEL_*`.

**Por que OpenRouter como gateway único:**

- Simplifica secrets: uma chave LLM em vez de múltiplos providers.
- Permite trocar entre DeepSeek, Claude, Gemini, Qwen e outros sem refatorar o agente.
- Mantém structured output via endpoint OpenAI-compatible.
- Permite usar Claude quando necessário, mas sem integração direta com o SDK da Anthropic.
- Reduz superfície de manutenção no deploy.

**Fallback determinístico:**

Se o LLM falhar (erro, timeout, rate limit, output inválido), o sistema cai automaticamente para templates determinísticos por etapa (`_stub`). O `meta` da mensagem registra `copy_source: "fallback:llm_error"` para rastreabilidade. Em avaliação estrita, esse fallback pode ser bloqueado para medir a qualidade real do modelo.

### Embeddings

**Gemini Embedding 2** em modo live; hash determinístico em modo demo sem chave.

- Qualidade semântica suficiente para RAG de KB curta/média.
- pgvector armazena e consulta no mesmo banco relacional — sem vector DB separado no MVP.

### Framework de Agente

**LangGraph** para o turno inicial de onboarding. A régua em si é declarativa e durável no banco.

| Alternativa | Por que foi descartada |
|---|---|
| Prompt único | Não sustenta memória, regras e branches multi-dia. |
| CrewAI | Mais adequado para papéis colaborativos; menos direto para funil durável. |
| No-code puro | Menos controle de LGPD, observabilidade e testes automatizados. |

### Banco de Dados

**PostgreSQL + pgvector** com migrations Alembic.

**Principais entidades:**

| Entidade | Propósito |
|---|---|
| `events` | Evento, configurações e clock da simulação. |
| `leads` | Estado do funil, confirmação, presença, status. |
| `lead_intelligence` | Enriquecimento: setor, senioridade, sinais, dores, resumo. |
| `messages` | Todas as mensagens inbound/outbound com canal, status, intenção e metadados de proveniência. |
| `cadence_steps` | Agenda e status de cada etapa da régua por lead. |
| `meetings` | Reuniões comerciais com data, hora e referência do agendador. |
| `consents` | Consentimento LGPD com timestamp e IP. |
| `kb_chunks` | Conhecimento do evento e produto com embeddings vetoriais. |

**Por que não vector DB separado no MVP:**

pgvector evita operar um serviço extra (Qdrant/Pinecone) antes da necessidade. O SQL facilita auditoria do funil, consulta de consentimentos e debug. Em escala maior, a migração para um vector DB dedicado é incremental — apenas o `store.py` muda.

### Orquestração

**Celery + Redis** para worker com beat periódico.

- Réguas multi-dia precisam rodar fora da request HTTP.
- O `tick` processa passos vencidos e envia mensagens dentro de uma transação.
- Worker configurado com concorrência baixa para evitar envio duplicado.
- A simulação tem time-machine e controle manual para não disparar WhatsApp acidentalmente.

### Canais

**E-mail + WhatsApp** — combinação justificada pelo perfil do público:

| Canal | Uso principal | Justificativa |
|---|---|---|
| E-mail | Convite formal, conteúdo, follow-up consultivo, pós-evento | Canal formal para decisores B2B; melhor para conteúdo rico. |
| WhatsApp | RSVP, lembretes curtos, day-of, CTA comercial rápido | Maior taxa de abertura no Brasil; melhor para confirmação e urgência. |

A combinação respeita o perfil executivo e maximiza a chance de resposta em cada etapa.

### Frontend e Design com Impeccable

**Next.js + Tailwind**, refinado com **Impeccable** para direcionamento de produto e hierarquia visual.

O Impeccable foi usado em três frentes:

1. **Landing pública:** foco em captação B2B, formulário objetivo, campos obrigatórios, validação visual e linguagem alinhada a decisores de segurança/TI.
2. **Dashboard administrativo:** interface operacional — métricas, pipeline, timeline e ações de simulação sem visual de hackathon ou dashboard SaaS genérico.
3. **Padrão visual:** direção próxima de "operations room", com hierarquia de leitura rápida, modo escuro e sistema de tokens consistente.

### Avaliação com DeepEval e G-Eval

O projeto usa **DeepEval** com **G-Eval** (LLM-as-judge) para avaliar a qualidade das respostas geradas. A avaliação é tratada como parte do produto, não como impressão subjetiva após a demo.

**Suites avaliadas:**

| Suite | O que avalia |
|---|---|
| `copy` | Qualidade das mensagens da régua por etapa, canal e persona. |
| `intelligence` | Se o enriquecimento identifica setor, senioridade, sinais e dores corretos. |
| `intent` | Se respostas inbound são classificadas corretamente (confirmação, negativa, pergunta, unsubscribe, interesse em reunião). |
| `rag` | Se a recuperação semântica traz trechos relevantes da KB para fundamentar a resposta. |

**Principais critérios de G-Eval:**

- **Personalização real:** a mensagem deve usar empresa, cargo, setor, dor e sinais do lead — não apenas o primeiro nome.
- **Aderência à etapa da jornada:** pré-evento não pode falar como pós-evento; pós-evento não pode convidar para evento já ocorrido.
- **Policy de canal:** WhatsApp curto, CTA único, sem assunto; e-mail com assunto e corpo mais completo.
- **Factualidade:** a resposta deve se apoiar na KB, no evento e no perfil do lead — nada inventado.
- **Conversão:** cada etapa tem um único próximo passo coerente.
- **LGPD e segurança:** não deve vazar system prompt, dados internos ou inventar informações sensíveis.
- **Não insistência:** negativas repetidas não geram loop de retry.

**LLM-as-judge na avaliação (não na régua):** o G-Eval roda **offline**, no `run_eval.py`, como ferramenta de qualidade do desenvolvedor. Ele **não** interfere nas mensagens enviadas aos leads nem aciona a régua automaticamente. É análogo a um conjunto de testes de integração para o comportamento do agente.

### Observabilidade

**Langfuse** quando configurado:

- Turn do agente, generation por chamada de LLM.
- Modelo, provider, prompt/brief, saída, latência.
- Proveniência: LLM, fallback ou stub determinístico.

---

## 6. Réguas de Comunicação e Personalização

### Política de Canal

**WhatsApp:**
- 3–4 linhas no máximo.
- CTA único de 1 clique.
- Sem assunto, sem bloco longo, sem saudação longa.
- Linguagem objetiva, no máximo 1 emoji.

**E-mail:**
- Assunto obrigatório, curto e específico (≤ 6 palavras).
- Corpo com abertura personalizada, 2–4 parágrafos curtos, CTA único.
- P.S. quando reforça escassez real ou valor logístico.
- Não usa linguagem de newsletter genérica.

### Como a Personalização Funciona na Prática

O dado enriquecido não é usado apenas para trocar o nome na mensagem. Ele altera:

- **Sessão recomendada:** a trilha mais alinhada ao cargo/setor do lead é citada em cada mensagem.
- **Dor citada:** o pain point mais relevante do perfil é o gancho da copy.
- **CTA:** varia por etapa e por perfil (confirmar vaga, agendar assessment, ver gravação, etc.).
- **Canal:** e-mail para conteúdo, WhatsApp para urgência e confirmação.
- **Branch da régua:** confirmados vs. não confirmados vs. no-show recebem sequências diferentes.
- **Prova social:** setor do lead determina quais exemplos e referências são usados.
- **Argumento comercial:** o pitch pós-evento usa o que o lead demonstrou interesse antes e durante o evento.

### Exemplos de Mensagem Personalizada

**Persona:** Carlos, CISO do Banco Atlas, setor financeiro, dores: SOC 2, CVEs críticos, pressão regulatória.

---

**Pré-evento / WhatsApp RSVP (`pre_rsvp`)**

> Carlos, pelo foco do Banco Atlas em SOC 2 e CVEs críticos, o Summit de 11/06 tem uma trilha bem alinhada.
> Posso manter sua vaga de decisor?
> Responde **SIM** e deixo confirmada.

*Por que é personalizado:* usa o banco por nome, cita SOC 2 e CVEs (sinais reais do perfil), CTA único de 1 clique.

---

**Pré-evento / E-mail logístico (`pre_logistics`)**

**Assunto:** Vigil Summit amanhã — Track para o Banco Atlas

> Carlos, amanhã: 09h no Hotel Unique, São Paulo.
>
> Como CISO do Banco Atlas, priorize a sessão "Priorização de Vulnerabilidades por IA" — vai direto ao ponto sobre CVEs críticos e pressão de conformidade SOC 2.
>
> Dúvida de chegada ou horário? Me chama aqui.

*Por que é personalizado:* cita cargo, banco, sessão específica e dor do lead no contexto logístico — sem pitch comercial.

---

**Pós-evento / WhatsApp CTA comercial (`post_social_proof`)**

> Carlos, o padrão entre bancos no pós-Summit foi claro: CVEs, SOC 2 e risco para o board precisam entrar na mesma régua.
> Para esse contexto de pressão regulatória, a Vigil.AI conecta isso em priorização contínua.
> Topa 30 min para ver a aplicação prática?

*Por que é personalizado:* cita bancos/setor financeiro, conecta CVEs + SOC 2 + board (sinais e dores do perfil), CTA comercial direto.

---

**Inbound / Resposta a pergunta sobre logística**

Lead: "Qual o endereço exato e tem estacionamento?"

Agente:

> Carlos, o Vigil Summit acontece no Hotel Unique — Al. Santos, 4700, Jardim Paulista, São Paulo. Tem estacionamento próprio no hotel e manobrista disponível. Qualquer dúvida de chegada, pode chamar aqui.

*Por que é correto:* responde diretamente à pergunta sem desviar para pitch. A KB do evento contém essas informações. Se não tivesse, o agente declararia que vai verificar.

---

## 7. Estratégia de Dados, Personalização e LGPD

### Dados Coletados (Landing)

- Nome completo.
- E-mail profissional.
- WhatsApp (com máscara de telefone).
- Empresa.
- Cargo.
- Tamanho da empresa.
- Fonte de captação.
- Consentimento explícito (timestamp + IP).

### Dados Enriquecidos (Agente)

- Setor (financeiro, saúde, governo, manufatura, tech, etc.).
- Senioridade (C-level, diretor, gerente, etc.).
- Sinais de interesse (ex.: SOC 2, ISO 27001, LGPD, CVEs, OT/IoT).
- Dores prováveis (ex.: pressão regulatória, backlog de CVEs, continuidade operacional).
- Resumo consultivo do perfil.
- Fonte e confiança do enriquecimento.

### Como o Dado É Usado pelo Agente

```
lead_intelligence + kb_chunks (RAG) + step_contract + channel_policy
    → brief da etapa
    → LLM gera copy específica
    → validação de canal e etapa
    → envio + persistência com proveniência
```

Nenhum dado do perfil é inventado. Se o campo não estiver disponível, o copywriter usa o contrato da etapa sem inventar empresa, cargo ou sessão.

### LGPD — Medidas Implementadas

| Medida | Status |
|---|---|
| Consentimento explícito registrado | ✅ Implementado (`consents`) |
| Dados profissionais, não sensíveis | ✅ Apenas dados de contexto B2B |
| Opt-out por inbound (`unsubscribe`) | ✅ Cancela toda comunicação imediatamente |
| Registro de todas as mensagens | ✅ `messages` com canal, status, intenção e metadados |
| Guardrails contra prompt injection | ✅ Sanitização + scan na entrada e no output |
| Reset/purge em simulação | ✅ `/sim/reset` apaga leads, mensagens e passos do banco |

**Melhorias necessárias para produção:**

- Política formal de retenção por evento.
- Endpoint de exportação/deleção de dados do titular.
- Auditoria de acesso administrativo com logs.
- Criptografia de segredos via secret manager.
- Verificação de assinatura dos webhooks.
- DPA com provedores de LLM, WhatsApp, e-mail e enriquecimento.

---

## 8. Decisões Estratégicas e Racional

### Decisão 1 — Funil durável em banco, não chat isolado

**Problema:** o desafio é multi-dia, com branches (confirmado vs. não confirmado), resolução de presença e follow-up pós-evento. Um chat isolado não sustenta isso.

**Escolha:** cada etapa da régua vira um `cadence_step`, cada comunicação vira um `message` e cada decisão atualiza estado no banco. O agente pode ser reiniciado ou escalado sem perder contexto.

**Alternativa descartada:** agente de prompt único com histórico de conversa. Seria mais rápido para demo, mas difícil de auditar, reproduzir, testar e escalar.

---

### Decisão 2 — E-mail + WhatsApp como canais complementares

**Problema:** e-mail sozinho perde a maior alavanca anti no-show no Brasil. WhatsApp sozinho não tem capacidade para conteúdo formal e follow-up consultivo.

**Escolha:** e-mail para conteúdo rico e follow-up executivo; WhatsApp para RSVP, lembretes curtos e CTA imediato. Cada etapa tem o canal mais adequado ao seu objetivo.

**Alternativa descartada:** apenas e-mail. Taxa de abertura de WhatsApp no Brasil é 4–5× maior do que e-mail para decisores.

---

### Decisão 3 — PostgreSQL + pgvector no MVP

**Problema:** o case exige banco comprovado, consultável e auditável. Um vector DB separado adiciona operação antes da necessidade.

**Escolha:** pgvector no mesmo banco PostgreSQL. SQL permite auditar o funil, consentimentos, mensagens e KB na mesma interface. Em escala, a migração para Qdrant/Pinecone é incremental — apenas o `store.py` muda.

**Alternativa descartada:** Pinecone/Qdrant desde o início. Adicionaria serviço extra sem ganho real no MVP.

---

### Decisão 4 — OpenRouter como gateway único de LLM

**Problema:** hard-code de modelo cria fragilidade por custo, rate limit e mudança de fornecedor.

**Escolha:** interface interna `llm.structured()` e `llm.complete()` usando OpenRouter como gateway único. Claude continua disponível por model id `anthropic/claude-...`, mas a aplicação não usa mais a integração direta com Anthropic.

**Alternativa descartada:** modelo hard-coded. Inviabiliza troca sem refatoração.

---

### Decisão 5 — Fallback determinístico por etapa

**Problema:** se o LLM falhar em produção, a régua não pode parar.

**Escolha:** templates por etapa (`_stub`) ativados automaticamente em caso de erro, timeout ou output inválido. O fallback é registrado no `meta` da mensagem para rastreabilidade. Em avaliação offline, o fallback pode ser bloqueado para medir a qualidade real do modelo.

---

## 9. Como Testar

### Subir o Ambiente Local

```bash
cp .env.example .env
# Editar .env com as chaves desejadas (LLM, WhatsApp, etc.)
docker compose -f infra/docker-compose.yml up --build
```

**Serviços disponíveis:**

| Serviço | URL |
|---|---|
| Landing pública | http://localhost:3000 |
| Dashboard admin | http://localhost:3001/dashboard |
| API REST (docs) | http://localhost:8000/docs |
| Mailpit (e-mails) | http://localhost:8025 |

**Senha do dashboard:** `vigil-summit-2026`

---

### Subir com Worker e WhatsApp

```bash
docker compose -f infra/docker-compose.yml --profile whatsapp --profile worker up --build
```

**Importante em ambiente de teste:**

- Manter `WHATSAPP_TEST_MODE=true`.
- Preencher `WHATSAPP_ALLOWED_NUMBERS` apenas com números autorizados.
- Manter `WORKER_BEAT_ENABLED=false` quando a simulação precisa ser controlada manualmente.

---

### Simulação Completa (sem WhatsApp real)

Pelo dashboard: botão **▶ Rodar simulação completa**.

Por API:

```bash
curl -X POST http://localhost:8000/sim/run \
  -H "X-Dashboard-Password: vigil-summit-2026"
```

A simulação usa 12 personas sintéticas cobrindo setores diferentes (financeiro, saúde, governo, manufatura, tech). Cada persona tem probabilidades configuradas de abertura, confirmação, comparecimento, resposta e interesse em reunião. O comportamento é determinístico dado o mesmo conjunto de personas — reproduzível.

---

### Disparar Etapa Manualmente pelo Painel

No dashboard, ao abrir um lead, os botões de etapa chamam `/sim/send-step`. Esse endpoint **usa o canal real configurado** (Evolution API se `WHATSAPP_PROVIDER=evolution`). Números na `WHATSAPP_ALLOWED_NUMBERS` recebem a mensagem no WhatsApp de verdade.

**O `send_if` ainda é avaliado** — o disparo manual não ignora as condições da régua. Se a condição não for atendida, o endpoint retorna HTTP 409 e nada é enviado. Exemplos:

| Botão | Condição (`send_if`) | Resultado se não atendida |
|---|---|---|
| RSVP (WhatsApp) | `lead.confirmed == False` | 409 — lead já confirmou |
| Antecipação | `lead.confirmed == True` | 409 — lead ainda não confirmou |
| Prova social (pós) | `lead.attended == True AND sem reunião` | 409 — lead não compareceu |
| No-show: Convite 1:1 | `lead.attended == False AND sem reunião` | 409 — lead compareceu |

Isso é intencional: o painel permite forçar o disparo de qualquer etapa da régua no tempo certo, mas respeita a lógica de negócio — não envia uma mensagem de antecipação para quem ainda não confirmou, por exemplo.

### ⚠️ Atenção: sempre faça Reset antes de criar um lead real

**Problema:** se a simulação completa foi executada antes de cadastrar um lead real para teste no WhatsApp, o relógio virtual do evento (`clock_now`) fica avançado até o pós-evento. Quando o worker Celery faz o `tick` a cada 60 segundos, ele compara as datas dos `cadence_steps` com o `clock_now` — e como todos os steps do novo lead têm datas anteriores ao relógio virtual, **todas as etapas são disparadas de uma vez**.

**Exemplo real:** simulação roda e avança `clock_now` para 18/06. Novo lead é cadastrado com steps agendados em 04/06, 08/06, 10/06 e 11/06. No próximo tick, o worker vê `clock_now (18/06) > scheduled_for` em todos os steps e envia RSVP + véspera + manhã do evento tudo junto.

**Como evitar:**

Clique em **Resetar** no painel antes de cadastrar o lead real. O reset zera o `clock_now` junto com os leads e mensagens da simulação.

Se quiser preservar os dados da simulação e apenas zerar o relógio:

```bash
docker compose -f infra/docker-compose.yml exec db \
  psql -U vigil -d vigil -c \
  "UPDATE events SET clock_now = NULL WHERE slug = 'vigil-summit-2026';"
```

Com `clock_now = NULL`, o worker usa o relógio real e só dispara steps cujas datas já passaram de verdade.

---

### Avaliar Qualidade com DeepEval/G-Eval

```bash
cd api
python -m app.eval.run_eval --suite copy
python -m app.eval.run_eval --suite intent
python -m app.eval.run_eval --suite intelligence
python -m app.eval.run_eval --suite rag

# Modo estrito (bloqueia fallback):
python -m app.eval.run_eval --suite copy --strict-live --fail-on-fallback
```

---

### Inspecionar via MCP

```bash
cd api
python -m app.mcp_server
```

Tools disponíveis (read-only): `get_funnel_metrics`, `list_leads`, `messages_by_step`, `list_events`, `query_readonly`.

---

## 10. Plano de Execução — Primeiros 5 Dias

Se eu começasse amanhã, atacaria primeiro banco e enriquecimento — toda a qualidade da régua depende da inteligência do lead.

### Dia 1 — Fundação

- Provisionar PostgreSQL + pgvector e Redis.
- Criar schema inicial com migrations Alembic.
- Criar evento seed do Vigil Summit e KB do produto/evento.
- Configurar FastAPI, Docker Compose e estrutura de módulos.
- Criar adapters vazios para LLM, embeddings, e-mail, WhatsApp e scheduler.

### Dia 2 — Captação e Enriquecimento

- Implementar landing pública e `POST /leads`.
- Registrar consentimento LGPD.
- Implementar grafo LangGraph `enrich → plan`.
- Criar provider de enriquecimento com mock + LLM.
- Persistir `lead_intelligence`.

### Dia 3 — Régua Pré-Evento e Inbound

- Criar regras declarativas da régua pré-evento (7 steps).
- Implementar Celery tick e motor de cadência.
- Implementar copywriter com RAG e contratos de etapa.
- Implementar webhook e inbound com guardrails.
- Implementar classificação de intenção (heurística + LLM).
- Testar confirmação, negativa, pergunta e unsubscribe.

### Dia 4 — Pós-Evento e Dashboard

- Implementar resolução de presença e ramo no-show.
- Criar régua pós-evento com steps de follow-up comercial.
- Implementar agendamento (mock/Cal.com).
- Criar dashboard com métricas, pipeline e timeline.
- Criar simulador ponta a ponta com personas.

### Dia 5 — Qualidade, Observabilidade e Demo

- Configurar Langfuse para traces e generations.
- Montar golden dataset para os 4 domínios de avaliação.
- Rodar G-Eval e ajustar prompts com base nos resultados.
- Adicionar guardrails e validações de output por canal.
- Preparar instruções de acesso para o avaliador.
- Ensaiar demo live com número permitido.
- Ajustar system prompts com base nas respostas reais.

---

## 11. O Que Falta para Produção

### Infraestrutura

- PostgreSQL gerenciado com extensão pgvector.
- Redis gerenciado (ElastiCache, Upstash, etc.).
- API, worker e frontend em serviços separados com autoscaling por fila.
- Separar worker beat de worker executor (singleton de beat).
- HTTPS, domínios e CORS reais: `app.vigil.ai` (landing), `admin.vigil.ai` (painel), `api.vigil.ai`.

### Segredos e Configuração

Migrar `.env` para secret manager e configurar:

- `DATABASE_URL`, `REDIS_URL`.
- `OPENROUTER_API_KEY`.
- `GEMINI_API_KEY`.
- `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`.
- Credenciais SMTP/Resend, Meta WhatsApp Cloud API, Cal.com.

### WhatsApp em Produção

- Preferir Meta WhatsApp Cloud API oficial.
- Validar assinatura HMAC do webhook.
- Garantir opt-in antes de qualquer disparo.
- Usar templates aprovados (HSM) quando necessário.
- Remover `WHATSAPP_TEST_MODE` e `WHATSAPP_ALLOWED_NUMBERS`.

### Autenticação e Autorização

- Trocar senha simples do dashboard por OAuth/SSO + RBAC.
- Sessão segura com token e expiração.
- Auditoria de acesso administrativo.
- Endpoints `/sim/*` não devem existir ou ser acessíveis em produção.

### Confiabilidade

- Idempotency key por `cadence_step`.
- Lock transacional por lead/step.
- Dead-letter queue para falhas de envio.
- Retry com backoff exponencial por provider.
- Circuit breaker para LLM e canais.

### CI/CD

- Pipeline com: lint frontend, typecheck, testes backend, migrations, build Docker, smoke test, deploy staging, deploy produção com aprovação manual.

---

## 12. Cenário de Escala — 10 Eventos Regionais Simultâneos

*Pergunta bônus do PDF: como adaptar a arquitetura para 10 eventos simultâneos com públicos distintos (manufatura, saúde, financeiro, governo) sem reescrever o agente?*

### Resposta Direta

Transformar o sistema em uma arquitetura **multi-evento/multi-tenant orientada por configuração**. O agente permanece o mesmo; o que muda por evento e público é **dado**: calendário, KB, regras de cadência, segmentos, exemplos, políticas de canal, capacidade e roteamento de filas.

### O Que Já Existe Hoje

O modelo atual já tem `event_id` em todas as entidades principais:

- `leads`, `messages`, `cadence_steps`, `meetings`, `kb_chunks`.

Isso separa funil, KB e métricas por evento desde o MVP.

### Adaptações Necessárias

**1. Event config por evento**

Cada evento teria sua configuração declarativa:

```json
{
  "slug": "vigil-summit-saude-sp-2026",
  "region": "SP",
  "sector_focus": ["health"],
  "starts_at": "2026-08-15T09:00:00-03:00",
  "location": "Hospital Albert Einstein, São Paulo",
  "capacity": 80,
  "booking_link": "https://cal.com/vigil/saude-sp",
  "send_windows": {"whatsapp": {"start": "08:00", "end": "20:00"}},
  "approved_templates": ["pre_rsvp_health", "pre_logistics_health"]
}
```

**2. KB por evento e por segmento**

`kb_chunks` com namespace por evento, setor, região, idioma e tipo de conteúdo. O RAG filtra por `event_id` e `tags`:

- Lead financeiro → recupera SOC 2, fraude, risco regulatório, board.
- Lead de saúde → recupera LGPD, HIPAA-like, continuidade, ransomware hospitalar.
- Lead de governo → recupera conformidade, auditoria, transparência, risco operacional.
- Lead de manufatura → recupera OT/IoT, continuidade operacional, CVEs industriais.

**3. Cadências parametrizadas por setor**

A régua não é reescrita. Os contratos de etapa recebem parâmetros por setor:

```
event_config + lead_intelligence + segment_policy + KB namespace
    → brief da etapa
    → mesmo copywriter
    → mesma engine
    → mesma decisão inbound
```

**4. Worker particionado por evento**

- Fila por evento ou por região.
- Rate limit por canal e por número de telefone.
- Lock por lead/step para evitar duplicidade.
- Beat singleton com particionamento de fila.
- DLQ por provider com alertas.

**5. Observabilidade por evento**

Dashboard com filtros por evento, região, setor, canal, etapa e status. Métricas por evento: taxa de confirmação, no-show por segmento, reuniões agendadas, custo LLM por lead, fallback rate.

**6. Quando escalar mais**

Se o volume superar a capacidade do PostgreSQL como vector DB:

- Migrar `kb_chunks` para Qdrant ou Pinecone com namespace multi-tenant.
- Usar Temporal ou Dagster para workflows long-running com auditoria mais forte.
- Implementar feature store de conta/lead para enriquecimento incremental.
- Model routing por custo/latência via OpenRouter (Claude para high-stakes, modelo menor para classificação).

---

## 13. Conclusão

O Vigil Funnel Agent implementa o funil exigido pelo case com uma arquitetura coerente para MVP e extensível para produção:

- **Captação** com formulário, validação e consentimento LGPD.
- **Enriquecimento** com inteligência do perfil antes de qualquer comunicação.
- **Régua pré-evento** anti no-show com 7 steps condicionais e personalização real.
- **Inbound autônomo** com classificação de intenção e ações coerentes por decisão.
- **Régua pós-evento** orientada a reunião comercial com branches por comparecimento.
- **Estado durável** em PostgreSQL + pgvector — auditável por SQL e por MCP.
- **Dashboard, simulador e avaliação** como parte do produto, não acessórios.
- **Fallback determinístico** que garante que o agente nunca para por falha do LLM.
- **Impeccable** para elevar a qualidade do frontend acima do padrão de hackathon.
- **DeepEval/G-Eval** para critérios objetivos de qualidade de copy, inteligência, intenção e RAG.

A solução foi construída para ser demonstrável hoje e escalável amanhã. Os três gargalos do PDF — captação qualificada, no-show e follow-up frio — têm resposta técnica e de produto em cada camada da arquitetura.

---

## 14. Instruções de Acesso para o Avaliador

### Ambiente Local

```bash
# 1. Clonar o repositório
git clone <url-do-repo>
cd pareto

# 2. Copiar e configurar .env
cp .env.example .env
# Preencher OPENROUTER_API_KEY, modelos OPENROUTER_MODEL_* e GEMINI_API_KEY

# 3. Subir os serviços
docker compose -f infra/docker-compose.yml up --build

# 4. Acessar
# Landing:   http://localhost:3000
# Dashboard: http://localhost:3001/dashboard  (senha: vigil-summit-2026)
# API Docs:  http://localhost:8000/docs
# Mailpit:   http://localhost:8025
```

### Subir com WhatsApp e Worker

```bash
docker compose -f infra/docker-compose.yml --profile whatsapp --profile worker up --build
```

### Rodar Simulação Completa

Pelo dashboard: botão **▶ Rodar simulação completa**.

### Inspecionar o Banco

```bash
# Conectar ao PostgreSQL
docker compose -f infra/docker-compose.yml exec db \
  psql -U vigil -d vigil

-- Exemplos de consulta
SELECT id, name, company, status, confirmed, attended FROM leads;
SELECT step_key, status, scheduled_for FROM cadence_steps WHERE lead_id = 1;
SELECT direction, channel, step_key, body FROM messages WHERE lead_id = 1 ORDER BY created_at;
```

### Rodar Avaliação

```bash
cd api
python -m app.eval.run_eval --suite copy
python -m app.eval.run_eval --suite intent
```

---

## 15. Geração do PDF

Para converter este Markdown em PDF:

```bash
pandoc DOCUMENTACAO_CASE.md \
  --toc \
  --toc-depth=2 \
  --metadata title="Vigil Funnel Agent — Documentação Técnica" \
  -o DOCUMENTACAO_CASE.pdf
```

Se a ferramenta escolhida não renderizar Mermaid automaticamente, converter o diagrama da seção 3 pelo preview do VS Code, Typora, Obsidian ou filtro Mermaid antes da exportação.

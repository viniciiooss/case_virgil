---
name: Vigil Funnel Agent
description: Painel editorial Kinpaku (claro + escuro, inspirado em impeccable.style) para monitorar um agente autônomo de funil B2B
colors:
  paper: "#f7f5ec"
  paper-raised: "#fcfbf6"
  paper-sunken: "#efece0"
  ink: "#242218"
  ink-muted: "#58554c"
  ink-faint: "#74726a"
  kinpaku: "#e6b422"
  kinpaku-ink: "#8a6410"
  patina: "#3aa0a0"
  patina-deep: "#1f7373"
  rule: "#3c382b1f"
  status-registered: "#57534e"
  status-enriched: "#075985"
  status-engaging: "#78350f"
  status-attended: "#3730a3"
  status-no-show: "#991b1b"
  status-following-up: "#5b21b6"
  status-meeting: "#065f46"
  status-unsubscribed: "#52525b"
typography:
  display:
    fontFamily: "var(--font-cormorant), Georgia, serif"
    fontSize: "clamp(2.5rem, 5vw, 3rem)"
    fontWeight: 600
    lineHeight: 1.05
    letterSpacing: "normal"
  title:
    fontFamily: "var(--font-cormorant), Georgia, serif"
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "normal"
  body:
    fontFamily: "var(--font-albert), 'Avenir Next', system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.6
    letterSpacing: "normal"
  label:
    fontFamily: "var(--font-albert), 'Avenir Next', system-ui, sans-serif"
    fontSize: "0.6875rem"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "0.06em"
  mono:
    fontFamily: "var(--font-mono), ui-monospace, 'JetBrains Mono', Menlo, monospace"
    fontSize: "0.75rem"
    fontWeight: 400
    lineHeight: 1.4
    letterSpacing: "normal"
rounded:
  sm: "6px"
  md: "8px"
  lg: "12px"
  xl: "16px"
  "2xl": "20px"
spacing:
  xs: "6px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "40px"
components:
  button-primary:
    backgroundColor: "{colors.brand}"
    textColor: "{colors.slate-100}"
    rounded: "{rounded.md}"
    padding: "10px 16px"
  button-primary-hover:
    backgroundColor: "{colors.brand}"
    textColor: "{colors.slate-100}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.slate-300}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
  input-field:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.slate-100}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
  status-chip:
    backgroundColor: "transparent"
    textColor: "{colors.slate-300}"
    rounded: "{rounded.sm}"
    padding: "2px 6px"
  metric-card:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.slate-100}"
    rounded: "{rounded.lg}"
    padding: "12px"
---

# Design System: Vigil Funnel Agent

## 1. Overview

**Creative North Star: "The Kinpaku Ledger"**

Um **livro-razão editorial** sobre papel marfim quente, inspirado em [impeccable.style](https://impeccable.style/): o painel decodifica os sinais de cada lead (intenção, engajamento, risco de no-show, prontidão comercial) com a calma de uma página impressa, não a tensão de um terminal escuro. *Kinpaku* (金箔) é a folha de ouro japonesa — aqui o ouro é o único acento que carrega peso, usado com a parcimônia de quem aplica folha de ouro à mão. Tudo o mais é tinta marrom-quente sobre papel, separado por réguas hairline.

A estética é **editorial e contida** em **dois modos** (claro papel / escuro lacquer), alternados por um toggle sol/lua que persiste a escolha e abre seguindo o sistema (`prefers-color-scheme`), como o impeccable.style. No claro é papel marfim com tinta marrom; no escuro é **lacquer quase-preto quente** (`oklch(7% .006 95)`, não preto morto) com texto marfim. Em ambos: títulos em serif (Cormorant Garamond), corpo em sans humanista (Albert Sans), dado em mono, e **ouro + patina como acentos constantes**. Densidade quando o operador precisa (tabela de pipeline), respiro generoso em volta. A profundidade vem de **camadas** (`paper` → `paper-raised` → `paper-sunken`, que invertem no escuro) e bordas de 1px, não de sombra. Métrica existe para decidir, não para enfeitar.

Este sistema **rejeita** quatro coisas (herança do PRODUCT.md): o **SaaS dashboard genérico** (grade de cards idênticos, donut charts, hero-metric clonado), a **ferramenta de CRM "fofa"** (mascote, gradiente pastel, emoji em excesso, buzzword), a **demo de hackathon crua** (tabela sem hierarquia, cor de status aleatória) e o **compliance corporativo dos anos 2010** (azul-marinho institucional, denso e sem alma). E rejeita o próprio reflexo do "dashboard escuro porque ferramenta fica legal no escuro" — aqui a escolha é papel, deliberadamente.

**Key Characteristics:**
- Dois temas (claro papel / escuro lacquer) via toggle por classe `light`/`dark` em `<html>`; padrão segue o sistema, escolha persiste.
- Ouro (kinpaku) é a única voz de acento em ambos os temas; patina-teal marca interação.
- Tipografia editorial: serif para títulos, sans humanista para corpo, mono para dado.
- Estado é semântica — status e intenção têm sistema de cor consistente, nunca ad hoc.
- Profundidade por camada e borda hairline; sombra quase ausente.
- Restraint: muito ar, cor rara, hierarquia por tipo e peso, não por caixa colorida.

## 2. Colors

Papel marfim quente, tinta marrom, uma única voz de ouro e uma paleta semântica de estado calibrada para AA sobre claro.

### Primary
- **Kinpaku Gold** (`#e6b422`, token `kinpaku`): a folha de ouro. Usada como *fill* em acentos pontuais e estados de conversão; rara por princípio.
- **Kinpaku Ink** (`#8a6410`, token `kinpaku-ink`, OKLCH `52% .105 78` ≈ 4.8:1 no papel): o ouro como **texto** legível. Voz de acento: rótulo de marca (`VIGIL.AI` em mono), valores-chave de contadores, "Inteligência do agente", `→` da linha no hover, intent na conversa.

### Secondary
- **Patina** (`#3aa0a0` / deep `#1f7373`): o teal-pátina (oxidação do ouro). Reservado a **interação**: links, anel de foco (`:focus-visible`), e a identidade do *agente* na conversa (balão outbound `patina/10`, borda `patina/30`). Nunca decorativo.

### Neutral
- **Paper** (claro: `#f7f5ec` base, `#fcfbf6` raised, `#efece0` sunken): as três camadas. `paper` é o corpo; `raised` é card/superfície; `sunken` é cabeçalho de tabela, hover de linha e bloco de inteligência. No **escuro** a escada inverte e fica lacquer quente: `oklch(7% .006 95)` base, `11%` raised, `15%` sunken (`raised`/`sunken` ficam *mais claros* que o corpo). Profundidade é esta escada, não sombra.
- **Ink ramp** (claro: `#242218` → `#58554c` → `#74726a`; escuro: `91%` → `72%` → `60%`): a escada de tinta. `ink` para títulos e corpo forte; `ink-muted` para corpo secundário e legendas; `ink-faint` só para metadados terciários e o traço "–". Contraste verificado nos dois temas: claro 14.6 / 6.8 / 4.4:1, escuro 16.0 / 8.5:1.
- **Rule**: a régua hairline de 1px que separa tudo (claro `oklch(25% .02 95 / .12)`, escuro `oklch(78% 0 0 / .14)`). É a borda padrão.

### Theming
Todos os tokens de cor são **CSS custom properties** que trocam de valor sob `html.light` vs `html.dark` (`web/app/globals.css`). Componentes referenciam os tokens (`paper`, `ink`, `kinpaku-ink`, `patina-deep`, `rule`) e adaptam de graça. As **tintas semânticas de badge** (verde/vermelho/âmbar... via cores literais do Tailwind) trazem variante `dark:` própria (tinta clara + texto `/300`), pois precisam de calibração distinta sobre lacquer. Um script inline no `<head>` resolve o tema antes da pintura (localStorage → senão sistema), evitando flash.

**The Constant-Accent Rule.** Ouro e patina são os **mesmos papéis** nos dois temas (só ajustam luminância para AA: ouro-texto `52% .105 78` no claro, `80% .135 82` no escuro). A identidade não muda com o tema; só o substrato (papel ↔ lacquer) muda.

### Status & Intent (semantic; the heart of the system)
Cada estado do lead e cada intenção tem uma cor fixa, agora como **tinta suave (`/15`–`/20`) + texto escuro do mesmo matiz (`/700`–`/900`)** — calibrado para AA sobre papel. Nunca trocar o matiz de um estado.
- **Registered** — stone `#57534e`. Inscrito, neutro.
- **Enriched** — sky `#075985`. Inteligência coletada.
- **Engaging / Question / Reschedule** — amber `#78350f`. Conversa, dúvida, remarcação.
- **Attended** — indigo `#3730a3`. Compareceu.
- **No-show / Decline** — red `#991b1b`. O risco que o produto combate.
- **Following-up / Interested-meeting** — violet `#5b21b6`. Pós-evento, prontidão comercial.
- **Meeting-scheduled / Confirm** — emerald `#065f46`. O resultado de negócio. Único verde, reservado a conversão.
- **Unsubscribed** — zinc `#52525b`. Saiu; cinza apagado de propósito.

### Named Rules
**The One Voice Rule.** O ouro (`kinpaku` / `kinpaku-ink`) é a única cor de marca fora da paleta semântica de estado. Aparece em ≤10% de qualquer tela. Sua raridade é o que o faz ler como folha de ouro, não como destaque-marca-texto.

**The Patina-Is-Interaction Rule.** O teal-pátina é exclusivo de interação: link, foco, e a voz do agente. Não é decoração nem um segundo acento de marca; se algo é clicável ou é o agente falando, é patina.

**The State-Is-Color Rule.** Verde é exclusivo de conversão (reunião/confirmação). Vermelho é exclusivo de perda (no-show/recusa). Nenhum desses matizes é decorativo. "Um toque de cor" é ouro, patina, ou nada.

## 3. Typography

**Display Font:** **Cormorant Garamond** (`var(--font-cormorant)`, fallback Georgia serif) — serif editorial de alto contraste, para títulos. É a assinatura do estilo impeccable.
**Body Font:** **Albert Sans** (`var(--font-albert)`, fallback Avenir Next/system) — sans humanista limpa, para UI, corpo, rótulos, botões.
**Mono Font:** **JetBrains Mono** (`var(--font-mono)`) — para todo dado discreto e auditável: contadores `↑↓`, IDs, `booking_ref`, timestamps, valores de métrica, e o wordmark `VIGIL.AI`.

**Character:** o par serif+sans é um eixo de contraste real (não dois sans parecidos): **título em serif Cormorant, corpo em sans Albert, dado em mono**. A serif dá a voz editorial-impressa; a sans some na tarefa; a mono alinha números (`tabular-nums`) e marca o que é dado-de-máquina.

### Hierarchy
- **Display** (Cormorant, 600, `clamp(2.5rem,5vw,3rem)`, line-height 1.05): título da landing ("Vigil Summit 2026") e do login. `text-balance` em h1.
- **Title** (Cormorant, 600, `1.5rem`/`text-2xl` e `text-lg`): cabeçalho do painel ("Vigil Funnel Agent"), nome do lead no detalhe, títulos de card.
- **Section label** (Albert, 600, `0.875rem`/`text-sm`, ink): rótulos de seção ("Pipeline de leads", "Detalhe do lead").
- **Body** (Albert, 400, `0.875rem`/`text-sm`, ink/ink-muted, line-height 1.6): conversa, descrições, corpo. Prosa em 65–75ch onde houver texto corrido (resumos).
- **Label** (Albert, 500, `0.6875rem`/`text-[11px]`, tracking `0.06em`, MAIÚSCULAS curtas): rótulos de métrica, eyebrows de campo, cabeçalho de tabela. ≤4 palavras.
- **Mono** (JetBrains Mono, 400, `0.75rem`/`text-xs`, `tabular-nums`): dado auditável. Aplicada via `font-mono`.

### Named Rules
**The Data-In-Mono Rule.** Todo dado discreto e auditável — contadores, IDs, referências, chaves de etapa, horários, valores de métrica — vai em mono com `tabular-nums`. Prosa em sans, título em serif, evidência em mono.

**The Serif-For-Names Rule.** Cormorant é reservado a títulos e nomes próprios (do produto, do evento, do lead). Não usar serif em rótulo de UI, botão ou dado — isso é trabalho da sans e da mono.

**The No-Shout Rule.** Maiúsculas só em rótulos ≤4 palavras. Nenhuma frase em caixa-alta.

## 4. Elevation

O sistema é **quase plano**. Profundidade vem primeiro de **camadas de papel e bordas hairline** (`paper` recuado, `paper-raised` elevado, `paper-sunken` para cabeçalho/hover/interno) mais a régua de 1px. Sobre isso, dois recursos **sutis e opacos** dão refino editorial — **nunca glass/blur** (proibido, ver Don'ts):

- **Sombra-de-papel** (tokens `--shadow-rest`/`--shadow-lift`, classes `.shadow-paper`/`.shadow-paper-lift`): sombra quente, baixa e suave, só nos **cards focais** (detalhe do lead, card do formulário da landing). No escuro, sombra preta some — a profundidade vira um halo quente + anel de ouro a 8%.
- **Kinpaku edge** (`.gold-edge`): um fio de ouro de 1px no **topo** de superfícies elevadas focais, com gradiente que esmaece nas pontas — folha de ouro pegando luz. Só no topo, nunca lateral (não é side-stripe).
- **Lift no hover** (`.lift`): superfícies clicáveis (cards de lead no mobile) sobem 1px e aprofundam a sombra em `160ms` ease-out; respeita `prefers-reduced-motion` (sem translate, só cor/sombra).

### Named Rules
**The Paper-Depth Rule.** Hierarquia de superfície é resolvida primeiro pela escada de papel e borda hairline. Sombra-de-papel entra só para **destacar o card focal** (1–2 por tela), não para empilhar tudo. Se precisou de sombra para separar duas superfícies comuns, troque a camada de papel primeiro.

**The Gilded-Focus Rule.** O fio de ouro (`.gold-edge`) e a sombra-de-papel são reservados a **superfícies focais** — o card de detalhe e o formulário de conversão. Gildar toda linha/card seria slop; a folha de ouro vale pela raridade, como na vida real.

**No-Glass.** Nenhum `backdrop-filter`/blur/card translúcido decorativo. Profundidade é sombra-de-papel opaca, camada e ouro — nunca vidro (ban do impeccable).

## 5. Components

### Buttons
- **Shape:** cantos de 6px (`rounded-md`).
- **Primary:** fundo `ink` (`#242218`), texto `paper`, padding `10px 16px`. Botão sólido tinta-sobre-papel é a ação primária ("Confirmar inscrição", "Rodar simulação", "Entrar") — sóbrio, editorial, não colorido. `hover:bg-ink/90`.
- **Hover / Focus:** transição de cor; foco visível patina via `:focus-visible` global. `disabled` a `opacity-40/50` com `cursor-not-allowed`.
- **Ghost / Secondary:** borda `rule`, texto `ink-muted`, `hover:bg-paper-sunken`. Para ações secundárias ("Resetar", "↻", "disparar etapa").

### Chips / Badges (signature)
- **Status & Intent:** o componente assinatura. Tinta suave (`/15`–`/20`) do matiz semântico + texto escuro (`/700`–`/900`) do mesmo matiz, calibrado para AA sobre papel; `rounded` 6px, padding `2px 6px`, `text-[10px]`. Mapa fixo (ver §2).
- **Segundo canal obrigatório (daltonismo):** cada badge carrega um **glifo + rótulo pt-BR**, nunca cor sozinha. Status: `• Inscrito`, `✦ Enriquecido`, `◐ Em conversa`, `◆ Presente`, `✕ No-show`, `↻ Follow-up`, `★ Reunião agendada`, `⊘ Descadastrado`. Intenção: `✓ Confirmou`, `✕ Recusou`, `↻ Remarcar`, `? Pergunta`, `★ Quer reunião`, `⊘ Descadastrar`, `· Outro`. O enum cru fica no `title`/`aria-label`.
- **Booleanos (confirmado/presente):** marca `✓` (emerald) vs `–` (slate), com `aria-label` — também segundo canal, nunca só cor.
- **Step counters:** chip neutro `white/5` + borda `white/10`, com o valor em Signal Lilac, em Geist Mono.

### Cards / Containers
- **Corner Style:** 12–20px (`rounded-xl`/`rounded-2xl`); quanto maior o container, maior o raio.
- **Background:** vidro escuro — `ink/50`–`ink/60` para cards de métrica e formulário, `white/5` para superfícies internas (caixa de inteligência, balões).
- **Shadow Strategy:** nenhuma em repouso (ver §4). Separação por borda `white/10`.
- **Border:** hairline `white/10` (1px translúcido). Estados especiais ganham borda colorida `/30` (ex.: reunião agendada em emerald `/30` sobre `emerald/10`).
- **Internal Padding:** `12px` (métrica) a `24px` (cards de formulário).

### Inputs / Fields
- **Style:** fundo `black/30`, borda `white/10`, `rounded-lg`, `text-sm`, `outline-none`. Rótulo em slate-400 acima.
- **Focus:** borda muda para Signal Lilac (`focus:border-brand-soft`). **Placeholder precisa atingir 4.5:1** — o slate padrão claro demais é proibido (ver Don'ts).
- **Error:** mensagem em `red-400`, `text-xs`, abaixo do campo.

### Navigation
- Sem nav-bar pesada. Links de texto discretos: slate-400/500 em repouso, `hover:text-slate-200/300`, `text-xs`. Travessia landing ↔ painel via link textual com seta ("painel interno →", "← landing").

### Pipeline Table (signature)
- Tabela densa de leads (≥640px): `table-fixed` + `colgroup`; cabeçalho `white/5` com rótulos `text-xs uppercase` slate-300; linhas separadas por `border-white/5`, realce no hover (`hover:bg-white/[0.04]`), alinhadas ao centro vertical. Lead em duas linhas (nome medium slate-100, `empresa · cargo` slate-400) com affordance `→` que acende em Signal Lilac no hover. Coluna de mensagens em mono (`↑out ↓in`). A linha inteira é clicável **e focável por teclado** (`tabindex=0`, `role=button`, `aria-label`, Enter/Espaço), desabilitada durante mutação.
- **Mobile (<640px):** a tabela de 7 colunas é ilegível espremida; abaixo de `sm` ela vira **cards empilhados** (`<button>` por lead, alvo de toque generoso) com o mesmo dado reorganizado. Tabela e cards são views exclusivas por breakpoint, não scroll horizontal.

### Funnel Metrics (signature)
- Sete cards de métrica numa fileira (`lg:grid-cols-7`, reflow para 4/2 em telas menores). Valor em Geist Mono `tabular-nums`; rótulo maiúsculo slate-300.
- **The Pending-Not-Zero Rule.** O funil é uma sequência (Inscritos → Confirmados → Presentes → Reuniões). Uma métrica a jusante cujo estágio anterior ainda não produziu resultado mostra **`·` + "aguardando"** em `ink-faint`, nunca um `0`/`0%` gritante. Zero só aparece sólido quando é um zero *real*. O realce emerald (`good`) só dispara com dado de verdade.

### Lead Drill-down (signature)
- Painel lateral de detalhe em `paper-raised`: nome em serif, botões de "disparar etapa", bloco de inteligência em `paper-sunken`, banner de reunião agendada (emerald), e a thread de conversa — balões inbound em `paper-sunken` (lead) vs. outbound em `patina/10` com borda `patina/30` (agente), metadados em label maiúsculo `text-[10px]`.

## 6. Do's and Don'ts

### Do:
- **Do** manter o ouro (kinpaku) como voz de marca única: acento e ênfase, ≤10% da tela (The One Voice Rule). Patina-teal só para interação/agente (The Patina-Is-Interaction Rule).
- **Do** usar a paleta semântica fixa para status e intenção — emerald só para conversão, red só para perda (The State-Is-Color Rule).
- **Do** resolver profundidade pela escada de papel (`paper-raised`/`paper-sunken`) e borda hairline `rule` de 1px; sombra quase ausente (The Paper-Depth / Flat-Paper Rules).
- **Do** dar a cada badge de estado um segundo canal além da cor — glifo + rótulo pt-BR no badge, enum no `title`/`aria-label` (adotado). Daltonismo é requisito explícito do PRODUCT.md.
- **Do** manter o corpo em `ink`/`ink-muted` (tokens que trocam por tema); verificado AA nos dois (claro 14.6/6.8/4.4:1, escuro 16.0/8.5:1). Ouro como texto usa sempre `kinpaku-ink` (claro ~5.1:1, escuro ~11:1), nunca o `kinpaku` claro de fill.
- **Do** usar tokens (`paper`, `ink`, `kinpaku-ink`, `patina-deep`, `rule`) em vez de cores literais sempre que possível — eles trocam de tema sozinhos. Para tintas semânticas de badge (cores literais Tailwind), sempre dar a variante `dark:` par.
- **Do** usar serif (Cormorant) só em títulos e nomes próprios (The Serif-For-Names Rule); UI/rótulo/botão em Albert Sans; dado em mono (The Data-In-Mono Rule).
- **Do** tornar linhas de pipeline focáveis por teclado (`tabindex=0`, `role=button`, `aria-label`, handler Enter/Espaço) com anel de foco patina via `:focus-visible` global. Desabilitar (`tabindex=-1`, `aria-disabled`) durante mutação.
- **Do** honrar `prefers-reduced-motion` (bloco global em `globals.css`).

### Don't:
- **Don't** construir um **SaaS dashboard genérico**: nada de grade infinita de cards idênticos, donut charts decorativos, nem o template hero-metric clonado.
- **Don't** deixar o painel parecer uma **ferramenta de CRM "fofa"**: sem mascote, gradiente pastel, enxurrada de emoji ou copy publicitária (supercharge, seamless, leverage, transform).
- **Don't** entregar uma **demo de hackathon crua**: tabela sem hierarquia, espaçamento irregular ou cor de status aleatória — estado é sistema, não cor jogada.
- **Don't** cair no **compliance corporativo dos anos 2010** nem voltar ao reflexo "dashboard escuro porque ferramenta": o tema é papel claro, deliberadamente.
- **Don't** usar `border-left`/`border-right` > 1px como faixa colorida de destaque. Borda inteira, tinta de fundo ou número/ícone à frente.
- **Don't** usar texto em gradiente (`background-clip: text`), glassmorphism, ou eyebrow maiúsculo tracado acima de toda seção.
- **Don't** introduzir uma segunda cor de marca concorrente com o ouro; "mais cor" é ouro, patina ou nada.
- **Don't** usar `kinpaku` claro (`#e6b422`) como texto sobre papel (falha contraste) — só como fill; texto-ouro é sempre `kinpaku-ink`.

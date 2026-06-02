# Product

## Register

product

> Default é `product` (o painel interno carrega a complexidade do projeto). A
> landing de captação (`/`) é uma superfície **brand co-primária**: ao trabalhar
> nela, sobreponha o register para `brand` e leia `reference/brand.md`.

## Users

Dois públicos, uma só plataforma — o **Vigil Funnel Agent**, agente autônomo de IA
que conduz o funil do *Vigil Summit 2026* da captação à reunião comercial.

- **Operador / time comercial Vigil.AI (painel `/dashboard`)** — primário. Acompanha
  um funil de eventos B2B em tempo real: quantos inscreveram, confirmaram,
  compareceram, viraram reunião. Precisa enxergar *onde cada lead está na régua*,
  ler a conversa 1:1 que o agente teve com ele, e disparar/forçar etapas
  manualmente quando quiser intervir. Contexto de uso: monitoramento ao vivo
  durante a campanha do evento, em desktop, sob pressão de meta (comparecimento
  > 70%, conversão em reuniões). A tarefa não é "explorar dados": é *confiar no
  agente e saber quando intervir*.
- **Decisor B2B convidado (landing `/`)** — CISO, CTO, diretor de TI, gestor de
  risco. Recebe o convite, chega com pouco tempo e muito ceticismo, precisa
  entender em segundos se o evento vale a vaga (exclusivo, 120 decisores) e se
  inscrever sem fricção. Tarefa: confirmar que é sério, preencher, sair.

## Product Purpose

Provar — de ponta a ponta e **rodável sem nenhuma chave de API** — que um agente
autônomo de IA pode atacar os três gargalos de eventos B2B (**leads não
qualificados, no-show, follow-up frio**) e transformar inscritos em reuniões
comerciais com personalização real, não disparos genéricos.

O painel existe para tornar esse comportamento autônomo **legível e confiável**:
o operador precisa ver o agente trabalhando (enriquecimento, régua de mensagens,
classificação de intenção, agendamento) e medir o resultado de negócio
(comparecimento sobre confirmados, taxa de no-show, reuniões agendadas). Sucesso
do produto = o operador olha o painel e *entende em segundos* a saúde do funil e
exatamente quais leads merecem atenção humana.

A landing existe para alimentar esse funil com a credibilidade que o público
(decisores de segurança) exige antes de dar o e-mail corporativo.

## Brand Personality

Três palavras: **vigilante, preciso, autônomo.**

Voz de quem entende de segurança falando para quem entende de segurança: direta,
factual, sem inflar. Confiança de especialista, não entusiasmo de vendedor. O
produto trata de *risco* e *evidência* — a interface deve transmitir controle e
clareza, nunca ansiedade ou hype. No painel, a emoção-alvo é **confiança
operacional** (eu sei o que está acontecendo e posso agir). Na landing,
**credibilidade e exclusividade** (isto é sério, a vaga é escassa).

Tom em pt-BR. Números e estados primeiro; adjetivos só quando carregam
informação.

## Anti-references

O produto **NÃO** deve parecer:

- **SaaS dashboard genérico.** Sem grade infinita de cards idênticos, sem donut
  charts decorativos, sem o template "hero-metric" (número gigante + label +
  gradiente) clonado de Stripe/Linear sem propósito. Métrica existe para decidir,
  não para enfeitar.
- **Ferramenta de marketing/CRM "fofa".** Sem mascote, sem gradiente pastel, sem
  enxurrada de emoji, sem copy publicitária (supercharge, seamless, leverage,
  transform). O público é cético por profissão.
- **Demo de hackathon cru.** Sem tabela sem hierarquia, espaçamento irregular,
  cores de status aleatórias. Cada estado (status, intenção) tem semântica e
  precisa ler como sistema, não como cor jogada.
- **Software de compliance corporativo dos anos 2010.** Sem azul-marinho
  institucional denso e formal demais. Sério não é sinônimo de sem alma.

## Design Principles

1. **Legibilidade do autônomo acima de tudo.** O valor do produto é um agente que
   age sozinho; a interface tem que tornar esse trabalho visível e auditável. Toda
   tela responde "o que o agente fez e por quê" antes de qualquer ornamento.
2. **Estado é semântica, não decoração.** Status de lead e intenção de mensagem
   carregam significado operacional — devem ter um sistema de cor/forma
   consistente e legível (inclusive para daltônicos), nunca cores ad hoc.
3. **Confiança por evidência, não por afirmação.** Mostrar a conversa real, os
   sinais enriquecidos, os números do funil. O produto prova; não anuncia. (vale
   para a copy da landing também: prova social e escassez reais, não buzzword.)
4. **Densidade calma.** É um painel de monitoramento denso, mas a hierarquia
   (o que importa agora vs. contexto) deve manter a leitura tranquila sob pressão.
5. **Intervenção a um clique de distância.** Onde o humano pode/precisa agir
   (forçar etapa, rodar simulação, abrir lead), a ação é óbvia e direta — sem
   esconder o controle atrás de menus.

## Accessibility & Inclusion

- **Alvo WCAG 2.1 AA.** Texto corpo ≥ 4.5:1; texto grande ≥ 3:1. Atenção especial
  ao tema escuro atual: cinzas tipo `slate-400/500` sobre fundo escuro estão no
  limite — verificar contraste real, em especial placeholders, legendas e a copy
  `text-[10px]/[11px]`.
- **Daltonismo é requisito explícito.** Os badges de status de lead e de intenção
  hoje dependem **só de cor** (verde/vermelho/âmbar...). Adicionar um segundo canal
  — ícone, forma, prefixo textual ou padrão — para que confirmado/recusado/no-show
  sejam distinguíveis sem percepção de cor.
- **Teclado e foco.** Linhas de tabela clicáveis e botões de "disparar etapa"
  precisam ser alcançáveis por teclado com foco visível; hoje a linha usa
  `onClick` em `<tr>`, o que não é focável — tratar como item de melhoria.
- **Movimento.** Pouca animação hoje; qualquer motion adicionado deve respeitar
  `prefers-reduced-motion`.
- **Idioma.** Interface em pt-BR (`<html lang="pt-BR">` já correto).

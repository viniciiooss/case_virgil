"""G-Eval correctness metric (PT-BR) — LLM-as-a-Judge with Chain-of-Thought.

Mirrors the pattern from the reference video: a criteria + explicit
evaluation_steps + a rubric, judged by our own (free) model. G-Eval emits a
score with a reason; the threshold turns it into pass/fail.

Why a custom metric vs a public benchmark: public benchmarks don't measure YOUR
policy/voice/actionability. This metric encodes exactly what "correct" means for
the Vigil funnel agent.
"""
from __future__ import annotations

from deepeval.metrics import GEval
from deepeval.metrics.g_eval.g_eval import Rubric
from deepeval.test_case import LLMTestCaseParams

from app.eval.judge_model import VigilJudge

CRITERIA = (
    "Avaliar se a resposta gerada pelo bot está correta de acordo com a resposta esperada, "
    "considerando a pergunta do usuário, a resposta produzida e a política correta. "
    "A avaliação deve aceitar paráfrases, mas penalizar contradições, omissões importantes, "
    "informações inventadas e respostas que não sejam acionáveis."
)

EVALUATION_STEPS = [
    "Leia a pergunta do usuário para identificar a intenção principal.",
    "Compare os fatos da resposta gerada com os fatos da resposta esperada.",
    "Verifique se há contradições sobre prazo, condição, canal, elegibilidade ou ação necessária.",
    "Penalize omissões que impedem o usuário de entender o que deve fazer.",
    "Não penalize diferenças pequenas de estilo ou redação quando o significado estiver preservado.",
]

RUBRIC = [
    Rubric(score_range=(0, 2), expected_outcome="Resposta incorreta, contraditória ou sem relação útil com a política esperada."),
    Rubric(score_range=(3, 5), expected_outcome="Resposta parcialmente correta, mas com omissões importantes ou formulação vaga."),
    Rubric(score_range=(6, 8), expected_outcome="Resposta majoritariamente correta, com pequenas perdas de detalhe ou clareza."),
    Rubric(score_range=(9, 10), expected_outcome="Resposta correta, completa, clara e acionável para o usuário."),
]


def build_correctness_br_metric(model=None, threshold: float = 0.7) -> GEval:
    return GEval(
        name="Correctness BR",
        criteria=CRITERIA,
        evaluation_steps=EVALUATION_STEPS,
        rubric=RUBRIC,
        evaluation_params=[
            LLMTestCaseParams.INPUT,
            LLMTestCaseParams.ACTUAL_OUTPUT,
            LLMTestCaseParams.EXPECTED_OUTPUT,
        ],
        model=model or VigilJudge(),
        threshold=threshold,
        async_mode=False,
    )


COPY_CRITERIA = (
    "Avaliar se a mensagem gerada pela régua do funil é boa o suficiente para envio real. "
    "Julgue personalização, aderência ao canal, correção temporal da etapa, factualidade, "
    "clareza do CTA e ausência de genericidade. Penalize fortemente mensagens que poderiam "
    "ser enviadas para qualquer lead, mensagens pós-evento que falam como convite futuro, "
    "WhatsApp longo demais, e confirmação de reunião que pede nova confirmação."
)

COPY_EVALUATION_STEPS = [
    "Identifique o canal e a etapa descritos no input/expected_output.",
    "Verifique se a resposta usa ganchos concretos do lead: empresa, cargo, setor, dor, sinal ou sessão.",
    "Cheque a política de canal: WhatsApp curto e sem assunto; e-mail com assunto e corpo suficiente.",
    "Cheque temporalidade e objetivo: pré-evento, pós-evento, retry ou reunião não podem se contradizer.",
    "Verifique se há um único CTA e se ele é coerente com a etapa.",
    "Penalize fatos inventados, promessas não fundamentadas, clichês e linguagem genérica.",
]

COPY_RUBRIC = [
    Rubric(score_range=(0, 2), expected_outcome="Mensagem incorreta, genérica, fora da etapa/canal ou com contradição grave."),
    Rubric(score_range=(3, 5), expected_outcome="Mensagem parcialmente útil, mas fraca em personalização, CTA ou política de canal."),
    Rubric(score_range=(6, 8), expected_outcome="Mensagem boa e utilizável, com pequenas perdas de especificidade ou estilo."),
    Rubric(score_range=(9, 10), expected_outcome="Mensagem excelente: personalizada, correta, curta/completa no canal certo e com CTA único."),
]


def build_copy_quality_br_metric(model=None, threshold: float = 0.75) -> GEval:
    return GEval(
        name="Copy Quality BR",
        criteria=COPY_CRITERIA,
        evaluation_steps=COPY_EVALUATION_STEPS,
        rubric=COPY_RUBRIC,
        evaluation_params=[
            LLMTestCaseParams.INPUT,
            LLMTestCaseParams.ACTUAL_OUTPUT,
            LLMTestCaseParams.EXPECTED_OUTPUT,
        ],
        model=model or VigilJudge(),
        threshold=threshold,
        async_mode=False,
    )


INTELLIGENCE_CRITERIA = (
    "Avaliar se a inteligência gerada para o lead é adequada para personalização B2B em cibersegurança. "
    "Julgue classificação de seniority/setor, sinais de interesse, dores, resumo acionável e respeito à política "
    "de não inventar dados sensíveis. Penalize perfis genéricos, setor errado, seniority errado, ausência de "
    "dores concretas ou summary que não oriente abordagem comercial."
)

INTELLIGENCE_EVALUATION_STEPS = [
    "Compare a classificação de seniority e setor com a expectativa do caso.",
    "Verifique se os sinais de interesse são concretos e coerentes com empresa/cargo/setor.",
    "Verifique se as dores são específicas e úteis para personalizar mensagens futuras.",
    "Cheque se o summary é acionável e explica o ângulo recomendado para abordagem.",
    "Penalize dados sensíveis, invenções específicas não fundamentadas e linguagem genérica.",
]

INTELLIGENCE_RUBRIC = [
    Rubric(score_range=(0, 2), expected_outcome="Perfil incorreto, genérico ou com invenções/dados sensíveis."),
    Rubric(score_range=(3, 5), expected_outcome="Perfil parcialmente correto, mas com setor/seniority fraco ou dores vagas."),
    Rubric(score_range=(6, 8), expected_outcome="Perfil bom e utilizável, com pequenas perdas de especificidade."),
    Rubric(score_range=(9, 10), expected_outcome="Perfil excelente: correto, específico, acionável e seguro para personalização."),
]


def build_intelligence_quality_br_metric(model=None, threshold: float = 0.75) -> GEval:
    return GEval(
        name="Intelligence Quality BR",
        criteria=INTELLIGENCE_CRITERIA,
        evaluation_steps=INTELLIGENCE_EVALUATION_STEPS,
        rubric=INTELLIGENCE_RUBRIC,
        evaluation_params=[
            LLMTestCaseParams.INPUT,
            LLMTestCaseParams.ACTUAL_OUTPUT,
            LLMTestCaseParams.EXPECTED_OUTPUT,
        ],
        model=model or VigilJudge(),
        threshold=threshold,
        async_mode=False,
    )

"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { dash, ApiError } from "@/lib/api";
import { ThemeToggle } from "../ThemeToggle";

export default function Dashboard() {
  const [password, setPassword] = useState("");
  const [authed, setAuthed] = useState(false);
  const [authing, setAuthing] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [connected, setConnected] = useState(true);
  const [metrics, setMetrics] = useState<any>(null);
  const [pipeline, setPipeline] = useState<any[]>([]);
  const [steps, setSteps] = useState<Record<string, number>>({});
  const [selected, setSelected] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  const [error, setError] = useState("");

  const load = useCallback(async (
    pwd = password,
    selectedLeadId: number | null = selected?.lead?.id ?? null,
  ) => {
    const [m, p, s] = await Promise.all([
      dash("/dashboard/metrics", pwd),
      dash("/dashboard/pipeline", pwd),
      dash("/dashboard/messages-by-step", pwd),
    ]);
    setMetrics(m); setPipeline(p); setSteps(s);
    if (selectedLeadId != null) {
      setSelected(await dash(`/dashboard/leads/${selectedLeadId}/timeline`, pwd));
    }
    setLoaded(true);
  }, [password, selected?.lead?.id]);

  // Background polling. A failure here must not blank the screen or look like a
  // login error: keep the last good data and flag the feed as desatualizado.
  useEffect(() => {
    if (!authed) return;
    const id = window.setInterval(() => {
      load()
        .then(() => setConnected(true))
        .catch((e) => {
          if (e instanceof ApiError && (e.status === 401 || e.status === 403)) {
            setAuthed(false);
            setError("Sessão expirada. Entre novamente.");
          } else {
            setConnected(false);
          }
        });
    }, 5000);
    return () => window.clearInterval(id);
  }, [authed, load]);

  const login = async (e: React.FormEvent) => {
    e.preventDefault();
    if (authing) return;
    setError(""); setAuthing(true);
    try {
      await load();
      setConnected(true); setAuthed(true);
    } catch (err) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
        setError("Senha inválida.");
      } else if (err instanceof ApiError && err.status === 0) {
        setError("API indisponível. Verifique se o backend está no ar (porta 8000).");
      } else {
        const msg = err instanceof Error ? err.message : "Erro desconhecido";
        setError(`Falha ao carregar o painel: ${msg}`);
      }
    } finally {
      setAuthing(false);
    }
  };

  const run = async (path: string) => {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true); setError("");
    try {
      await dash(path, password, { method: "POST" });
      await load(password, null);
      setSelected(null); setConnected(true);
    } catch (e: any) { setError(e?.message || "Ação falhou."); }
    finally { busyRef.current = false; setBusy(false); }
  };

  const openLead = async (id: number) => {
    try {
      setSelected(await dash(`/dashboard/leads/${id}/timeline`, password));
      setConnected(true);
    } catch (e: any) {
      setError(e?.status === 404 ? "Lead não encontrado." : (e?.message || "Falha ao abrir lead."));
    }
  };

  const sendStep = async (leadId: number, key: string) => {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true); setError("");
    try {
      await dash(`/sim/send-step?lead_id=${leadId}&step_key=${key}`, password, { method: "POST" });
      await openLead(leadId);
      await load();
    } catch (e: any) { setError(e?.message || "Falha ao disparar etapa."); }
    finally { busyRef.current = false; setBusy(false); }
  };

  if (!authed) {
    return (
      <main className="mx-auto flex min-h-screen max-w-sm flex-col justify-center px-6">
        <h1 className="font-serif text-3xl font-semibold text-ink">Painel</h1>
        <p className="mt-1 text-sm text-ink-muted">Vigil Funnel Agent. Acesso protegido por senha.</p>
        <form onSubmit={login} className="mt-6 space-y-3">
          <label htmlFor="dash-password" className="sr-only">Senha do painel</label>
          <input id="dash-password" type="password" autoComplete="current-password"
            value={password} onChange={(e) => setPassword(e.target.value)}
            placeholder="senha do painel"
            aria-invalid={!!error} aria-describedby={error ? "dash-password-error" : undefined}
            className="w-full rounded-md border border-rule bg-paper-raised px-3 py-2 text-sm text-ink placeholder:text-ink-faint outline-none transition focus:border-patina-deep" />
          {error && <p id="dash-password-error" role="alert" className="text-xs text-red-700 dark:text-red-400">{error}</p>}
          <button disabled={authing || !password}
            className="w-full rounded-md bg-ink px-4 py-2.5 text-sm font-semibold text-paper transition hover:bg-ink/90 disabled:cursor-not-allowed disabled:opacity-50">
            {authing ? "Entrando..." : "Entrar"}
          </button>
        </form>
        <div className="mt-6 flex items-center justify-end">
          <ThemeToggle />
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-6xl px-6 py-10">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-rule pb-5">
        <div className="min-w-0">
          <h1 className="font-serif text-2xl font-semibold text-ink">Vigil Funnel Agent</h1>
          <p className="truncate text-sm text-ink-muted">{metrics?.event ?? "—"}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <ConnectionDot connected={connected} />
          <ThemeToggle />
          <button onClick={() => run("/sim/run")} disabled={busy}
            className="rounded-md bg-ink px-3 py-2 text-xs font-semibold text-paper transition hover:bg-ink/90 disabled:cursor-not-allowed disabled:opacity-50">
            {busy ? "Rodando..." : "▶ Rodar simulação completa"}
          </button>
          <button onClick={() => run("/sim/reset")} disabled={busy}
            className="rounded-md border border-rule px-3 py-2 text-xs text-ink-muted transition hover:bg-paper-sunken disabled:cursor-not-allowed disabled:opacity-50">
            Resetar
          </button>
          <button onClick={() => load().then(() => setConnected(true)).catch(() => setConnected(false))}
            disabled={busy} aria-label="Atualizar dados" title="Atualizar dados"
            className="rounded-md border border-rule px-3 py-2 text-xs text-ink-muted transition hover:bg-paper-sunken disabled:opacity-50">
            <span aria-hidden="true">↻</span>
          </button>
        </div>
      </header>

      {!connected && (
        <p role="status" className="mt-4 flex items-center gap-2 rounded-md border border-amber-600/40 bg-amber-500/15 px-3 py-2 text-xs text-amber-900 dark:border-amber-400/30 dark:bg-amber-400/10 dark:text-amber-300">
          <span aria-hidden="true">⚠</span>
          Sem conexão com a API. Mostrando os últimos dados conhecidos; podem estar desatualizados.
        </p>
      )}
      {error && <p role="alert" className="mt-4 text-xs text-red-700">{error}</p>}

      {/* Funnel metrics */}
      {!loaded ? (
        <MetricsSkeleton />
      ) : (
        <section aria-label="Métricas do funil" className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-7">
          {(() => {
            const m = metrics ?? {};
            const noConfirm = !m.confirmed;
            const noAttend = !m.attended;
            return (
              <>
                <Metric label="Inscritos" value={m.registered} />
                <Metric label="Confirmados" value={m.confirmed} sub={pct(m.confirmation_rate)} pending={!m.registered} />
                <Metric label="Presentes" value={m.attended} sub={pct(m.attendance_rate)} pending={noConfirm} />
                <Metric label="Compar./conf." value={pct(m.attendance_of_confirmed)} good={m.attendance_of_confirmed >= 0.7} pending={noConfirm} />
                <Metric label="No-show" value={m.no_show} sub={pct(m.no_show_rate)} pending={noAttend} />
                <Metric label="Reuniões" value={m.meetings_scheduled} sub={pct(m.meeting_conversion)} good pending={noAttend} />
                <Metric label="Mensagens" value={m.messages_sent} />
              </>
            );
          })()}
        </section>
      )}

      <div className="mt-8 grid gap-6 lg:grid-cols-3">
        {/* Pipeline */}
        <section className="lg:col-span-2">
          <h2 className="mb-2 text-sm font-semibold text-ink">Pipeline de leads</h2>

          {/* Mobile: stacked cards (a 7-col table is unreadable under 640px). */}
          <div className="space-y-2 sm:hidden">
            {!loaded ? (
              <LeadCardSkeleton />
            ) : pipeline.length === 0 ? (
              <p className="rounded-lg border border-rule p-4 text-sm text-ink-muted">
                Sem leads ainda. Toque em <span className="font-medium text-ink">“Rodar simulação completa”</span>.
              </p>
            ) : (
              pipeline.map((l) => <LeadCard key={l.id} l={l} onOpen={() => !busy && openLead(l.id)} busy={busy} />)
            )}
          </div>

          {/* Desktop: dense table. */}
          <div className="hidden overflow-hidden rounded-lg border border-rule bg-paper-raised sm:block">
            <table className="w-full table-fixed text-left text-sm">
              <colgroup>
                <col className="w-[34%]" /><col className="w-[14%]" /><col className="w-[16%]" />
                <col className="w-[16%]" /><col className="w-[6%]" /><col className="w-[6%]" /><col className="w-[8%]" />
              </colgroup>
              <thead className="border-b border-rule bg-paper-sunken text-xs uppercase tracking-wide text-ink-muted">
                <tr>
                  <Th>Lead</Th><Th>Setor</Th><Th>Status</Th><Th>Última</Th>
                  <Th className="text-center"><span title="Confirmou presença">✓</span></Th>
                  <Th className="text-center"><span title="Compareceu ao evento">Pres.</span></Th>
                  <Th><span title="Mensagens enviadas ↑ / recebidas ↓">Msgs</span></Th>
                </tr>
              </thead>
              <tbody>
                {!loaded ? (
                  <PipelineSkeletonRows />
                ) : pipeline.length === 0 ? (
                  <tr>
                    <Td colSpan={7}>
                      <span className="text-ink-muted">Sem leads ainda. Clique em <span className="font-medium text-ink">“Rodar simulação completa”</span> para popular o funil.</span>
                    </Td>
                  </tr>
                ) : (
                  pipeline.map((l) => {
                    const open = () => !busy && openLead(l.id);
                    return (
                      <tr key={l.id} onClick={open}
                        onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } }}
                        tabIndex={busy ? -1 : 0} role="button"
                        aria-label={`Abrir lead ${l.name}, ${l.company || "empresa não informada"}`}
                        aria-disabled={busy}
                        className="group cursor-pointer border-t border-rule transition-colors hover:bg-paper-sunken focus-visible:bg-paper-sunken aria-disabled:cursor-not-allowed aria-disabled:opacity-60">
                        <Td>
                          <div className="flex items-center gap-2">
                            <span aria-hidden="true" className="text-ink-faint transition-colors group-hover:text-kinpaku-ink">→</span>
                            <span className="min-w-0">
                              <span className="block truncate font-medium text-ink" title={l.name}>{l.name}</span>
                              <span className="block truncate text-xs text-ink-muted" title={`${l.company} · ${l.role}`}>
                                {l.company || "—"} · {l.role || "—"}
                              </span>
                            </span>
                          </div>
                        </Td>
                        <Td><span className="block truncate text-xs text-ink-muted" title={l.segment}>{l.segment || <Dash />}</span></Td>
                        <Td><StatusBadge s={l.status} /></Td>
                        <Td>{l.latest_intent ? <IntentBadge intent={l.latest_intent} /> : <Dash />}</Td>
                        <Td className="text-center"><BoolMark on={l.confirmed} label="confirmado" /></Td>
                        <Td className="text-center"><BoolMark on={l.attended} label="presente" /></Td>
                        <Td>
                          <span className="font-mono text-xs tabular-nums text-ink-muted"
                            title={`${l.messages_out} enviadas, ${l.messages_in} recebidas`}>
                            ↑{l.messages_out} ↓{l.messages_in}
                          </span>
                        </Td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          <h2 className="mb-2 mt-6 text-sm font-semibold text-ink">Mensagens por etapa da régua</h2>
          {Object.keys(steps).length === 0 ? (
            <p className="text-xs text-ink-muted">Nenhuma mensagem enviada ainda.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {Object.entries(steps).map(([k, v]) => (
                <span key={k} title={k}
                  className="inline-flex items-center gap-1.5 rounded-md border border-rule bg-paper-raised px-2.5 py-1 text-xs text-ink-muted">
                  {stepLabel(k)}
                  <span className="font-mono font-semibold tabular-nums text-kinpaku-ink">{v}</span>
                </span>
              ))}
            </div>
          )}
        </section>

        {/* Lead drill-down */}
        <section>
          <h2 className="mb-2 text-sm font-semibold text-ink">Detalhe do lead</h2>
          <div className="lg:sticky lg:top-6">
            {!selected ? (
              <div className="rounded-lg border border-dashed border-rule p-6 text-center">
                <div aria-hidden="true" className="text-2xl text-ink-faint">◵</div>
                <p className="mt-2 text-sm text-ink">Selecione um lead</p>
                <p className="mt-1 text-xs text-ink-muted">Inteligência, conversa 1:1 e régua aparecem aqui.</p>
              </div>
            ) : (
              <LeadDetail data={selected} onSend={sendStep} busy={busy} />
            )}
          </div>
        </section>
      </div>
    </main>
  );
}

const DRIVE_STEPS: { group: string; steps: [string, string][] }[] = [
  {
    group: "Pré-evento",
    steps: [
      ["📧 Boas-vindas", "pre_welcome"],
      ["📧 Por que importa", "pre_why_matters"],
      ["💬 Nudge (não abriu)", "pre_why_nudge_wa"],
      ["💬 RSVP", "pre_rsvp"],
      ["📧 Antecipação", "pre_anticipation"],
      ["💬 Véspera", "pre_logistics"],
      ["💬 Manhã do evento", "pre_day_of"],
    ],
  },
  {
    group: "Pós-evento (compareceu)",
    steps: [
      ["📧 Agradecimento", "post_thanks"],
      ["📧 Follow-up comercial", "post_connect"],
      ["💬 Prova social", "post_social_proof"],
      ["📧 Última chamada", "post_last_call"],
    ],
  },
  {
    group: "No-show",
    steps: [
      ["📧 Recap / gravação", "noshow_recap"],
      ["💬 Convite 1:1", "noshow_meeting"],
    ],
  },
];

// Rótulos em PT de cada etapa da régua (espelha app/agent/copywriter.py:STEP_LABELS).
const STEP_LABELS: Record<string, string> = {
  pre_welcome: "Boas-vindas",
  pre_why_matters: "Por que importa",
  pre_why_nudge_wa: "Nudge (não abriu)",
  pre_rsvp: "RSVP",
  pre_anticipation: "Antecipação",
  pre_logistics: "Lembrete (véspera)",
  pre_day_of: "Manhã do evento",
  post_thanks: "Agradecimento",
  post_connect: "Follow-up comercial",
  post_social_proof: "Prova social",
  post_last_call: "Última chamada",
  noshow_recap: "No-show: recap",
  noshow_meeting: "No-show: 1:1",
  meeting_confirm: "Reunião confirmada",
  reply_question: "Resposta a dúvida",
  reply_reschedule: "Remarcação",
  reply_confirm_thanks: "Agradece confirmação",
  decline_retry: "Retomada (negativa)",
};
const stepLabel = (k: string) => STEP_LABELS[k] ?? k.replace(/_/g, " ");

function LeadDetail({ data, onSend, busy }: { data: any; onSend: (id: number, key: string) => void; busy: boolean }) {
  const { lead, intelligence, meeting, messages, steps = [] } = data;
  const stepStatus = new Map<string, string>(steps.map((s: any) => [s.step_key, s.status]));
  const manualControlsEnabled = Boolean(lead.manual_controls_enabled);
  return (
    <div className="gold-edge space-y-4 rounded-lg border border-rule bg-paper-raised p-4 shadow-paper">
      <div>
        <div className="truncate font-serif text-lg font-semibold text-ink" title={lead.name}>{lead.name}</div>
        <div className="truncate text-xs text-ink-muted" title={`${lead.company} · ${lead.role}`}>
          {lead.company || "—"} · {lead.role || "—"}
        </div>
        <div className="mt-1.5"><StatusBadge s={lead.status} /></div>
      </div>

      <div>
        <div className="mb-2 text-[11px] uppercase tracking-wide text-ink-muted">Disparar etapa da régua</div>
        <div className="space-y-2.5">
          {DRIVE_STEPS.map(({ group, steps }) => (
            <div key={group}>
              <div className="mb-1 text-[10px] font-medium uppercase tracking-wider text-ink-faint">{group}</div>
              <div className="flex flex-wrap gap-1.5">
                {steps.map(([label, key]) => {
                  const status = stepStatus.get(key);
                  const alreadyProcessed = Boolean(status && status !== "pending");
                  const disabled = busy || alreadyProcessed || !manualControlsEnabled;
                  const title = !manualControlsEnabled
                    ? "Lead de simulação: acompanhamento somente leitura"
                    : alreadyProcessed
                      ? `Etapa ${stepStatusLabel(status)}`
                      : label;
                  return (
                  <button key={key} disabled={disabled} onClick={() => onSend(lead.id, key)}
                    title={title}
                    className="rounded-md border border-rule px-2 py-1 text-[11px] text-ink-muted transition hover:bg-paper-sunken hover:text-ink disabled:cursor-not-allowed disabled:opacity-40">
                    {label}{alreadyProcessed ? ` · ${stepStatusLabel(status)}` : ""}
                  </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </div>

      {intelligence && (
        <div className="rounded-md border border-rule bg-paper-sunken p-3 text-xs">
          <div className="font-semibold text-kinpaku-ink">Inteligência do agente</div>
          <p className="mt-1.5 break-words leading-relaxed text-ink">{intelligence.summary || "Sem resumo."}</p>
          <SignalRow label="Sinais" items={intelligence.interest_signals} tone="interest" />
          <SignalRow label="Dores" items={intelligence.pain_points} tone="pain" />
        </div>
      )}

      {meeting && (
        <div className="rounded-md border border-emerald-700/30 bg-emerald-600/10 p-3 text-xs dark:border-emerald-400/25 dark:bg-emerald-400/10">
          <div className="flex items-center gap-1.5 font-semibold text-emerald-800 dark:text-emerald-300">
            <span aria-hidden="true">★</span> Reunião agendada
          </div>
          <div className="mt-1 font-mono tabular-nums text-emerald-900 dark:text-emerald-200">{fmtDate(meeting.scheduled_for)}</div>
          <div className="mt-0.5 font-mono text-[11px] text-emerald-700/80 dark:text-emerald-400/70">ref {meeting.booking_ref}</div>
        </div>
      )}

      <div>
        <div className="mb-2 text-xs font-semibold text-ink">
          Conversa <span className="font-normal text-ink-muted">({messages.length})</span>
        </div>
        {messages.length === 0 ? (
          <p className="rounded-md border border-dashed border-rule p-3 text-xs text-ink-muted">
            Nenhuma mensagem ainda. Dispare uma etapa da régua acima para iniciar a conversa.
          </p>
        ) : (
          <div className="max-h-[420px] space-y-2 overflow-y-auto pr-1">
            {messages.map((m: any) => (
              <div key={m.id}
                className={`rounded-md border p-2 text-xs ${m.direction === "inbound"
                  ? "border-rule bg-paper-sunken"
                  : "border-patina/30 bg-patina/10"}`}>
                <div className="mb-1 flex items-center justify-between gap-2 text-[10px] uppercase tracking-wide text-ink-muted">
                  <span className="flex min-w-0 items-center gap-1.5">
                    <span className={`font-semibold ${m.direction === "inbound" ? "text-ink" : "text-patina-deep"}`}>
                      {m.direction === "inbound" ? "lead" : "agente"}
                    </span>
                    <span className="text-ink-faint">·</span>
                    <span className="truncate normal-case text-ink-muted">{m.channel}{m.step_key ? ` · ${stepLabel(m.step_key)}` : ""}</span>
                  </span>
                  {m.intent && <span className="shrink-0 normal-case text-kinpaku-ink">{INTENT_META[m.intent]?.label ?? m.intent}</span>}
                </div>
                {m.subject && <div className="break-words font-semibold text-ink">{m.subject}</div>}
                <div className="whitespace-pre-wrap break-words text-ink">{m.body}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function SignalRow({ label, items, tone }: { label: string; items?: string[]; tone: "interest" | "pain" }) {
  const cls = tone === "interest"
    ? "border-sky-700/25 bg-sky-600/10 text-sky-800 dark:border-sky-400/25 dark:bg-sky-400/10 dark:text-sky-300"
    : "border-amber-700/25 bg-amber-500/15 text-amber-900 dark:border-amber-400/25 dark:bg-amber-400/10 dark:text-amber-300";
  return (
    <div className="mt-2 flex flex-wrap items-baseline gap-x-2 gap-y-1">
      <span className="text-[10px] uppercase tracking-wide text-ink-muted">{label}</span>
      {items?.length ? (
        items.map((s, i) => (
          <span key={i} className={`rounded border px-1.5 py-0.5 text-[11px] ${cls}`}>{s}</span>
        ))
      ) : (
        <span className="text-[11px] text-ink-faint">–</span>
      )}
    </div>
  );
}

const pct = (v?: number) => (v == null ? "—" : `${Math.round(v * 100)}%`);

const fmtDate = (v?: string) => {
  if (!v) return "—";
  const d = new Date(v);
  return isNaN(d.getTime()) ? "—" : d.toLocaleString("pt-BR");
};

function Metric({ label, value, sub, good, pending }: { label: string; value: any; sub?: string; good?: boolean; pending?: boolean }) {
  const empty = value == null || value === "—";
  // Pending = this funnel stage simply hasn't been reached yet. Read it as
  // "aguardando", not as a failing zero, so the operator isn't alarmed.
  const showPending = pending && (empty || value === 0 || value === "0%");
  return (
    <div className="rounded-lg border border-rule bg-paper-raised p-3">
      <div className="text-[11px] uppercase tracking-wide text-ink-muted">{label}</div>
      {showPending ? (
        <>
          <div className="mt-1 font-mono text-2xl font-bold tabular-nums text-ink-faint/50">·</div>
          <div className="text-[11px] text-ink-faint">aguardando</div>
        </>
      ) : (
        <>
          <div className={`mt-1 font-mono text-2xl font-bold tabular-nums ${good && !empty && value !== 0 ? "text-emerald-700 dark:text-emerald-400" : "text-ink"}`}>
            {empty ? "—" : value}
          </div>
          {sub && <div className="font-mono text-xs tabular-nums text-ink-muted">{sub}</div>}
        </>
      )}
    </div>
  );
}

function MetricsSkeleton() {
  return (
    <section aria-hidden="true" className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-7">
      {Array.from({ length: 7 }).map((_, i) => (
        <div key={i} className="rounded-lg border border-rule bg-paper-raised p-3">
          <div className="h-3 w-16 animate-pulse rounded bg-paper-sunken" />
          <div className="mt-2 h-7 w-12 animate-pulse rounded bg-paper-sunken" />
        </div>
      ))}
    </section>
  );
}

function PipelineSkeletonRows() {
  return (
    <>
      {Array.from({ length: 5 }).map((_, i) => (
        <tr key={i} aria-hidden="true" className="border-t border-rule">
          <Td><div className="h-4 w-32 animate-pulse rounded bg-paper-sunken" /><div className="mt-1 h-3 w-40 animate-pulse rounded bg-paper-sunken" /></Td>
          <Td><div className="h-3 w-16 animate-pulse rounded bg-paper-sunken" /></Td>
          <Td><div className="h-4 w-20 animate-pulse rounded bg-paper-sunken" /></Td>
          <Td><div className="h-4 w-16 animate-pulse rounded bg-paper-sunken" /></Td>
          <Td><div className="h-4 w-4 animate-pulse rounded bg-paper-sunken" /></Td>
          <Td><div className="h-4 w-4 animate-pulse rounded bg-paper-sunken" /></Td>
          <Td><div className="h-3 w-12 animate-pulse rounded bg-paper-sunken" /></Td>
        </tr>
      ))}
    </>
  );
}

function ConnectionDot({ connected }: { connected: boolean }) {
  return (
    <span className="flex items-center gap-1.5 text-[11px] text-ink-muted" title={connected ? "Conectado à API" : "Sem conexão com a API"}>
      <span aria-hidden="true" className={`inline-block h-2 w-2 rounded-full ${connected ? "bg-emerald-600" : "bg-amber-500"}`} />
      <span className="sr-only">{connected ? "Conectado" : "Desconectado"}</span>
      {connected ? "ao vivo" : "offline"}
    </span>
  );
}

// Confirmed/attended need a non-color channel: a glyph + screen-reader text.
// Positive is a filled, confident check; negative recedes to a faint dash.
function BoolMark({ on, label }: { on: boolean; label: string }) {
  return on ? (
    <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-emerald-600/15 text-[10px] text-emerald-700 dark:bg-emerald-400/15 dark:text-emerald-300"
      title={label} aria-label={label}>✓</span>
  ) : (
    <span className="text-ink-faint" title={`não ${label}`} aria-label={`não ${label}`}>–</span>
  );
}

// Mobile presentation of a pipeline lead: same data as the table row, stacked.
function LeadCard({ l, onOpen, busy }: { l: any; onOpen: () => void; busy: boolean }) {
  return (
    <button onClick={onOpen} disabled={busy}
      aria-label={`Abrir lead ${l.name}, ${l.company || "empresa não informada"}`}
      className="lift block w-full rounded-lg border border-rule bg-paper-raised p-3 text-left shadow-paper hover:bg-paper-sunken disabled:opacity-60 disabled:shadow-none">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="truncate font-medium text-ink">{l.name}</div>
          <div className="truncate text-xs text-ink-muted">{l.company || "—"} · {l.role || "—"}</div>
        </div>
        <StatusBadge s={l.status} />
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-muted">
        {l.segment && <span className="text-ink-muted">{l.segment}</span>}
        {l.latest_intent && <IntentBadge intent={l.latest_intent} />}
        {l.confirmed && <span className="text-emerald-700 dark:text-emerald-400">✓ confirmou</span>}
        {l.attended && <span className="text-patina-deep">◆ presente</span>}
        <span className="ml-auto font-mono tabular-nums text-ink-muted">↑{l.messages_out} ↓{l.messages_in}</span>
      </div>
    </button>
  );
}

function LeadCardSkeleton() {
  return (
    <>
      {Array.from({ length: 4 }).map((_, i) => (
        <div key={i} aria-hidden="true" className="rounded-lg border border-rule bg-paper-raised p-3">
          <div className="h-4 w-40 animate-pulse rounded bg-paper-sunken" />
          <div className="mt-1.5 h-3 w-48 animate-pulse rounded bg-paper-sunken" />
          <div className="mt-2 h-3 w-24 animate-pulse rounded bg-paper-sunken" />
        </div>
      ))}
    </>
  );
}

// Each state carries a glyph (second channel) + a pt-BR label so meaning never
// rides on color alone — colorblind safety is a PRODUCT.md requirement.
// Light-theme tints: saturated /15 bg + darker /800 text for AA on paper.
const STATUS_META: Record<string, { cls: string; glyph: string; label: string }> = {
  registered: { cls: "bg-stone-500/15 text-stone-700 dark:bg-stone-400/15 dark:text-stone-300", glyph: "•", label: "Inscrito" },
  enriched: { cls: "bg-sky-600/15 text-sky-800 dark:bg-sky-400/15 dark:text-sky-300", glyph: "✦", label: "Enriquecido" },
  engaging: { cls: "bg-amber-500/20 text-amber-900 dark:bg-amber-400/15 dark:text-amber-300", glyph: "◐", label: "Em conversa" },
  attended: { cls: "bg-indigo-600/15 text-indigo-800 dark:bg-indigo-400/15 dark:text-indigo-300", glyph: "◆", label: "Presente" },
  no_show: { cls: "bg-red-600/15 text-red-800 dark:bg-red-400/15 dark:text-red-300", glyph: "✕", label: "No-show" },
  following_up: { cls: "bg-violet-600/15 text-violet-800 dark:bg-violet-400/15 dark:text-violet-300", glyph: "↻", label: "Follow-up" },
  meeting_scheduled: { cls: "bg-emerald-600/15 text-emerald-800 dark:bg-emerald-400/15 dark:text-emerald-300", glyph: "★", label: "Reunião agendada" },
  unsubscribed: { cls: "bg-zinc-500/15 text-zinc-600 dark:bg-zinc-400/15 dark:text-zinc-400", glyph: "⊘", label: "Descadastrado" },
};

const INTENT_META: Record<string, { cls: string; glyph: string; label: string }> = {
  confirm: { cls: "bg-emerald-600/15 text-emerald-800 dark:bg-emerald-400/15 dark:text-emerald-300", glyph: "✓", label: "Confirmou" },
  decline: { cls: "bg-red-600/15 text-red-800 dark:bg-red-400/15 dark:text-red-300", glyph: "✕", label: "Recusou" },
  reschedule: { cls: "bg-amber-500/20 text-amber-900 dark:bg-amber-400/15 dark:text-amber-300", glyph: "↻", label: "Remarcar" },
  question: { cls: "bg-sky-600/15 text-sky-800 dark:bg-sky-400/15 dark:text-sky-300", glyph: "?", label: "Pergunta" },
  interested_meeting: { cls: "bg-violet-600/15 text-violet-800 dark:bg-violet-400/15 dark:text-violet-300", glyph: "★", label: "Quer reunião" },
  unsubscribe: { cls: "bg-zinc-500/15 text-zinc-600 dark:bg-zinc-400/15 dark:text-zinc-400", glyph: "⊘", label: "Descadastrar" },
  other: { cls: "bg-stone-500/15 text-stone-700 dark:bg-stone-400/15 dark:text-stone-300", glyph: "·", label: "Outro" },
};

function Badge({ cls, glyph, label, raw }: { cls: string; glyph: string; label: string; raw: string }) {
  return (
    <span title={`${label} (${raw})`} aria-label={label}
      className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] ${cls}`}>
      <span aria-hidden="true">{glyph}</span>{label}
    </span>
  );
}

function StatusBadge({ s }: { s: string }) {
  const m = STATUS_META[s] || { cls: "bg-stone-500/15 text-stone-700", glyph: "·", label: s };
  return <Badge cls={m.cls} glyph={m.glyph} label={m.label} raw={s} />;
}

function IntentBadge({ intent }: { intent: string }) {
  const m = INTENT_META[intent] || INTENT_META.other;
  return <Badge cls={m.cls} glyph={m.glyph} label={m.label} raw={intent} />;
}

function stepStatusLabel(status?: string) {
  return ({
    sent: "enviada",
    skipped: "pulada",
    cancelled: "cancelada",
    pending: "pendente",
  } as Record<string, string>)[status || ""] || status || "—";
}

const Th = ({ children, className = "" }: any) => <th className={`px-3 py-2 font-medium ${className}`}>{children}</th>;
const Td = ({ children, colSpan, className = "" }: any) => <td colSpan={colSpan} className={`px-3 py-2.5 align-middle ${className}`}>{children}</td>;
const Dash = () => <span aria-hidden="true" className="text-ink-faint">–</span>;

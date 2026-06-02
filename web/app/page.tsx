"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { ThemeToggle } from "./ThemeToggle";

const TRACKS = [
  ["Keynote", "Segurança para a Era da IA"],
  ["Track Executivo", "Quantificação de risco para o board"],
  ["Track Técnico", "Priorização de vulnerabilidades por IA"],
  ["Track Compliance", "Evidências contínuas ISO 27001 / SOC 2 / LGPD"],
  ["Demo ao vivo", "Plataforma Vigil.AI"],
  ["Painel setorial", "Riscos por indústria"],
];

const COUNTRIES = [
  { flag: "🇧🇷", name: "Brasil", dial: "55" },
  { flag: "🇵🇹", name: "Portugal", dial: "351" },
  { flag: "🇺🇸", name: "EUA/Canadá", dial: "1" },
  { flag: "🇬🇧", name: "Reino Unido", dial: "44" },
  { flag: "🇪🇸", name: "Espanha", dial: "34" },
  { flag: "🇲🇽", name: "México", dial: "52" },
  { flag: "🇦🇷", name: "Argentina", dial: "54" },
];

const LIMITS = {
  name: 80,
  email: 120,
  company: 100,
  role: 80,
  company_size: 20,
  phoneBr: 15,
  phoneIntl: 18,
};

const EMAIL_PATTERN = String.raw`^[^\s@]+@[^\s@]+\.com(\.[A-Za-z]{2,})?$`;
const EMAIL_RE = new RegExp(EMAIL_PATTERN);

// Máscara BR: (DD) 9XXXX-XXXX. Outros países: só dígitos.
function maskPhone(value: string, dial: string): string {
  const d = value.replace(/\D/g, "").slice(0, dial === "55" ? 11 : 14);
  if (dial !== "55") return d;
  if (d.length <= 2) return d;
  if (d.length <= 7) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
}

export default function Landing() {
  const [form, setForm] = useState({
    name: "", email: "", company: "", role: "", company_size: "1000-5000", phone: "", consent: false,
  });
  const [dialCode, setDialCode] = useState("55");
  const [state, setState] = useState<"idle" | "loading" | "done" | "error">("idle");
  const [msg, setMsg] = useState("");

  const phoneDigits = form.phone.replace(/\D/g, "");
  const e164 = phoneDigits ? `+${dialCode}${phoneDigits}` : "";

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!EMAIL_RE.test(form.email.trim())) {
      setState("error");
      setMsg("Use um e-mail válido com @ e domínio .com, como nome@empresa.com.");
      return;
    }
    if (dialCode === "55" && phoneDigits.length !== 11) {
      setState("error");
      setMsg("Informe um WhatsApp brasileiro com DDD e 9 dígitos.");
      return;
    }
    if (dialCode !== "55" && phoneDigits.length < 8) {
      setState("error");
      setMsg("Informe um WhatsApp válido com código de área.");
      return;
    }
    setState("loading");
    try {
      // Sempre enviar o telefone em E.164 (com código do país) para o WhatsApp rotear.
      await api("/leads", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          name: form.name.trim(),
          email: form.email.trim(),
          company: form.company.trim(),
          role: form.role.trim(),
          phone: e164,
        }),
      });
      setState("done");
    } catch (err: any) {
      setMsg(err.message);
      setState("error");
    }
  };

  const set = (k: string) => (e: any) =>
    setForm({ ...form, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  return (
    <main className="mx-auto max-w-5xl px-6 py-16">
      <div className="flex items-center justify-between">
        <span className="font-mono text-sm font-semibold tracking-widest text-kinpaku-ink">VIGIL.AI</span>
        <div className="flex items-center gap-3">
          <ThemeToggle />
        </div>
      </div>

      <section className="mt-12 grid gap-12 md:grid-cols-2">
        <div>
          <h1 className="font-serif text-5xl font-semibold leading-[1.05] text-ink text-balance">
            Vigil Summit <span className="text-kinpaku-ink">2026</span>
          </h1>
          <p className="mt-3 text-lg text-ink-muted">Segurança para a Era da IA</p>
          <p className="mt-6 max-w-prose leading-relaxed text-ink-muted">
            Evento presencial e exclusivo para CISOs, CTOs, diretores de TI e gestores de risco.
            Vagas limitadas a 120 decisores. São Paulo, SP — Hotel Unique.
          </p>

          <ul className="mt-8 divide-y divide-rule border-y border-rule">
            {TRACKS.map(([t, d]) => (
              <li key={t} className="py-2.5 text-sm">
                <span className="font-semibold text-ink">{t}</span>
                <span className="text-ink-muted"> — {d}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="gold-edge rounded-xl border border-rule bg-paper-raised p-6 shadow-paper-lift">
          {state === "done" ? (
            <div className="py-16 text-center">
              <div className="text-3xl">🎟️</div>
              <h2 className="mt-3 font-serif text-2xl font-semibold text-ink">Inscrição confirmada</h2>
              <p className="mt-2 text-sm text-ink-muted">
                Nosso agente já está preparando uma agenda personalizada para você. Fique de olho no
                seu e-mail e WhatsApp.
              </p>
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-3">
              <h2 className="font-serif text-xl font-semibold text-ink">Garanta sua vaga</h2>
              <Field
                label="Nome"
                value={form.name}
                onChange={set("name")}
                required
                minLength={2}
                maxLength={LIMITS.name}
              />
              <Field
                label="E-mail corporativo"
                type="email"
                value={form.email}
                onChange={set("email")}
                required
                maxLength={LIMITS.email}
                pattern={EMAIL_PATTERN}
                title="Use um e-mail com @ e domínio .com, como nome@empresa.com."
              />
              <Field
                label="Empresa"
                value={form.company}
                onChange={set("company")}
                required
                minLength={2}
                maxLength={LIMITS.company}
              />
              <Field
                label="Cargo"
                value={form.role}
                onChange={set("role")}
                required
                minLength={2}
                maxLength={LIMITS.role}
              />
              <div>
                <label className="text-xs text-ink-muted" htmlFor="company-size">
                  Porte da empresa <RequiredMark />
                </label>
                <select id="company-size" value={form.company_size} onChange={set("company_size")} required
                  className="mt-1 w-full rounded-md border border-rule bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-patina-deep">
                  {["200-500", "500-1000", "1000-5000", "5000+"].map((o) => <option key={o}>{o}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs text-ink-muted" htmlFor="whatsapp">
                  WhatsApp <RequiredMark />
                </label>
                <div className="mt-1 flex gap-2">
                  <select value={dialCode} onChange={(e) => setDialCode(e.target.value)}
                    aria-label="Código do país"
                    className="rounded-md border border-rule bg-paper px-2 py-2 text-sm text-ink outline-none focus:border-patina-deep">
                    {COUNTRIES.map((c) => (
                      <option key={c.dial} value={c.dial}>{c.flag} +{c.dial}</option>
                    ))}
                  </select>
                  <input
                    id="whatsapp"
                    value={form.phone}
                    onChange={(e) => setForm({ ...form, phone: maskPhone(e.target.value, dialCode) })}
                    inputMode="numeric"
                    required
                    minLength={dialCode === "55" ? LIMITS.phoneBr : 8}
                    maxLength={dialCode === "55" ? LIMITS.phoneBr : LIMITS.phoneIntl}
                    placeholder={dialCode === "55" ? "(11) 90000-0000" : "número com área"}
                    className="w-full rounded-md border border-rule bg-paper px-3 py-2 text-sm text-ink placeholder:text-ink-faint outline-none focus:border-patina-deep" />
                </div>
                <p className="mt-1 text-[11px] text-ink-faint">
                  {e164 ? (
                    <>Enviaremos para <span className="font-mono text-ink-muted">{e164}</span></>
                  ) : (
                    "Obrigatório. Use DDD + número, sem dados de teste reais."
                  )}
                </p>
              </div>

              <label className="flex items-start gap-2 pt-1 text-xs text-ink-muted">
                <input type="checkbox" checked={form.consent} onChange={set("consent")} required className="mt-0.5 accent-[color:var(--patina-deep)]" />
                <span>
                  Autorizo a Vigil.AI a tratar meus dados profissionais para comunicações do evento,
                  conforme a LGPD. Posso revogar a qualquer momento. <RequiredMark />
                </span>
              </label>

              {state === "error" && <p className="text-xs text-red-700 dark:text-red-400">{msg}</p>}
              <button disabled={state === "loading" || !form.consent}
                className="w-full rounded-md bg-ink px-4 py-2.5 text-sm font-semibold text-paper transition hover:bg-ink/90 disabled:cursor-not-allowed disabled:opacity-40">
                {state === "loading" ? "Enviando..." : "Confirmar inscrição"}
              </button>
              {!form.consent && (
                <p className="text-center text-[11px] text-ink-faint">
                  Aceite os termos da LGPD para liberar a inscrição.
                </p>
              )}
            </form>
          )}
        </div>
      </section>
    </main>
  );
}

function RequiredMark() {
  return (
    <>
      <span aria-hidden="true" className="font-mono font-semibold text-kinpaku-ink">*</span>
      <span className="sr-only"> obrigatório</span>
    </>
  );
}

function Field({ label, maxLength, value = "", ...props }: any) {
  return (
    <div>
      <label className="text-xs text-ink-muted">
        {label} {props.required && <RequiredMark />}
      </label>
      <input {...props} value={value} maxLength={maxLength}
        className="mt-1 w-full rounded-md border border-rule bg-paper px-3 py-2 text-sm text-ink placeholder:text-ink-faint outline-none transition focus:border-patina-deep" />
    </div>
  );
}

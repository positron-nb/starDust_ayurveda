import { useEffect, useState } from "react";
import { api } from "../api";
import type { ChapterRef, Curriculum, PracticeQuestion, StudyModule, StudySubject, StudyTopic } from "../types";
import { Chip, ErrorBox, Section, Spinner } from "./common";

type Lang = "en" | "hi" | "mr";
const LANGS: { id: Lang; label: string }[] = [{ id: "en", label: "English" }, { id: "hi", label: "हिन्दी" }, { id: "mr", label: "मराठी" }];
const YEAR_LABEL: Record<number, string> = { 1: "I Prof", 2: "II Prof", 3: "III Prof", 4: "1st year", 5: "Final years" };
const STHANA: Record<string, string[]> = {
  Ca: ["", "Sū", "Ni", "Vi", "Śā", "In", "Ci", "Ka", "Si"],
  Su: ["", "Sū", "Ni", "Śā", "Ci", "Ka", "Utt"],
  Ah: ["", "Sū", "Śā", "Ni", "Ci", "Ka", "Utt"],
  As: ["", "Sū", "Śā", "Ni", "Ci", "Ka", "Utt"],
};
const WORK: Record<string, string> = { Ca: "Ca", Su: "Su", Ah: "AH", As: "AS" };
export function chapterLabel(key: string) {
  const [w, s, c] = key.split(".");
  return `${WORK[w] ?? w} ${STHANA[w]?.[Number(s)] ?? s} ${c}`;
}

function ChapterChips({ chapters, onOpen }: { chapters: ChapterRef[]; onOpen: (pid: string) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {chapters.map((c) => (
        <button key={c.key} className="chip bg-white text-forest-700 border-forest-100 hover:underline" title={c.name} onClick={() => onOpen(c.first)}>
          {chapterLabel(c.key)}
        </button>
      ))}
    </div>
  );
}

function Practice({ qs, lang, onAsk, onOpen }: { qs: PracticeQuestion[]; lang: Lang; onAsk: (q: string, lang: Lang) => void; onOpen: (pid: string) => void }) {
  const [shown, setShown] = useState<Record<string, boolean>>({});
  return (
    <ol className="space-y-2 mt-2">
      {qs.map((q) => {
        const text = q.q[lang] || q.q.en;
        const l = q.q[lang] ? lang : "en";
        return (
          <li key={q.qid} className="border border-line rounded-md bg-white p-2 text-sm">
            <div className="flex gap-2 items-start">
              <span className="text-[11px] text-muted shrink-0 mt-0.5">{q.qid}</span>
              <span className={l === "en" ? "" : "font-deva"}>{text}</span>
            </div>
            <div className="flex flex-wrap gap-2 mt-1.5 text-xs items-center">
              <button className="text-forest-700 hover:underline" onClick={() => onAsk(text, l)}>Ask PRAMAAN →</button>
              <button className="text-forest-700 hover:underline" onClick={() => setShown({ ...shown, [q.qid]: !shown[q.qid] })} aria-expanded={!!shown[q.qid]}>
                {shown[q.qid] ? "Hide" : "Show"} reference verses
              </button>
              {shown[q.qid] && (
                <span className="flex flex-wrap gap-1.5 items-center">
                  {q.reference_ids.map((pid) => <button key={pid} className="chip bg-forest-50 text-forest-700 border-forest-100 hover:underline" onClick={() => onOpen(pid)}>{pid}</button>)}
                  <span className="text-muted">({q.reference})</span>
                </span>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

function TopicCard({ t, lang, onAsk, onOpen }: { t: StudyTopic; lang: Lang; onAsk: (q: string, lang: Lang) => void; onOpen: (pid: string) => void }) {
  const [open, setOpen] = useState(false);
  const q = t.query[lang] || t.query.en;
  const l = t.query[lang] ? lang : "en";
  return (
    <li className="border border-line rounded-md p-3 bg-white">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold text-forest-700">{t.title}</span>
        {t.practice.length > 0 && <Chip tone="info">{t.practice.length} practice question{t.practice.length > 1 ? "s" : ""}</Chip>}
      </div>
      <div className="mt-1.5 flex flex-wrap items-center gap-2 text-sm">
        <span className={l === "en" ? "text-muted" : "text-muted font-deva"}>“{q}”</span>
        <button className="btn-primary !py-1 !px-2 text-xs" onClick={() => onAsk(q, l)}>Ask PRAMAAN</button>
      </div>
      {t.chapters.length > 0 && <div className="mt-2"><div className="label mb-1">Read the chapter</div><ChapterChips chapters={t.chapters} onOpen={onOpen} /></div>}
      {t.practice.length > 0 && (
        <div className="mt-2">
          <button className="text-xs text-forest-700 hover:underline" onClick={() => setOpen(!open)} aria-expanded={open}>{open ? "Hide" : "Show"} practice questions</button>
          {open && <Practice qs={t.practice} lang={lang} onAsk={onAsk} onOpen={onOpen} />}
        </div>
      )}
    </li>
  );
}

function Modules({ mods }: { mods: StudyModule[] }) {
  const sems = [...new Set(mods.map((m) => m.semester))];
  return (
    <Section title={`Modules · ${mods.length} · ${mods.reduce((a, m) => a + m.credits, 0)} credits`}>
      <div className="grid md:grid-cols-2 gap-3">
        {sems.map((se) => (
          <div key={se} className="border border-line rounded-md bg-white p-2">
            <div className="label mb-1">Semester {se}</div>
            <ul className="space-y-0.5 text-sm">
              {mods.filter((m) => m.semester === se).map((m) => (
                <li key={m.id} className="flex gap-2" title={m.paper}>
                  <span className="text-muted text-xs shrink-0 w-9 mt-0.5">{m.id}</span>
                  <span className="flex-1">{m.name}</span>
                  <span className="text-muted text-xs shrink-0 mt-0.5">{m.credits} cr</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <p className="text-[11px] text-muted mt-2">From the syllabus credit framework. Topics below link the modules that the classical texts cover to the chapters.</p>
    </Section>
  );
}

function SubjectView({ s, lang, onAsk, onOpen }: { s: StudySubject; lang: Lang; onAsk: (q: string, lang: Lang) => void; onOpen: (pid: string) => void }) {
  return (
    <div className="space-y-4">
      <Section title={s.name} right={<Chip>{s.code}</Chip>}>
        {s.syllabus
          ? <div className="flex flex-wrap items-center gap-2">
              {s.pdf && <a className="btn-primary !py-1 !px-2 text-xs" href={s.pdf} target="_blank" rel="noopener">Open syllabus PDF ↗</a>}
              <p className="text-[11px] text-muted flex-1 min-w-[200px]">From the {s.syllabus_label} {s.syllabus}.pdf. Topics below are the parts of the subject that the classical texts in PRAMAAN cover.</p>
            </div>
          : <p className="text-sm text-muted">Syllabus document for this subject has not been added yet.</p>}
        {s.outcomes.length > 0 && (
          <details className="mt-2" open>
            <summary className="cursor-pointer label">Course learning outcomes (CO)</summary>
            <ol className="mt-1 space-y-1 text-sm">
              {s.outcomes.map((o, i) => <li key={i} className="flex gap-2"><span className="text-muted text-xs shrink-0 w-9 mt-0.5">CO{i + 1}</span><span>{o}</span></li>)}
            </ol>
          </details>
        )}
      </Section>
      {s.modules.length > 0 && <Modules mods={s.modules} />}
      {s.readings.length > 0 && (
        <Section title="Chapters to read (Samhita path)">
          <div className="space-y-3">
            {s.readings.map((r) => (
              <div key={r.title}>
                <div className="text-sm font-medium mb-1">{r.title}</div>
                <ChapterChips chapters={r.chapters} onOpen={onOpen} />
              </div>
            ))}
          </div>
          <p className="text-[11px] text-muted mt-2">Opens the chapter in the source reader (SARIT e-text, verse by verse, IAST or Devanagari).</p>
        </Section>
      )}
      <Section title={`Topics${s.topics.length ? ` · ${s.topics.length}` : ""}`}>
        {s.topics.length === 0
          ? <p className="text-sm text-muted">No topic from this subject is mapped to the classical texts yet.</p>
          : <ul className="space-y-2">{s.topics.map((t) => <TopicCard key={t.title} t={t} lang={lang} onAsk={onAsk} onOpen={onOpen} />)}</ul>}
      </Section>
    </div>
  );
}

export function Study({ onAsk, onOpen }: { onAsk: (q: string, lang: "en" | "hi") => void; onOpen: (pid: string) => void }) {
  const [cur, setCur] = useState<Curriculum | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [year, setYear] = useState(1);
  const [code, setCode] = useState<string | null>(null);
  const [lang, setLang] = useState<Lang>("en");
  useEffect(() => { api.curriculum().then(setCur).catch((e) => setError(e.message)); }, []);
  const y = cur?.years.find((x) => x.id === year);
  const subj = y?.subjects.find((s) => s.code === code) ?? y?.subjects[0];
  // the pipeline reads Devanagari questions in its Hindi mode; Marathi questions are sent the same way
  const ask = (q: string, l: Lang) => onAsk(q, l === "en" ? "en" : "hi");

  return (
    <div className="grid lg:grid-cols-[300px_minmax(0,1fr)] gap-4">
      <aside className="space-y-4 min-w-0">
        <Section title="Study map">
          {[{ label: "BAMS (UG)", ids: [1, 2, 3] }, { label: "MD Kriya Sharira (PG)", ids: [4, 5] }].map((g) => (
            <div key={g.label} className="mb-3">
              <div className="label mb-1">{g.label}</div>
              <div className="flex rounded-md border border-line overflow-hidden text-sm" role="radiogroup" aria-label={g.label}>
                {g.ids.filter((n) => !cur || cur.years.some((x) => x.id === n)).map((n) => (
                  <button key={n} role="radio" aria-checked={year === n} onClick={() => { setYear(n); setCode(null); }}
                    className={`flex-1 px-2 py-1 ${year === n ? "bg-forest-700 text-white" : "bg-white text-forest-700"}`}>{YEAR_LABEL[n]}</button>
                ))}
              </div>
            </div>
          ))}
          {y && <p className="text-[11px] text-muted mb-2">{y.name} · {y.duration}</p>}
          <ul className="space-y-1 text-sm">
            {y?.subjects.map((s) => (
              <li key={s.code}>
                <button className={`text-left w-full rounded px-2 py-1 hover:bg-forest-50 ${subj?.code === s.code ? "bg-forest-50 font-medium" : ""}`} onClick={() => setCode(s.code)}>
                  {s.name} <span className="text-muted text-xs">({s.topics.length})</span>
                </button>
              </li>
            ))}
          </ul>
        </Section>
        <Section title="Language">
          <div className="flex rounded-md border border-line overflow-hidden text-sm" role="radiogroup" aria-label="Question language">
            {LANGS.map((l) => (
              <button key={l.id} role="radio" aria-checked={lang === l.id} onClick={() => setLang(l.id)}
                className={`flex-1 px-2 py-1 ${lang === l.id ? "bg-forest-700 text-white" : "bg-white text-forest-700"}`}>{l.label}</button>
            ))}
          </div>
          <p className="text-[11px] text-muted mt-2">Questions and practice items are shown in this language where a translation exists. Verses are always shown in Sanskrit.</p>
        </Section>
        {cur && <p className="text-[11px] text-muted px-1">Study map {cur.version}. Subjects, course outcomes and modules from the NCISM BAMS and MD/MS Ayurveda syllabus documents; practice questions from the clinical lead's question bank.</p>}
      </aside>
      <div className="min-w-0">
        <ErrorBox error={error} />
        {!cur && !error && <Spinner label="Loading study map…" />}
        {subj && <SubjectView s={subj} lang={lang} onAsk={ask} onOpen={onOpen} />}
      </div>
    </div>
  );
}

import React, { Fragment, useEffect, useState } from "react";
import { api } from "../api";
import type { Samprapti as SampraptiData, SampraptiDisease, SampraptiItem } from "../types";
import { Chip, ErrorBox, Section, Spinner } from "./common";
import { chapterLabel } from "./Study";

type Lang = "en" | "hi" | "mr";
const LANGS: { id: Lang; label: string }[] = [{ id: "en", label: "English" }, { id: "hi", label: "हिन्दी" }, { id: "mr", label: "मराठी" }];
const FLOW = ["nidana", "dosha", "dushya", "srotas"];
const LATER = ["purvarupa", "rupa", "upadrava", "sadhyata", "chikitsa"];
const UI = {
  disease: { en: "Disease", hi: "रोग", mr: "रोग" },
  flow: { en: "Saṃprāpti ghaṭaka: what comes together", hi: "संप्राप्ति घटक: क्या मिलकर रोग बनाता है", mr: "संप्राप्ती घटक: काय एकत्र येऊन रोग होतो" },
  steps: { en: "Step by step, in the words of the text", hi: "क्रम से, ग्रंथ के शब्दों में", mr: "क्रमाने, ग्रंथाच्या शब्दांत" },
  after: { en: "After the disease forms", hi: "रोग बनने के बाद", mr: "रोग तयार झाल्यानंतर" },
  compare: { en: "Same disease in the Aṣṭāṅga Hṛdaya", hi: "अष्टांग हृदय में यही रोग", mr: "अष्टांग हृदयात हाच रोग" },
  none: { en: "Not described in this chapter.", hi: "इस अध्याय में नहीं बताया गया।", mr: "या अध्यायात सांगितलेले नाही." },
  ask: { en: "Ask PRAMAAN", hi: "PRAMAAN से पूछें", mr: "PRAMAAN ला विचारा" },
};

function useWide() {
  const mq = "(min-width: 1280px)";
  const [wide, setWide] = useState(() => window.matchMedia(mq).matches);
  useEffect(() => {
    const m = window.matchMedia(mq);
    const f = () => setWide(m.matches);
    m.addEventListener("change", f);
    return () => m.removeEventListener("change", f);
  }, []);
  return wide;
}

// below the xl breakpoint the verse opens right under the item that was picked
type Inline = ((it: SampraptiItem) => React.ReactNode) | null;

const say = (it: SampraptiItem, lang: Lang) => (lang === "en" ? it.en : it.hi || it.en);
const isDeva = (lang: Lang) => lang !== "en";

function Marked({ text, q }: { text: string; q: string }) {
  const i = q ? text.indexOf(q) : -1;
  if (i < 0) return <>{text}</>;
  return <>{text.slice(0, i)}<mark className="bg-saffron-100 text-ink rounded px-0.5">{q}</mark>{text.slice(i + q.length)}</>;
}

function ItemButton({ it, lang, active, onPick, clamp, inline }: { it: SampraptiItem; lang: Lang; active: boolean; onPick: () => void; clamp?: boolean; inline?: Inline }) {
  return (
    <>
    <button onClick={onPick} aria-pressed={active}
      className={`text-left w-full rounded-md border px-2 py-1.5 text-sm transition-colors ${active ? "border-saffron-500 bg-saffron-50" : "border-line bg-white hover:border-forest-600"}`}>
      <span className={`${isDeva(lang) ? "font-deva" : ""} ${clamp && !active ? "line-clamp-4" : ""} block`}>{say(it, lang)}</span>
      <span className="text-[11px] text-forest-700">{it.verses.join(" · ")}</span>
    </button>
    {active && inline && <div className="mt-1.5 mb-2 rounded-md border border-saffron-500/40 bg-saffron-50/40 p-2">{inline(it)}</div>}
    </>
  );
}

function Evidence({ it, data, lang, onOpen, compact }: { it: SampraptiItem | null; data: SampraptiData; lang: Lang; onOpen: (pid: string) => void; compact?: boolean }) {
  const [deva, setDeva] = useState(false);
  if (!it) return <p className="text-sm text-muted">Pick any item to see the verse it comes from.</p>;
  return (
    <div className="space-y-3">
      {!compact && <p className={`text-sm font-medium ${isDeva(lang) ? "font-deva" : ""}`}>{say(it, lang)}</p>}
      <div className="flex items-center gap-2 text-xs">
        <span className="text-muted">Verse script:</span>
        <button className={`px-2 py-0.5 rounded border ${!deva ? "bg-forest-700 text-white border-forest-700" : "border-line"}`} onClick={() => setDeva(false)} aria-pressed={!deva}>IAST</button>
        <button className={`px-2 py-0.5 rounded border font-deva ${deva ? "bg-forest-700 text-white border-forest-700" : "border-line"}`} onClick={() => setDeva(true)} aria-pressed={deva}>देवनागरी</button>
      </div>
      {it.verses.map((pid) => {
        const v = data.verses[pid];
        const hit = v.text_iast.includes(it.q);
        return (
          <div key={pid} className="border border-line rounded-md bg-white p-2.5">
            <div className="flex flex-wrap items-center gap-2 mb-1">
              <span className="text-xs font-semibold text-forest-700">{v.label}</span>
              <span className="text-[11px] text-muted">{pid}</span>
              {hit && <Chip tone="ok" title="The highlighted words were checked against this verse when the map was loaded">quoted words found</Chip>}
              <button className="text-xs text-forest-700 hover:underline ml-auto" onClick={() => onOpen(pid)}>Open in reader →</button>
            </div>
            {deva
              ? <p className="font-deva text-[15px] leading-relaxed">{v.text_deva}</p>
              : <p className="text-sm leading-relaxed"><Marked text={v.text_iast} q={hit ? it.q : ""} /></p>}
          </div>
        );
      })}
      {deva && <p className="text-[11px] text-muted">The checked words are highlighted in the IAST view.</p>}
    </div>
  );
}

function DiseaseView({ d, data, lang, picked, onPick, inline }: { d: SampraptiDisease; data: SampraptiData; lang: Lang; picked: SampraptiItem | null; onPick: (it: SampraptiItem) => void; inline: Inline }) {
  const stage = (id: string) => data.stages.find((s) => s.id === id)!;
  const deva = isDeva(lang) ? "font-deva" : "";
  return (
    <div className="space-y-4">
      <Section title={UI.flow[lang]}>
        <div className="grid md:grid-cols-2 2xl:grid-cols-4 gap-2">
          {FLOW.map((sid, n) => (
            <Fragment key={sid}>
              <div className="min-w-0 rounded-lg border border-forest-100 bg-forest-50/60 p-2">
                <div className={`label mb-1.5 ${deva}`}><span className="text-saffron-600">{n + 1} →</span> {stage(sid)[lang]}</div>
                <div className="space-y-1.5">
                  {d.stages[sid].length
                    ? d.stages[sid].map((it, i) => <ItemButton key={i} it={it} lang={lang} active={picked === it} onPick={() => onPick(it)} clamp inline={inline} />)
                    : <p className="text-xs text-muted">{UI.none[lang]}</p>}
                </div>
              </div>
            </Fragment>
          ))}
        </div>
        <div className="mt-2 rounded-lg bg-forest-700 text-white px-3 py-2 flex items-center gap-3">
          <span className="text-saffron-100 text-lg font-bold" aria-hidden>⟶</span>
          <span className="text-[11px] uppercase tracking-wide opacity-80">{UI.disease[lang]}</span>
          <span className={`font-semibold ${deva}`}>{lang === "en" ? d.name.iast : d.name[lang]}</span>
        </div>
      </Section>

      <Section title={<span className={deva}>{stage("process")[lang]}</span>} right={<span className="text-[11px] text-muted">{UI.steps[lang]}</span>}>
        <ol className="relative border-l-2 border-saffron-500/50 ml-3 space-y-2">
          {d.stages.process.map((it, i) => (
            <li key={i} className="pl-5 relative">
              <span className="absolute -left-[13px] top-1.5 h-6 w-6 rounded-full bg-saffron-500 text-white text-xs font-bold flex items-center justify-center">{i + 1}</span>
              <ItemButton it={it} lang={lang} active={picked === it} onPick={() => onPick(it)} inline={inline} />
            </li>
          ))}
        </ol>
      </Section>

      <Section title={UI.after[lang]}>
        <div className="grid md:grid-cols-2 gap-3">
          {LATER.map((sid) => (
            <div key={sid} className="min-w-0">
              <div className={`label mb-1.5 ${deva}`}>{stage(sid)[lang]}</div>
              <div className="space-y-1.5">
                {d.stages[sid].length
                  ? d.stages[sid].map((it, i) => <ItemButton key={i} it={it} lang={lang} active={picked === it} onPick={() => onPick(it)} clamp inline={inline} />)
                  : <p className="text-xs text-muted">{UI.none[lang]}</p>}
              </div>
            </div>
          ))}
        </div>
      </Section>

      {d.compare.length > 0 && (
        <Section title={UI.compare[lang]}>
          <div className="space-y-1.5">{d.compare.map((it, i) => <ItemButton key={i} it={it} lang={lang} active={picked === it} onPick={() => onPick(it)} inline={inline} />)}</div>
        </Section>
      )}
    </div>
  );
}

export function Samprapti({ onAsk, onOpen }: { onAsk: (q: string, lang: "en" | "hi") => void; onOpen: (pid: string) => void }) {
  const [data, setData] = useState<SampraptiData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [id, setId] = useState<string>("prameha");
  const [lang, setLang] = useState<Lang>("en");
  const [picked, setPicked] = useState<SampraptiItem | null>(null);
  useEffect(() => { api.samprapti().then(setData).catch((e) => setError(e.message)); }, []);
  const d = data?.diseases.find((x) => x.id === id) ?? data?.diseases[0];
  useEffect(() => { if (d) setPicked(d.stages.process[0] ?? null); }, [d?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const deva = isDeva(lang) ? "font-deva" : "";
  const wide = useWide();
  const inline: Inline = !wide && data ? (it) => <Evidence key={it.q + it.verses.join()} it={it} data={data} lang={lang} onOpen={onOpen} compact /> : null;

  return (
    <div className="grid lg:grid-cols-[240px_minmax(0,1fr)] xl:grid-cols-[240px_minmax(0,1fr)_400px] gap-4">
      <aside className="space-y-4 min-w-0">
        <Section title="Saṃprāpti maps">
          <ul className="space-y-1 text-sm">
            {data?.diseases.map((x) => (
              <li key={x.id}>
                <button className={`text-left w-full rounded px-2 py-1 hover:bg-forest-50 ${d?.id === x.id ? "bg-forest-50 font-medium" : ""}`} onClick={() => setId(x.id)}>
                  {x.name.iast} <span className="text-muted text-xs font-deva">{x.name.hi}</span>
                  <span className="block text-[11px] text-muted">{x.chapter ? chapterLabel(x.chapter.key) : ""}</span>
                </button>
              </li>
            ))}
          </ul>
        </Section>
        <Section title="Language">
          <div className="flex rounded-md border border-line overflow-hidden text-sm" role="radiogroup" aria-label="Language">
            {LANGS.map((l) => (
              <button key={l.id} role="radio" aria-checked={lang === l.id} onClick={() => setLang(l.id)}
                className={`flex-1 px-2 py-1 ${lang === l.id ? "bg-forest-700 text-white" : "bg-white text-forest-700"}`}>{l.label}</button>
            ))}
          </div>
          {lang === "mr" && <p className="text-[11px] text-muted mt-2">Headings in Marathi; descriptions in Hindi. Verses are always Sanskrit.</p>}
        </Section>
        {data && (
          <Section title="How to read a saṃprāpti">
            <p className="text-[11px] text-muted mb-2">Nidāna-pañcaka, Caraka Nidānasthāna 1, and the rule of Nidānasthāna 4.</p>
            <div className="space-y-1.5">{data.framework.map((it, i) => <ItemButton key={i} it={it} lang={lang} active={picked === it} onPick={() => setPicked(it)} inline={inline} />)}</div>
          </Section>
        )}
      </aside>

      <div className="min-w-0 space-y-4">
        <ErrorBox error={error} />
        {!data && !error && <Spinner label="Loading saṃprāpti maps…" />}
        {data && d && (
          <>
            <div className="panel p-4">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-lg font-bold text-forest-700">{d.name.iast} <span className="font-deva text-saffron-600 font-semibold">{d.name.hi}</span></h2>
                <span className="text-sm text-muted">{d.name.en}</span>
                {d.chapter && <button className="chip bg-white text-forest-700 border-forest-100 hover:underline" title={d.chapter.name} onClick={() => onOpen(d.chapter!.first)}>Read {chapterLabel(d.chapter.key)}</button>}
                {data.status === "draft" && <Chip tone="saffron" title={data.status_note.en}>Draft · awaiting clinical review</Chip>}
              </div>
              <p className={`text-sm mt-2 ${deva}`}>{lang === "en" ? d.summary.en : d.summary.hi}</p>
              <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
                <span className={`text-muted ${deva}`}>“{d.ask[lang]}”</span>
                <button className="btn-primary !py-1 !px-2 text-xs" onClick={() => onAsk(d.ask[lang], lang === "en" ? "en" : "hi")}>{UI.ask[lang]}</button>
              </div>
              <p className="text-[11px] text-muted mt-2">{lang === "en" ? data.status_note.en : data.status_note.hi} Every item below links to its verse, and the highlighted words were checked against that verse. Classical statements for study, not medical advice.</p>
            </div>
            <DiseaseView d={d} data={data} lang={lang} picked={picked} onPick={setPicked} inline={inline} />
          </>
        )}
      </div>

      {data && wide && (
        <aside className="min-w-0">
          <div className="sticky top-4">
            <Section title="Verse evidence">
              <Evidence key={picked ? picked.q + picked.verses.join() : "none"} it={picked} data={data} lang={lang} onOpen={onOpen} />
            </Section>
          </div>
        </aside>
      )}
    </div>
  );
}

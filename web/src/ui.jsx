import { useEffect, useId, useMemo, useRef, useState } from "react";
import {
  MAX_DATE, MIN_DATE, STAGES, clubName, clubPeriods, fmt, fmtShort, load, periodText, periodTitle, shortTitle, snapIndex,
  toDay, toIso, verdictOf,
} from "./data.js";

const lum = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  return 0.2126 * r ** 2.2 + 0.7152 * g ** 2.2 + 0.0722 * b ** 2.2;
};

export function Jersey({ kit, no, size = 48 }) {
  const body = kit?.body ?? "#2b3b34";
  const left = kit?.left ?? body;
  const right = kit?.right ?? body;
  return (
    <svg className="jersey" viewBox="0 0 64 58" width={size} height={(size * 58) / 64} aria-hidden="true">
      <path d="M20 4 4 15l7 13 9-5z" fill={left} />
      <path d="M44 4l16 11-7 13-9-5z" fill={right} />
      <path d="M20 4c4 6 20 6 24 0v52H20z" fill={body} />
      <path d="M20 4 4 15l7 13 9-5v33h24V23l9 5 7-13L44 4c-4 6-20 6-24 0z" fill="none" stroke="#fff" strokeOpacity=".45" />
      {no != null && (
        <text x="32" y="40" textAnchor="middle" fill={lum(body) > 0.3 ? "#07100d" : "#fff"}>{no}</text>
      )}
    </svg>
  );
}

/** Lencana buatan sendiri dari warna jersey; logo asli klub tidak dipakai. */
export function Crest({ subject, kit, size = 56 }) {
  const id = useId();
  const code = shortTitle(subject.title).replace(/^Timnas /, "").replace(/\b(FC|PS)\b/g, "").trim();
  const letters = /^[A-Z]{3,5}\b/.exec(code)?.[0] ?? code.split(/\s+/).map((w) => w[0]).join("").slice(0, 3).toUpperCase();
  const a = kit?.body ?? "#33463e";
  const b = kit?.shorts && kit.shorts !== a ? kit.shorts : "#ffffff";
  return (
    <svg className="crest" viewBox="0 0 60 68" width={size} height={(size * 68) / 60} aria-hidden="true">
      <clipPath id={id}><path d="M4 4h52v36c0 13-14 20-26 25C18 60 4 53 4 40z" /></clipPath>
      <g clipPath={`url(#${id})`}>
        <path d="M0 0h60v68H0z" fill={a} />
        <path d="M36 0h10L22 68H12z" fill={b} opacity=".28" />
      </g>
      <path d="M4 4h52v36c0 13-14 20-26 25C18 60 4 53 4 40z" fill="none" stroke="#fff" strokeOpacity=".6" strokeWidth="2" />
      <text x="30" y="38" textAnchor="middle" fontSize={letters.length > 3 ? 15 : 19} fill={lum(a) > 0.3 ? "#07100d" : "#fff"}>{letters}</text>
    </svg>
  );
}

export function Cutout({ media, subject, className = "" }) {
  const photo = media[`person-${subject.id}`];
  if (!photo) return null;
  return <img className={`cutout ${className}`} src={`./${photo.cut}`} width={photo.w} height={photo.h} alt={`Foto ${subject.title}`} />;
}

export function Verdict({ label, big }) {
  const v = verdictOf(label);
  const mark = { sup: "M4 13l6 6L21 6", ref: "M6 6l13 13M19 6L6 19", nee: "M5 12h15" }[v.cls];
  return (
    <span className={`verdict ${v.cls} ${big ? "big" : ""}`}>
      <svg viewBox="0 0 25 25" aria-hidden="true"><path d={mark} /></svg>{v.text}
    </span>
  );
}

const [LO, HI] = [toDay(MIN_DATE), toDay(MAX_DATE)];
const YEARS = [2021, 2022, 2023, 2024, 2025, 2026];
export const pct = (iso) => ((Math.min(HI, Math.max(LO, toDay(iso))) - LO) / (HI - LO)) * 100;

const SEG = { free_agent: "gap", pensiun: "retired", data_gagal_terbaca: "recovered", tidak_ada_data: "nodata" };
const LEGEND = [
  ["tidak_ada_data", "Belum ada artikel", "dataset belum punya artikel Wikipedia pemain ini pada tanggal tersebut."],
  ["free_agent", "Klub kosong di Wikipedia", "artikelnya ada, tetapi kolom klubnya kosong. Bisa karena pemain sedang pindah, tanpa klub, atau editor belum mengisinya."],
  ["pensiun", "Pensiun", "tabel karier menunjukkan pemain sudah tidak bermain."],
  ["data_gagal_terbaca", "(dipulihkan)", "nama klub diambil dari tabel karier atau teks artikel karena kolom klubnya gagal terbaca."],
];

function Legend({ periods }) {
  const rows = LEGEND.filter(([status]) => periods.some((p) => p.status === status && pct(p.to ?? MAX_DATE) > pct(p.from)));
  if (!periods.some((p) => p.status)) return null;
  return (
    <div className="tm-key">
      {rows.length > 0 && (
        <ul>
          {rows.map(([status, name, text]) => (
            <li key={status}><i className={`seg ${SEG[status]}`} aria-hidden="true" /><span><b>{name}</b>: {text}</span></li>
          ))}
        </ul>
      )}
      <p>Batas periode mengikuti tanggal revisi Wikipedia di dataset, bukan tanggal transfer resmi.</p>
    </div>
  );
}

/** Slider tanggal. onChange saat digeser, onCommit saat dilepas. */
export function TimeMachine({ date, onChange, onCommit, periods, claimDate, locked }) {
  const move = (days) => {
    const next = toIso(Math.min(HI, Math.max(LO, toDay(date) + days)));
    onChange(next);
    onCommit?.(next);
  };
  return (
    <div className={`tm ${locked ? "locked" : ""}`}>
      <div className="tm-head">
        <button className="step" disabled={locked} onClick={() => move(-182)} aria-label="Mundur setengah tahun">−6 bln</button>
        <output className="tm-date">{fmt(date)}</output>
        <button className="step" disabled={locked} onClick={() => move(182)} aria-label="Maju setengah tahun">+6 bln</button>
      </div>
      {periods && (
        <div className="tm-track" aria-hidden="true">
          {periods.map((p) => {
            const [a, b] = [pct(p.from), pct(p.to ?? MAX_DATE)];
            if (b <= a) return null;
            const on = p.from <= date && (!p.to || date < p.to);
            return (
              <div key={p.from} className={`seg ${on ? "on" : ""} ${SEG[p.status] ?? (p.name ? "" : "gap")} ${p.perlu_dicek ? "check" : ""}`} style={{ left: `${a}%`, width: `${b - a}%` }}
                title={periodTitle(p)}>
                {(b - a > 9 || p.perlu_dicek || SEG[p.status]) && <span>{periodText(p)}</span>}
              </div>
            );
          })}
        </div>
      )}
      <div className="tm-range">
        {claimDate && <i className="claim-pin" style={{ left: `${pct(claimDate)}%` }}><b>Tanggal klaim</b></i>}
        <input type="range" disabled={locked} min={LO} max={HI} value={toDay(date)} aria-label="Geser tanggal" aria-valuetext={fmt(date)}
          style={{ "--p": `${pct(date)}%` }}
          onChange={(e) => onChange(toIso(+e.target.value))}
          onPointerUp={(e) => onCommit?.(toIso(+e.target.value))}
          onKeyUp={(e) => onCommit?.(toIso(+e.target.value))} />
        <div className="years" aria-hidden="true">
          {YEARS.map((y) => <span key={y} style={{ left: `${pct(`${y}-01-01`)}%` }}>{y}</span>)}
        </div>
      </div>
      {periods && <Legend periods={periods} />}
    </div>
  );
}

/** Tanda sedang memeriksa. Detik yang berjalan menunjukkan sistem masih bekerja. */
export function Checking({ job, children }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    setSeconds(0);
    if (!job) return undefined;
    const start = Date.now();
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - start) / 1000)), 500);
    return () => clearInterval(timer);
  }, [job]);
  return (
    <div className="checking">
      <i className="spinner" aria-hidden="true" />
      <div>
        <p role="status"><b>Memeriksa klaim</b> {children}</p>
        {job && <p className="secs" aria-hidden="true">{seconds} detik</p>}
      </div>
    </div>
  );
}

/** Bar kendali: klaim, tanggal, sistem, demo/live. */
export function Console({ app, claims }) {
  const { claim, setClaim, date, setDate, stage, setStage, mode, setMode, live, run, busy, error } = app;
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const box = useRef(null);
  const listId = useId();
  const found = useMemo(() => {
    const q = claim.toLowerCase().split(/\s+/).filter(Boolean);
    return claims.filter((c) => q.every((w) => c.claim.toLowerCase().includes(w))).slice(0, 40);
  }, [claim, claims]);
  useEffect(() => {
    const away = (e) => box.current?.contains(e.target) || setOpen(false);
    addEventListener("pointerdown", away);
    return () => removeEventListener("pointerdown", away);
  }, []);
  const demo = mode === "demo";
  const locked = !!busy;
  const pick = (c) => { setOpen(false); run({ saved: c }); };
  const keys = (e) => {
    if (!demo) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      setOpen(true);
      setActive((i) => (i + (e.key === "ArrowDown" ? 1 : -1) + found.length) % (found.length || 1));
    } else if (e.key === "Escape") setOpen(false);
    else if (e.key === "Enter" && open && found[active]) { e.preventDefault(); pick(found[active]); }
  };
  return (
    <form className={`console ${locked ? "locked" : ""}`} aria-busy={locked} onSubmit={(e) => { e.preventDefault(); setOpen(false); run({}); }}>
      <div className="wrap console-in">
        <div className="field claim" ref={box}>
          <label htmlFor="claim">Klaim</label>
          <input id="claim" disabled={locked} value={claim} autoComplete="off" minLength={5} maxLength={500} required onKeyDown={keys}
            role={demo ? "combobox" : undefined} aria-expanded={demo ? open : undefined} aria-controls={demo ? listId : undefined}
            aria-activedescendant={demo && open && active >= 0 ? `${listId}-${active}` : undefined}
            placeholder={demo ? "Cari di 213 klaim tersimpan, misalnya Persib" : "Tulis satu klaim sepak bola Indonesia"}
            onFocus={() => demo && setOpen(true)} onChange={(e) => { setClaim(e.target.value); setActive(-1); setOpen(true); }} />
          {demo && open && !locked && (
            <ul className="options" role="listbox" id={listId}>
              {found.map((c, i) => (
                <li key={c.id} id={`${listId}-${i}`} role="option" aria-selected={i === active} onClick={() => pick(c)}>
                  <span>{c.claim}</span><small>{fmtShort(c.as_of)}</small>
                </li>
              ))}
              {!found.length && <li className="none">Tidak ada klaim tersimpan yang cocok. Klaim bebas butuh mode Live.</li>}
            </ul>
          )}
        </div>
        <div className="field date">
          <label htmlFor="asof">Berlaku {fmt(date)}</label>
          <input id="asof" type="date" disabled={locked} min={MIN_DATE} max={MAX_DATE} value={date} required
            onChange={(e) => e.target.value >= MIN_DATE && e.target.value <= MAX_DATE && setDate(e.target.value)} />
        </div>
        <div className="field stage">
          <label htmlFor="stage">Sistem</label>
          <select id="stage" disabled={locked} value={stage} onChange={(e) => setStage(e.target.value)}>
            {STAGES.map(([id, name]) => <option key={id} value={id}>{id.toUpperCase()} · {name}</option>)}
          </select>
        </div>
        <fieldset className="mode">
          <legend>Mode</legend>
          {[["demo", "Demo"], ["live", "Live"]].map(([id, name]) => (
            <label key={id} className={mode === id ? "on" : ""}>
              <input type="radio" name="mode" checked={mode === id} disabled={locked || (id === "live" && !live)} onChange={() => setMode(id)} />{name}
            </label>
          ))}
        </fieldset>
        <button className="go" disabled={locked}>{locked ? <><i className="spinner" aria-hidden="true" />Memeriksa</> : "Cek klaim"}</button>
      </div>
      <p className={`wrap console-note ${error ? "err" : ""}`} role="status">
        {locked ? "Input dikunci sampai pemeriksaan selesai." : error || (demo
          ? `Demo memutar jawaban tersimpan.${live ? "" : " Live nonaktif karena server model tidak terhubung."}`
          : "Live menjalankan model di GPU. Satu klaim biasanya butuh 2 sampai 15 detik.")}
      </p>
    </form>
  );
}

const LINE_NAMES = [["GK", "Kiper"], ["DF", "Bek"], ["MF", "Gelandang"], ["FW", "Penyerang"]];
export function Pitch({ squad, kit, subjects, media, onPlayer }) {
  const known = useMemo(() => new Map(subjects.filter((s) => s.type === "pemain").map((s) => [s.title, s])), [subjects]);
  return (
    <div className="pitch">
      <svg className="lines" viewBox="0 0 1200 640" preserveAspectRatio="none" aria-hidden="true">
        <path d="M600 0v640M0 160h150v320H0M1200 160h-150v320h150M0 250h55v140H0M1200 250h-55v140h55" />
        <ellipse cx="600" cy="320" rx="95" ry="95" />
      </svg>
      {LINE_NAMES.map(([line, name]) => {
        const players = squad.filter((p) => p.p === line);
        return (
          <section key={line} style={{ flexGrow: Math.max(1, Math.ceil(players.length / 5)) }}>
            <h3>{name} <small>{players.length}</small></h3>
            <ul>
              {players.map((p) => {
                const subject = known.get(p.n);
                const photo = subject && media[`person-${subject.id}`];
                const inner = (
                  <>
                    {photo ? <span className="face"><img src={`./${photo.cut}`} alt="" loading="lazy" /><b>{p.no ?? ""}</b></span> : <Jersey kit={kit} no={p.no} />}
                    <span className="pn">{p.n}{p.cap ? <abbr title="Kapten"> (C)</abbr> : null}</span>
                    {p.caps != null && <small>{p.caps} caps{p.goals ? `, ${p.goals} gol` : ""}</small>}
                  </>
                );
                return <li key={p.n}>{subject ? <button onClick={() => onPlayer(subject)}>{inner}</button> : <div>{inner}</div>}</li>;
              })}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

/** Angka utama subjek pada satu tanggal. */
export function facts(subject, date) {
  const s = subject.snaps[snapIndex(subject, date)];
  if (!s) return [];
  if (subject.type === "pemain") {
    const nt = s.national?.filter((r) => /^Indonesia$/.test(r[1])).at(-1);
    const club = s.career?.filter((r) => r[2] != null);
    return [
      nt?.[2] != null && ["Caps timnas", nt[2]],
      nt?.[3] != null && ["Gol timnas", nt[3]],
      club?.length && ["Laga klub", club.reduce((n, r) => n + r[2], 0)],
      club?.length && ["Gol klub", club.reduce((n, r) => n + (r[3] ?? 0), 0)],
    ].filter(Boolean);
  }
  if (subject.type === "pelatih") return s.managed ? [["Tim yang pernah dilatih", new Set(s.managed.map((r) => clubName(r[1]))).size]] : [];
  if (subject.type === "musim")
    return [["Laga", s.matches], ["Gol", s.goals], ["Rata-rata penonton", s.average]].filter((r) => /^\d/.test(r[1] ?? "")).map(([k, v]) => [k, /^[\d.,]+/.exec(v)[0]]);
  return [["Kapasitas stadion", s.capacity?.toLocaleString("id-ID")]].filter((r) => r[1]);
}

/** Status klub per revisi untuk pemain; null selama belum termuat, gagal dimuat, atau subjek bukan pemain. */
export function useClubStatus(subject) {
  const [byRev, set] = useState(null);
  useEffect(() => {
    let on = true;
    load("club_status.json").then((d) => on && set(d.by_rev), () => {});
    return () => { on = false; };
  }, []);
  return subject?.type === "pemain" ? byRev : null;
}

export function usePeriods(subject) {
  const byRev = useClubStatus(subject);
  return useMemo(() => (subject?.type === "pemain" ? clubPeriods(subject, byRev) : undefined), [subject, byRev]);
}

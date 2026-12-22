import { useEffect, useMemo, useRef, useState } from "react";
import {
  STAGES, STAGE_NAME, clubName, clubNote, dec, fmt, fmtShort, kitOf, lastClub, load, sameName, shortTitle, snapIndex, stadiumPhoto,
} from "./data.js";
import { Checking, Crest, Cutout, Pitch, TimeMachine, Verdict, facts, useClubStatus, usePeriods } from "./ui.jsx";

const FEATURED = ["rizky-ridho", "shayne-pattynama", "asnawi-mangkualam", "marselino-ferdinan", "jordi-amat", "witan-sulaeman",
  "yakob-sayuri", "ramadhan-sananta", "marc-klok", "saddil-ramdani"];
const TIMNAS = "tim-nasional-sepak-bola-indonesia";

function useJson(path) {
  const [state, set] = useState({ path: null, data: null, error: null });
  useEffect(() => {
    if (!path) return undefined;
    let on = true;
    load(path).then((data) => on && set({ path, data, error: null }), (error) => on && set({ path, data: null, error }));
    return () => { on = false; };
  }, [path]);
  return state.path === path ? state : { data: null, error: null };
}

function Stats({ subject, date }) {
  const rows = facts(subject, date);
  if (!rows.length) return null;
  return <dl className="stats">{rows.map(([k, v]) => <div key={k}><dd key={v}>{v}</dd><dt>{k}</dt></div>)}</dl>;
}

function ClubNow({ subject, snap, children }) {
  const byRev = useClubStatus(subject);
  const info = byRev?.[snap?.rev];
  const idle = info?.status === "free_agent" || info?.status === "pensiun";
  const text = !snap ? (byRev ? "Artikel belum ada di dataset" : "Belum ada data")
    : idle ? info.label
      : info?.status === "data_gagal_terbaca" ? `${clubName(info.klub)} (dipulihkan)`
        : clubName(snap.club) || "Klub tidak tercatat";
  return (
    <p className={`club ${idle ? "idle" : ""}`} key={text}>
      {info?.perlu_dicek && <span className="warn" role="img" aria-label="Perlu dicek" title={info.catatan_cek}>⚠️ </span>}
      {text}
      {idle && info.klub_terakhir && <small>Klub terakhir: {lastClub(info)}</small>}
      {children}
    </p>
  );
}

export function Home({ app, subjects, media, claims, go }) {
  const { date, setDate, hero, setHero } = app;
  const people = FEATURED.map((id) => subjects.find((s) => s.id === id)).filter((s) => s && media[`person-${s.id}`]);
  const player = subjects.find((s) => s.id === hero) ?? people[0];
  const snap = player.snaps[snapIndex(player, date)];
  const periods = usePeriods(player);
  const timnas = subjects.find((s) => s.id === TIMNAS);
  return (
    <main>
      <section className="hero">
        <div className="wrap hero-in">
          <div className="hero-copy">
            <h1>Fakta bola<br />punya tanggal</h1>
            <p>Klub, pelatih, dan jersey berganti. Geser waktunya, lalu cek klaim memakai data yang berlaku pada hari itu.</p>
          </div>
          <Cutout key={player.id} media={media} subject={player} className="hero-man" />
          <div className="hero-now" aria-live="polite">
            <p className="who">{player.title}</p>
            <ClubNow subject={player} snap={snap} />
            {snap?.pos && <p className="sub">{snap.pos}{/^\d+$/.test(snap.no ?? "") ? `, nomor ${snap.no}` : ""}</p>}
            <Stats subject={player} date={date} />
          </div>
        </div>
        <div className="wrap hero-time">
          <TimeMachine date={date} onChange={setDate} periods={periods} locked={!!app.busy} />
          <ul className="roster">
            {people.map((s) => (
              <li key={s.id}>
                <button aria-pressed={s.id === player.id} onClick={() => setHero(s.id)}>
                  <img src={`./${media[`person-${s.id}`].cut}`} alt="" /><span>{s.title.split(" ")[0]}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </section>
      <Fixtures claims={claims} subjects={subjects} media={media} app={app} />
      <section className="wrap block">
        <div className="block-head">
          <h2>Timnas pada {fmt(date)}</h2>
          <a href={`#/skuad/${TIMNAS}`}>Lihat semua skuad</a>
        </div>
        <SquadBoard subject={timnas} date={date} subjects={subjects} media={media} onPlayer={(s) => go(`#/profil/${s.id}`)} />
      </section>
      <section className="wrap block"><h2>Klasemen sistem</h2><Table /></section>
    </main>
  );
}

const TYPES = [["semua", "Semua"], ["pemain", "Pemain"], ["klub", "Klub"], ["pelatih", "Pelatih"], ["timnas", "Timnas"], ["musim", "Musim liga"]];
const PER_PAGE = 8;

function Fixtures({ claims, subjects, media, app }) {
  const [type, setType] = useState("semua");
  const [page, setPage] = useState(0);
  const list = useMemo(() => {
    const pool = claims.filter((c) => type === "semua" || c.type === type);
    const seen = new Set(); // satu klaim per subjek dulu, yang berfoto di depan
    const first = pool.filter((c) => !seen.has(c.subject) && seen.add(c.subject));
    const rest = pool.filter((c) => !first.includes(c));
    const rank = (c) => (media[`person-${c.subject}`] ? 0 : 1);
    return [...first.sort((a, b) => rank(a) - rank(b)), ...rest];
  }, [claims, type, media]);
  const pages = Math.ceil(list.length / PER_PAGE);
  return (
    <section className="wrap block">
      <div className="block-head">
        <h2>Klaim siap diuji</h2>
        <div className="tabs" role="group" aria-label="Jenis klaim">
          {TYPES.filter(([id]) => id === "semua" || claims.some((c) => c.type === id)).map(([id, name]) => (
            <button key={id} aria-pressed={type === id} onClick={() => { setType(id); setPage(0); }}>{name}</button>
          ))}
        </div>
      </div>
      <ul className="fixtures">
        {list.slice(page * PER_PAGE, (page + 1) * PER_PAGE).map((c) => {
          const subject = subjects.find((s) => s.id === c.subject);
          const kit = kitOf(subjects, subject, c.as_of);
          return (
            <li key={c.id}>
              <button disabled={!!app.busy} onClick={() => app.run({ saved: c })} style={{ "--kit": kit?.body ?? "#4a6b7c" }}>
                <span className="fx-top">{fmt(c.as_of)}</span>
                <span className="fx-pic">
                  {media[`person-${c.subject}`] ? <Cutout media={media} subject={subject} /> : <Crest subject={subject} kit={kit} size={92} />}
                </span>
                <span className="fx-claim">{c.claim}</span>
              </button>
            </li>
          );
        })}
      </ul>
      {pages > 1 && (
        <div className="pager">
          <button onClick={() => setPage((page - 1 + pages) % pages)}>Sebelumnya</button>
          <span>{page + 1} dari {pages}</span>
          <button onClick={() => setPage((page + 1) % pages)}>Berikutnya</button>
        </div>
      )}
    </section>
  );
}

function SquadBoard({ subject, date, subjects, media, onPlayer }) {
  const { data, error } = useJson(subject.squad ? `squads/${subject.id}.json` : null);
  const i = snapIndex(subject, date);
  const snap = subject.snaps[i];
  if (error) return <p className="empty">Data skuad gagal dimuat. Muat ulang halaman untuk mencoba lagi.</p>;
  const squad = data?.[i] ?? [];
  const arena = stadiumPhoto(media, snap?.stadium);
  const info = [["Pelatih", snap?.coach === "lowong" ? "Lowong" : snap?.coach], ["Kapten", snap?.captain], ["Stadion", snap?.stadium],
    ["Kapasitas", snap?.capacity?.toLocaleString("id-ID")], ["Caps terbanyak", snap?.caps_record], ["Gol terbanyak", snap?.goals_record]];
  const why = !data ? "Memuat skuad."
    : snap ? "Artikel Wikipedia pada tanggal ini tidak memuat tabel skuad. Geser ke tanggal lain."
      : "Belum ada data pada tanggal ini. Geser ke tanggal yang lebih baru.";
  return (
    <div className="board">
      <div className="board-info">
        <div className="id-card">
          <Crest subject={subject} kit={snap?.kit} size={76} />
          <div><strong>{shortTitle(subject.title)}</strong>{snap?.league && <span>{snap.league}</span>}</div>
        </div>
        <dl className="info">{info.filter((r) => r[1]).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
        {arena && <img className="arena" src={`./${arena.src}`} width={arena.w} height={arena.h} loading="lazy" alt={arena.subject} />}
      </div>
      {squad.length ? (
        <div>
          <Pitch squad={squad} kit={snap.kit} subjects={subjects} media={media} onPlayer={onPlayer} />
          <p className="note">Skuad dikelompokkan menurut posisi, bukan susunan sebelas pemain inti. Sumber: Wikipedia revisi {snap.rev}.</p>
        </div>
      ) : <p className="empty">{why}</p>}
    </div>
  );
}

export function Squads({ id, app, subjects, media, go }) {
  const teams = subjects.filter((s) => s.squad)
    .sort((a, b) => (a.type === b.type ? a.title.localeCompare(b.title) : a.type === "timnas" ? -1 : 1));
  const subject = teams.find((s) => s.id === id) ?? teams.find((s) => s.id === TIMNAS);
  const strip = useRef(null);
  useEffect(() => {
    const on = strip.current.querySelector("[aria-current]");
    strip.current.scrollLeft = on.offsetLeft - (strip.current.clientWidth - on.offsetWidth) / 2;
  }, [subject.id]);
  return (
    <main className="wrap page">
      <h1>Skuad</h1>
      <ul className="teams" ref={strip}>
        {teams.map((s) => (
          <li key={s.id}>
            <a href={`#/skuad/${s.id}`} aria-current={s.id === subject.id ? "page" : undefined}>
              <Crest subject={s} kit={kitOf(subjects, s, app.date)} size={40} /><span>{shortTitle(s.title)}</span>
            </a>
          </li>
        ))}
      </ul>
      <TimeMachine date={app.date} onChange={app.setDate} locked={!!app.busy} />
      <SquadBoard subject={subject} date={app.date} subjects={subjects} media={media} onPlayer={(s) => go(`#/profil/${s.id}`)} />
    </main>
  );
}

function Career({ subject, date }) {
  const snap = subject.snaps[snapIndex(subject, date)];
  if (!snap?.career?.length) return null;
  const max = Math.max(1, ...snap.career.map((r) => r[2] ?? 0));
  return (
    <div className="career">
      <h2>Laga dan gol per klub</h2>
      <table>
        <thead><tr><th>Tahun</th><th>Klub</th><th className="n">Laga</th><th className="n">Gol</th></tr></thead>
        <tbody>
          {snap.career.map((r, i) => (
            <tr key={i}>
              <td>{r[0]}</td><td><span className="barline" style={{ "--w": `${((r[2] ?? 0) / max) * 100}%` }}>{r[1]}</span></td>
              <td className="n">{r[2] ?? "–"}</td><td className="n">{r[3] ?? "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="note">Angka menurut Wikipedia revisi {snap.rev}, berlaku pada {fmt(date)}.</p>
    </div>
  );
}

export function Profile({ id, app, subjects, media, claims }) {
  const subject = subjects.find((s) => s.id === id);
  const periods = usePeriods(subject);
  const byRev = useClubStatus(subject);
  if (!subject) return <Missing />;
  const snap = subject.snaps[snapIndex(subject, app.date)];
  const status = byRev?.[snap?.rev]?.status;
  const mine = claims.filter((c) => c.subject === id);
  return (
    <main>
      <section className="hero">
        <div className="wrap hero-in">
          <div className="hero-copy">
            <h1>{subject.title}</h1>
            <p>{[snap?.pos, snap?.born && `lahir di ${snap.born}`].filter(Boolean).join(", ")}</p>
          </div>
          <Cutout media={media} subject={subject} className="hero-man" />
          <div className="hero-now" aria-live="polite">
            <ClubNow subject={subject} snap={snap} />
            {(!status || status === "ada_klub") && clubNote(snap?.club) && <p className="sub">{clubNote(snap.club)}</p>}
            <Stats subject={subject} date={app.date} />
          </div>
        </div>
        <div className="wrap hero-time"><TimeMachine date={app.date} onChange={app.setDate} periods={periods} locked={!!app.busy} /></div>
      </section>
      <section className="wrap block two">
        <Career subject={subject} date={app.date} />
        {mine.length > 0 && (
          <div>
            <h2>Klaim tentang {subject.title}</h2>
            <ul className="claim-list">
              {mine.map((c) => <li key={c.id}><button disabled={!!app.busy} onClick={() => app.run({ saved: c })}>{c.claim}<small>{fmt(c.as_of)}</small></button></li>)}
            </ul>
          </div>
        )}
      </section>
    </main>
  );
}

const VERSUS = /^Bukti menyebut (.+?), bukan (.+?)\.?$/;

/** Potongan teks di sekitar nilai yang disebut di alasan. */
function excerpt(text, focus) {
  const at = focus ? text.toLowerCase().indexOf(focus.toLowerCase()) : -1;
  if (at < 0) return text.slice(0, 240) + (text.length > 240 ? "…" : "");
  const from = Math.max(0, at - 110);
  const end = at + focus.length;
  return <>{from ? "…" : ""}{text.slice(from, at)}<mark>{text.slice(at, end)}</mark>{text.slice(end, end + 130)}{text.length > end + 130 ? "…" : ""}</>;
}

function Evidence({ answer, passages, focus }) {
  const list = [...answer.evidence].sort((a, b) => b.cited - a.cited).filter((e) => passages[e.id]);
  if (!list.length) return <p className="empty">Sistem ini tidak membaca bukti untuk klaim ini.</p>;
  return (
    <ul className="evidence">
      {list.map(({ id, cited }) => {
        const p = passages[id];
        return (
          <li key={id} className={cited ? "cited" : ""}>
            <div className="ev-src">
              <strong>{{ wikipedia: "Wikipedia", wikidata: "Wikidata" }[p.source] ?? "Riwayat data"}</strong>
              <span>{p.title}{p.section && p.section !== "infobox" ? `, ${p.section}` : ""}</span>
              {p.valid_from && <span>Berlaku {fmtShort(p.valid_from)} sampai {p.valid_to ? fmtShort(p.valid_to) : "sekarang"}</span>}
              <em>{cited ? "Dikutip sistem" : "Dibaca, tidak dikutip"}</em>
            </div>
            <div>
              <blockquote>{excerpt(p.text, focus)}</blockquote>
              <details><summary>Teks lengkap</summary><p className="full">{p.text}</p></details>
              {/^https:/.test(p.source_url ?? "") && <a href={p.source_url} target="_blank" rel="noreferrer">Buka revisi asli</a>}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

export function Result({ id, app, subjects, media }) {
  const isLive = id === "live";
  const saved = useJson(isLive ? null : `claims/${id}.json`);
  const item = isLive ? app.result : saved.data;
  const { date, setDate, mode, live } = app;
  const subject = subjects.find((s) => s.id === item?.subject);
  const periods = usePeriods(subject);
  if (saved.error) return <Missing />;
  const job = isLive ? app.busy : null; // pemeriksaan yang sedang berjalan
  if (!item || (job && job.claim !== item.claim)) {
    return (
      <main className="wrap page">
        <h1>{isLive && !job ? "Belum ada hasil" : job?.claim ?? "Memuat klaim"}</h1>
        {isLive && !job ? <p className="lead">Isi klaim di atas lalu tekan Cek klaim.</p>
          : <Checking job={job}>{job && `dengan ${job.stage.toUpperCase()} untuk ${fmt(job.date)}. Sistem sedang mencari bukti dan menyusun jawaban.`}</Checking>}
      </main>
    );
  }
  const stage = isLive ? item.stage : app.stage;
  const answer = isLive ? item.answer : item.answers[stage];
  const vs = VERSUS.exec(answer.rationale ?? "");
  const snap = subject?.snaps[snapIndex(subject, date)];
  const player = subject?.type === "pemain";
  const kit = kitOf(subjects, subject, date);
  const origin = !isLive ? "Jawaban tersimpan dari pengujian."
    : answer.from_cache ? "Model gagal, ini jawaban tersimpan." : "Dijalankan langsung.";
  return (
    <main>
      <section className="hero match">
        <div className="wrap match-in">
          <div className="match-pic">
            {subject && (media[`person-${subject.id}`]
              ? <Cutout media={media} subject={subject} /> : <Crest subject={subject} kit={kit} size={230} />)}
          </div>
          <div className="match-main">
            <p className="asof">{job ? "Memeriksa" : "Putusan"} untuk {fmt(job?.date ?? item.as_of)}</p>
            <h1>{item.claim}</h1>
            {job ? <Checking job={job}>ulang dengan {job.stage.toUpperCase()}. Sistem sedang mencari bukti dan menyusun jawaban.</Checking> : (
              <>
                <div key={`${stage}${answer.label}`} className="stamp"><Verdict label={answer.label} big /></div>
                {vs ? (
                  <div className="versus">
                    <div><small>Klaim</small><strong>{vs[2]}</strong></div><i>vs</i><div><small>Bukti</small><strong>{vs[1]}</strong></div>
                  </div>
                ) : <p className="why">{answer.rationale || "Sistem tidak menulis alasan."}</p>}
                <p className="meta">
                  {stage.toUpperCase()}, {STAGE_NAME[stage]}. {dec(answer.latency_s)} detik. {origin}
                  {item.gold && <> Label acuan: <Verdict label={item.gold} /></>}
                </p>
              </>
            )}
          </div>
        </div>
        {!isLive && (
          <div className="wrap stage-tabs" role="group" aria-label="Pilih sistem">
            {STAGES.map(([s, name]) => (
              <button key={s} disabled={!!app.busy} aria-pressed={s === stage} onClick={() => app.setStage(s)}>
                <b>{s.toUpperCase()}</b><span>{name}</span><Verdict label={item.answers[s].label} />
              </button>
            ))}
          </div>
        )}
      </section>

      <section className="wrap block">
        <h2>Mesin waktu{subject ? `: ${shortTitle(subject.title)}` : ""}</h2>
        <TimeMachine date={date} onChange={setDate} periods={periods} claimDate={item.as_of} locked={!!app.busy}
          onCommit={mode === "live" ? (d) => d !== item.as_of && app.run({ date: d, claim: item.claim }) : undefined} />
        <div className="moved" aria-live="polite">
          {job ? <p className="busy-note"><i className="spinner" aria-hidden="true" />Memeriksa ulang untuk {fmt(job.date)}. Slider dikunci sampai selesai.</p> : date !== item.as_of ? (
            <>
              <p>
                <b>Data di bawah untuk {fmt(date)}.</b> Putusan di atas tetap untuk {fmt(item.as_of)}.
                {mode === "live" ? " Pemeriksaan ulang berjalan setelah slider dilepas."
                  : live ? " Pindah ke Live untuk memeriksa ulang di tanggal ini." : " Memeriksa ulang di tanggal ini butuh mode Live."}
              </p>
              <button disabled={!!app.busy} onClick={() => setDate(item.as_of)}>Kembali ke tanggal klaim</button>
            </>
          ) : <p>Geser untuk melihat data pada tanggal lain.</p>}
        </div>
        {player && (
          <div className="now-row">
            <ClubNow subject={subject} snap={snap}>
              {vs && snap?.club && periods.some((p) => p.name && (sameName(p.name, vs[2]) || sameName(p.name, vs[1])))
                && <small>{sameName(vs[2], clubName(snap.club)) ? "Sama dengan klaim" : "Beda dengan klaim"}</small>}
            </ClubNow>
            <Stats subject={subject} date={date} />
          </div>
        )}
        {subject && !subject.squad && !player && <Stats subject={subject} date={date} />}
        {subject?.squad && <SquadBoard subject={subject} date={date} subjects={subjects} media={media} onPlayer={(s) => app.go(`#/profil/${s.id}`)} />}
      </section>

      <section className={`wrap block ${job ? "stale" : ""}`}><h2>Bukti yang dibaca sistem</h2><Evidence answer={answer} passages={item.passages} focus={vs?.[1]} /></section>
      {!isLive && (
        <section className="wrap block">
          <h2>Adu tujuh sistem</h2>
          <div className="scroll"><table className="duel">
            <thead><tr><th>Sistem</th><th>Putusan</th><th>Alasan yang ditulis model</th><th className="n">Detik</th></tr></thead>
            <tbody>
              {STAGES.map(([s, name]) => {
                const a = item.answers[s];
                return (
                  <tr key={s} className={s === stage ? "on" : ""}>
                    <td><b>{s.toUpperCase()}</b> {name}</td><td><Verdict label={a.label} /></td><td>{a.rationale}</td><td className="n">{dec(a.latency_s)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table></div>
        </section>
      )}
      {player && <section className="wrap block"><Career subject={subject} date={date} /></section>}
    </main>
  );
}

function Table() {
  const { data, error } = useJson("results.json");
  if (error) return <p className="empty">Hasil uji gagal dimuat. Muat ulang halaman untuk mencoba lagi.</p>;
  if (!data) return null;
  const rows = STAGES.map(([id, name]) => ({ id, name, ...data[id] })).sort((a, b) => b.macro_f1 - a.macro_f1);
  return (
    <>
      <div className="scroll"><table className="league">
        <thead>
          <tr><th>#</th><th>Sistem</th><th className="n">Macro-F1</th><th className="n">Akurasi</th><th className="n">Salah yakin</th>
            <th className="n">Panggilan model</th><th className="n">Detik per klaim</th></tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={r.id}>
              <td>{i + 1}</td><td><b>{r.id.toUpperCase()}</b> {r.name}</td>
              <td className="n"><span className="barline" style={{ "--w": `${r.macro_f1 * 100}%` }}>{dec(r.macro_f1, 3)}</span></td>
              <td className="n">{dec(r.accuracy * 100)}%</td><td className="n">{dec(r.false_confident_rate * 100)}%</td>
              <td className="n">{dec(r.llm_calls_per_claim)}</td><td className="n">{dec(r.latency_mean_s)}</td>
            </tr>
          ))}
        </tbody>
      </table></div>
      <p className="note">Rata-rata 3 seed pada 110 klaim uji. Salah yakin: sistem memberi putusan tegas padahal keliru.</p>
    </>
  );
}

const SLICES = { easy: "Mudah", temporal: "Bergantung waktu", numeric: "Angka", multi_hop: "Dua langkah", conflict: "Sumber bertentangan", no_evidence: "Tanpa bukti" };

export function Results() {
  const { data } = useJson("results.json");
  return (
    <main className="wrap page">
      <h1>Klasemen sistem</h1>
      <Table />
      {data && (
        <section className="block">
          <h2>Akurasi per jenis klaim</h2>
          <div className="scroll"><table className="heat">
            <thead><tr><th>Jenis klaim</th>{STAGES.map(([s]) => <th key={s} className="n">{s.toUpperCase()}</th>)}</tr></thead>
            <tbody>
              {Object.entries(SLICES).map(([key, name]) => (
                <tr key={key}><td>{name}</td>
                  {STAGES.map(([s]) => <td key={s} className="n" style={{ "--v": data[s].slices[key] }}>{dec(data[s].slices[key] * 100, 0)}%</td>)}
                </tr>
              ))}
            </tbody>
          </table></div>
        </section>
      )}
    </main>
  );
}

export function Credits({ media }) {
  return (
    <main className="wrap page">
      <h1>Kredit foto dan data</h1>
      <p className="lead">Semua foto berasal dari Wikimedia Commons. Foto orang diubah: latarnya dihapus dan ukurannya diperkecil. Hasil ubahan foto CC BY-SA memakai lisensi yang sama.</p>
      <p className="lead">Teks artikel: Wikipedia bahasa Indonesia, CC BY-SA 4.0. Fakta: Wikidata, CC0. Lencana dan jersey digambar ulang dari warna, bukan logo resmi klub.</p>
      <ul className="credits">
        {Object.entries(media).map(([key, m]) => (
          <li key={key}>
            <a href={m.page} target="_blank" rel="noreferrer">{m.subject}</a> oleh {m.author},{" "}
            {m.license_url ? <a href={m.license_url} target="_blank" rel="noreferrer">{m.license}</a> : m.license}
          </li>
        ))}
      </ul>
    </main>
  );
}

export function Missing() {
  return <main className="wrap page"><h1>Halaman tidak ada</h1><p className="lead"><a href="#/">Kembali ke halaman utama</a></p></main>;
}

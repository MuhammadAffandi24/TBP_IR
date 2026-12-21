import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/saira/400.css";
import "@fontsource/saira/600.css";
import "@fontsource/saira-extra-condensed/600.css";
import "@fontsource/saira-extra-condensed/800.css";
import "./style.css";
import { MAX_DATE, checkLive, findSubject, kitOf, load } from "./data.js";
import { MusicPlayer } from "./music.jsx";
import { Console } from "./ui.jsx";
import { Credits, Home, Missing, Profile, Result, Results, Squads } from "./pages.jsx";

const route = () => location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
const go = (hash) => { location.hash = hash; };

function App({ subjects, media, claims }) {
  const [[page, id], setRoute] = useState(route);
  const [claim, setClaim] = useState("");
  const [date, setDate] = useState(MAX_DATE);
  const [stage, setStageState] = useState("b5");
  const [mode, setMode] = useState("demo");
  const [live, setLive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [hero, setHero] = useState("rizky-ridho");
  const running = useRef(false);
  const waiting = useRef(null);

  useEffect(() => {
    const change = () => { setRoute(route()); scrollTo(0, 0); };
    addEventListener("hashchange", change);
    return () => removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    const ask = () => fetch("./health").then((r) => r.json()).then((h) => setLive(!!h.model_loaded)).catch(() => setLive(false));
    ask();
    const timer = setInterval(ask, 30000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => { if (!live) setMode("demo"); }, [live]);

  // Tautan langsung ke klaim tersimpan: samakan isi kolom dan tanggalnya.
  useEffect(() => {
    const c = page === "klaim" && claims.find((x) => x.id === id);
    if (c) { setClaim(c.claim); setDate(c.as_of); setError(""); }
  }, [page, id, claims]);

  // GPU memproses satu klaim pada satu waktu. Selama sibuk, hanya permintaan terakhir yang disimpan.
  const ask = useCallback(async (first) => {
    if (running.current) { waiting.current = first; return; }
    running.current = true;
    setBusy(true);
    for (let job = first; job; job = waiting.current) {
      waiting.current = null;
      setError("");
      try {
        const answer = await checkLive(job);
        if (!waiting.current) setResult({ ...job, as_of: job.date, subject: findSubject(subjects, job.claim)?.id, ...answer });
      } catch (e) {
        setError(e instanceof TypeError ? "Server model tidak terhubung. Jalankan API lalu coba lagi, atau pakai Demo." : e.message);
      }
    }
    running.current = false;
    setBusy(false);
  }, [subjects]);

  const run = ({ saved, claim: text = claim, date: at = date }) => {
    setError("");
    if (mode === "live") {
      if (saved) { text = saved.claim; at = saved.as_of; setClaim(text); setDate(at); }
      if (text.trim().length < 5) { setError("Klaim minimal 5 huruf."); return; }
      if (page !== "klaim" || id !== "live") { setResult(null); go("#/klaim/live"); }
      ask({ claim: text.trim(), date: at, stage });
      return;
    }
    const hit = saved ?? claims.find((c) => c.claim.toLowerCase() === text.trim().toLowerCase());
    if (!hit) { setError("Klaim ini belum punya jawaban tersimpan. Pilih dari daftar, atau pakai Live untuk klaim bebas."); return; }
    setClaim(hit.claim);
    setDate(hit.as_of);
    go(`#/klaim/${hit.id}`);
  };
  const setStage = (s) => {
    setStageState(s);
    if (mode === "live" && page === "klaim" && id === "live" && result) ask({ claim: result.claim, date, stage: s });
  };

  const app = { claim, setClaim, date, setDate, stage, setStage, mode, setMode, live, run, busy, error, result, hero, setHero, go };
  const focus = page === "klaim" ? (id === "live" ? result?.subject : claims.find((c) => c.id === id)?.subject)
    : page === "skuad" ? id || "tim-nasional-sepak-bola-indonesia" : page === "profil" ? id : hero;
  const accent = kitOf(subjects, subjects.find((s) => s.id === focus), date)?.body ?? "#b8ff3c";
  useEffect(() => { document.documentElement.style.setProperty("--kit", accent); }, [accent]);

  const props = { app, subjects, media, claims, go };
  const views = {
    "": () => <Home {...props} />,
    klaim: () => <Result key={id} id={id} {...props} />,
    skuad: () => <Squads id={id} {...props} />,
    profil: () => <Profile id={id} {...props} />,
    hasil: () => <Results />,
    kredit: () => <Credits media={media} />,
  };
  return (
    <>
      <header className="top">
        <div className="wrap top-in">
          <a className="logo" href="#/">BOLA<b>CEK</b></a>
          <nav aria-label="Utama">
            {[["", "Cek klaim"], ["skuad", "Skuad"], ["hasil", "Klasemen"]].map(([to, name]) => (
              <a key={to} href={`#/${to}`} aria-current={page === to || (to === "" && page === "klaim") ? "page" : undefined}>{name}</a>
            ))}
          </nav>
        </div>
      </header>
      <Console app={app} claims={claims} />
      {(views[page] ?? (() => <Missing />))()}
      <footer>
        <div className="wrap">
          <p>Data: snapshot Wikipedia dan Wikidata, Januari 2021 sampai Juli 2026. Putusan mengikuti isi data pada tanggal klaim, jadi tetap periksa buktinya.</p>
          <a href="#/kredit">Kredit foto dan data</a>
        </div>
      </footer>
      <MusicPlayer />
    </>
  );
}

const root = createRoot(document.getElementById("root"));
Promise.all(["subjects.json", "media.json", "claims.json"].map(load)).then(
  ([subjects, media, claims]) => root.render(<App subjects={subjects} media={media} claims={claims} />),
  () => root.render(
    <main className="wrap page"><h1>Data gagal dimuat</h1><p className="lead">Muat ulang halaman. Jika tetap gagal, buat ulang data dengan web/tools/build_data.py.</p></main>,
  ),
);

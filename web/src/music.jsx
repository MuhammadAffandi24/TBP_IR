import { useEffect, useRef, useState } from "react";

const ICONS = {
  prev: "M5 4h3v16H5zM20 4v16L9 12z",
  play: "M6 3l15 9-15 9z",
  pause: "M5 4h5v16H5zM14 4h5v16h-5z",
  next: "M16 4h3v16h-3zM4 4l11 8-11 8z",
};
const Icon = ({ name }) => <svg viewBox="0 0 24 24" aria-hidden="true"><path d={ICONS[name]} /></svg>;

/** "Artis - Judul.mp3" -> artis dan judul. Tanpa " - ", seluruh nama jadi judul. */
const parse = (file) => {
  const name = file.replace(/\.[^.]+$/, "");
  const at = name.indexOf(" - ");
  return { file, artist: at < 0 ? "" : name.slice(0, at), title: at < 0 ? name : name.slice(at + 3) };
};
const savedVolume = () => {
  const v = parseFloat(localStorage.getItem("volume"));
  return v >= 0 && v <= 1 ? v : 0.5;
};

/** Pemutar lagu dari folder music/. Tidak tampil jika folder itu kosong atau tidak ada. */
export function MusicPlayer() {
  const audio = useRef(null);
  const [songs, setSongs] = useState([]);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [failed, setFailed] = useState(false);
  const [volume, setVolume] = useState(savedVolume);
  const [toast, setToast] = useState(null);
  const [open, setOpen] = useState(false); // hanya untuk layar sentuh; dengan cursor cukup hover (CSS)
  const box = useRef(null);

  useEffect(() => {
    fetch("./music/list.json", { cache: "no-cache" }).then((r) => (r.ok ? r.json() : [])).then((files) => setSongs(files.map(parse)), () => {});
  }, []);
  useEffect(() => {
    if (audio.current) audio.current.volume = volume;
    localStorage.setItem("volume", volume);
  }, [volume, songs]);
  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(() => setToast(null), 4500);
    return () => clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    const away = (e) => box.current?.contains(e.target) || setOpen(false);
    addEventListener("pointerdown", away);
    return () => removeEventListener("pointerdown", away);
  }, []);

  // AbortError: di-skip sebelum sempat berbunyi. NotAllowedError: browser menunggu interaksi pengunjung.
  const onError = (e) => !["AbortError", "NotAllowedError"].includes(e.name) && setFailed(true);
  const start = (to) => {
    const i = (to + songs.length) % songs.length; // setelah lagu terakhir kembali ke lagu pertama
    setIndex(i);
    setFailed(false);
    audio.current.src = `./music/${encodeURIComponent(songs[i].file)}`;
    audio.current.play().then(
      () => setToast({ ...songs[i], id: Date.now() }),
      onError,
    );
  };

  // Putar saat halaman dibuka. Jika browser memblokir suara, mulai pada klik, ketukan, atau tombol pertama.
  useEffect(() => {
    if (!songs.length) return undefined;
    const a = audio.current;
    const events = ["pointerup", "click", "keydown"];
    const stop = () => events.forEach((n) => removeEventListener(n, first, true));
    const first = (e) => {
      if (box.current?.contains(e.target)) stop(); // tombol pemutar mengurus dirinya sendiri
      else if (a.paused) start(0);
    };
    events.forEach((n) => addEventListener(n, first, true));
    a.addEventListener("playing", stop, { once: true });
    start(0);
    return () => { stop(); a.removeEventListener("playing", stop); };
  }, [songs]);

  if (!songs.length) return null;
  const song = songs[index];
  const toggle = () => {
    const a = audio.current;
    if (!a.src || failed) start(index);
    else if (a.paused) a.play().catch(onError);
    else a.pause();
  };
  return (
    <aside ref={box} className={`player ${playing ? "on" : ""} ${open ? "open" : ""}`} aria-label="Pemutar musik">
      <audio ref={audio} onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => start(index + 1)} />
      <div className="toast-slot" role="status">
        {toast && <p className="toast" key={toast.id}>Playing - {toast.title}</p>}
      </div>
      <button className="disc" aria-label={playing ? "Jeda musik" : "Putar musik"}
        onClick={() => (matchMedia("(hover: none)").matches ? setOpen(!open) : toggle())}><i /></button>
      <div className="deck">
        <div className="song">
          <strong title={song.title}>{song.title}</strong>
          <span>{failed ? "Lagu gagal diputar" : song.artist}</span>
        </div>
        <div className="keys">
          <button onClick={() => start(index - 1)} aria-label="Lagu sebelumnya"><Icon name="prev" /></button>
          <button className="main" onClick={toggle} aria-label={playing ? "Jeda" : "Putar"}><Icon name={playing ? "pause" : "play"} /></button>
          <button onClick={() => start(index + 1)} aria-label="Lagu berikutnya"><Icon name="next" /></button>
        </div>
        <label className="vol">
          <span>Volume</span>
          <input type="range" min="0" max="1" step="0.05" value={volume} aria-valuetext={`${Math.round(volume * 100)}%`}
            onChange={(e) => setVolume(+e.target.value)} />
        </label>
      </div>
    </aside>
  );
}

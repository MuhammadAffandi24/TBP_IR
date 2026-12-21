export const MIN_DATE = "2021-01-01";
export const MAX_DATE = "2026-07-01"; // snapshot terakhir di corpus
const DAY = 86400000;

export const STAGES = [
  ["b0", "Model saja"],
  ["b1", "Model + contoh"],
  ["b2", "Cari bukti"],
  ["b3", "Pencarian hybrid"],
  ["b4", "Rencana dan cek"],
  ["b5", "Model terlatih"],
  ["b6", "Agen dengan tool"],
];
export const STAGE_NAME = Object.fromEntries(STAGES);
export const VERDICT = {
  SUPPORTED: { text: "Didukung", cls: "sup" },
  REFUTED: { text: "Dibantah", cls: "ref" },
  NOT_ENOUGH_EVIDENCE: { text: "Bukti belum cukup", cls: "nee" },
};
export const verdictOf = (label) => VERDICT[label] ?? { text: "Tidak terbaca", cls: "nee" };

const cache = new Map();
export function load(path) {
  if (!cache.has(path)) {
    const job = fetch(`./data/${path}`).then((r) => {
      if (!r.ok) throw new Error(`${path}: ${r.status}`);
      return r.json();
    });
    job.catch(() => cache.delete(path));
    cache.set(path, job);
  }
  return cache.get(path);
}

export const toDay = (iso) => Math.round(Date.parse(iso.slice(0, 10) + "T00:00:00Z") / DAY);
export const toIso = (day) => new Date(day * DAY).toISOString().slice(0, 10);
const long = new Intl.DateTimeFormat("id-ID", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
const short = new Intl.DateTimeFormat("id-ID", { month: "short", year: "numeric", timeZone: "UTC" });
export const fmt = (iso) => long.format(Date.parse(iso.slice(0, 10)));
export const fmtShort = (iso) => short.format(Date.parse(iso.slice(0, 10)));
export const dec = (n, d = 1) => n.toLocaleString("id-ID", { minimumFractionDigits: d, maximumFractionDigits: d });

/** Indeks revisi yang berlaku pada tanggal itu: from <= tanggal < to. -1 jika belum ada data. */
export function snapIndex(subject, date) {
  return subject.snaps.findIndex((s) => s.from <= date && (!s.to || date < s.to));
}

export const clubName = (raw) => (raw ?? "").replace(/\s*\(.*$/, "").replace(/['’]$/, "").trim();
export const clubNote = (raw) => /\(([^)]*)/.exec(raw ?? "")?.[1] ?? "";

const words = (s) =>
  new Set(
    s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/f\.c\.?/g, " ").replace(/[^a-z0-9]+/g, " ")
      .split(" ").filter((w) => w && !["fc", "f", "c", "k", "a", "s", "stadion", "stadium"].includes(w)),
  );
export function sameName(a, b) {
  const [x, y] = [words(a), words(b)];
  if (!x.size || !y.size) return false;
  const [small, big] = x.size <= y.size ? [x, y] : [y, x];
  return [...small].every((w) => big.has(w));
}

/** Gabungkan revisi berurutan dengan klub yang sama menjadi satu periode. */
export function clubPeriods(subject) {
  const out = [];
  for (const s of subject.snaps) {
    const name = clubName(s.club);
    const last = out.at(-1);
    if (last && (last.name === name || (name && last.name && sameName(last.name, name)))) last.to = s.to;
    else out.push({ name, id: s.club_id, from: s.from, to: s.to });
  }
  return out;
}

const plain = (s) => s.toLowerCase().replace(/\(indonesia\)/g, "").replace(/f\.c\./g, "fc").replace(/[.\s]+/g, " ").trim();
/** Subjek yang disebut di klaim bebas: judul terpanjang yang cocok. */
export function findSubject(subjects, claim) {
  const text = plain(claim);
  const hit = subjects.filter((s) => text.includes(plain(s.title))).sort((a, b) => b.title.length - a.title.length)[0];
  if (hit) return hit;
  return /timnas|tim nasional/.test(text) ? subjects.find((s) => s.id === "tim-nasional-sepak-bola-indonesia") : undefined;
}

const ALIAS = {
  "Jakarta International Stadium": "Stadion Internasional Jakarta",
  "Stadion Gelora Madura Ratu Pemellingan": "Stadion Gelora Ratu Pamelingan",
  "Stadion Internasional Maguwoharjo": "Stadion Maguwoharjo",
};
const key = (name) => [...words(name)].sort().join(" ");
export function stadiumPhoto(media, name) {
  if (!name) return null;
  const want = ALIAS[name] ?? name;
  return Object.values(media).find((m) => m.kind === "stadium" && key(m.subject) === key(want)) ?? null;
}

export function kitOf(subjects, subject, date) {
  if (!subject) return null;
  const snap = subject.snaps[snapIndex(subject, date)];
  if (!snap) return null;
  if (snap.kit) return snap.kit;
  const club = snap.club_id && subjects.find((s) => s.id === snap.club_id);
  return club ? (club.snaps[snapIndex(club, date)] ?? club.snaps.at(-1)).kit ?? null : null;
}

export const shortTitle = (t) =>
  t.replace("Tim nasional sepak bola ", "Timnas ").replace(" (Indonesia)", "").replace(/ F\.C\./, "");

/** Jawaban API -> bentuk yang sama dengan jawaban tersimpan. */
export async function checkLive({ claim, date, stage }) {
  const r = await fetch("./check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ claim, as_of: date, stage }),
  });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof body.detail === "string" ? body.detail : `Permintaan ditolak (${r.status}).`);
  return {
    passages: Object.fromEntries(body.evidence.map((e) => [e.passage_id, e])),
    answer: {
      label: body.label, rationale: body.rationale, latency_s: body.usage.latency_s, from_cache: body.from_cache,
      evidence: body.evidence.map((e) => ({ id: e.passage_id, cited: !!e.cited })), queries: [], tools: [],
    },
  };
}

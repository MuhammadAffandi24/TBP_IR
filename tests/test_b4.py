"""Test B4 tanpa GPU: LLM dan pencarian tiruan."""

import json
import unittest
import unittest.mock

from pipeline.b4 import B4, B4Fixed, B4Lama, B4NoRetry
from pipeline.b4.b4 import merge, quote_found, read_plan
from pipeline.common import Claim, Generation
from tests.test_b2 import passage


class ScriptedLLM:
    """Jawaban berbeda per langkah, dikenali dari isi prompt system."""

    def __init__(self, plan, verify, bridge='{"jawaban": ""}'):
        self.replies = {"query pencarian": plan, "satu pertanyaan": bridge, "pemeriksa fakta": verify}
        self.steps = []

    def generate(self, messages, seed):
        step = next(key for key in self.replies if key in messages[0]["content"])
        self.steps.append((step, messages[-1]["content"]))
        return Generation(self.replies[step], 10, 5, 0.1)


class TableRetriever:
    """Hasil pencarian per query; query lain mendapat daftar kosong."""

    def __init__(self, table):
        self.table = table
        self.queries = []

    def search(self, query, as_of, k):
        self.queries.append(query)
        return self.table.get(query, [])[:k]

    def describe(self):
        return {"backend": "table"}


def hit(name, text, score=6.0):
    return passage(name, "2025-01-01T00:00:00Z", text, score=score)


CLUB = hit("pemain", "Ricky bermain untuk Dewa United FC sejak 2023.")
GROUND = hit("klub", "Data ringkas Dewa United FC (infobox). ground: Stadion Internasional Banten")
CLAIM = Claim("X-1", "Ricky bermain untuk klub yang bermarkas di Stadion Madura.", "2025-07-01")
VERIFY = ('{"kutipan": "Dewa United FC sejak 2023 ... ground: Stadion Internasional Banten", "bukti": [1, 2], '
          '"nilai_bukti": "Stadion Internasional Banten", "nilai_klaim": "Stadion Madura", '
          '"label": "REFUTED", "alasan": "Markasnya berbeda."}')


class HelperTest(unittest.TestCase):
    def test_plan(self):
        self.assertEqual(read_plan('{"query": ["a", "b [Q1]"]}', "klaim"), (["a", "b [Q1]"], True))
        self.assertEqual(read_plan('{"query": ["a [Q1]"]}', "klaim"), (["a"], True))  # menunjuk dirinya sendiri
        self.assertEqual(read_plan('{"query": ["a", "b", "c", "d"]}', "klaim")[0], ["a", "b", "c"])
        self.assertEqual(read_plan("rusak", "klaim"), (["klaim"], False))
        self.assertEqual(read_plan('{"query": []}', "klaim"), (["klaim"], False))

    def test_merge_takes_turns_and_skips_duplicates(self):
        a, b, c, d = (hit(n, f"teks {n}") for n in "abcd")
        same_text = hit("a2", "teks a")
        self.assertEqual([p["passage_id"] for p in merge([[a, b, c], [same_text, d]], 3)], ["a", "d", "b"])
        self.assertEqual([p["passage_id"] for p in merge([[a, b, c, d]], 3)], ["a", "b", "c"])

    def test_merge_takes_one_part_of_a_wikidata_list(self):
        def part(name, section="anggota klub olahraga", source="wikidata"):
            return {**hit(name, f"teks {name}"), "source": source, "doc_id": "Q1@1", "section": section}

        c0, c1, born = part("c0"), part("c1"), part("born", "tanggal lahir")
        lead, infobox = part("f0", "", "wikipedia"), part("infobox", "", "wikipedia")
        ids = lambda lists, k=3: [p["passage_id"] for p in merge(lists, k)]  # noqa: E731
        # Kasus Jordi Amat: dua potongan daftar klub Wikidata membuang infobox.
        self.assertEqual(ids([[c0, c1, lead, infobox], [lead, c1, infobox]]), ["c0", "f0", "infobox"])
        self.assertEqual(ids([[c0, born, lead]]), ["c0", "born", "f0"])  # properti lain tidak dibatasi
        self.assertEqual(ids([[c0, c1, lead]]), ["c0", "f0", "c1"])  # sisa jatah diisi potongan yang dilewati
        self.assertEqual(ids([[c0, c1]], 1), ["c0"])

    def test_quote(self):
        self.assertTrue(quote_found("lahir pada 16 Maret 1986.", [hit("a", "Boaz lahir pada 16 Maret 1986.")]))
        self.assertTrue(quote_found("Dewa United FC ... ground: Stadion Internasional Banten", [CLUB, GROUND]))
        self.assertFalse(quote_found("lahir pada 16 Maret 1989", [hit("a", "Boaz lahir pada 16 Maret 1986.")]))
        self.assertFalse(quote_found("", [CLUB]))
        self.assertTrue(quote_found("Fabio Lefundes", [hit("a", "pelatih: Fábio Lefundes")]))


class B4Test(unittest.TestCase):
    def run_b4(self, plan, verify, table, bridge='{"jawaban": ""}'):
        llm, retriever = ScriptedLLM(plan, verify, bridge), TableRetriever(table)
        return B4Lama(llm, retriever).predict(CLAIM, 1), llm, retriever

    def test_sequential_query_uses_answer_of_first(self):
        result, llm, retriever = self.run_b4(
            '{"query": ["klub Ricky", "markas [Q1]"]}', VERIFY,
            {"klub Ricky": [CLUB], "markas Dewa United FC": [GROUND]}, '{"jawaban": "Dewa United FC"}')
        self.assertEqual(retriever.queries, ["klub Ricky", "markas Dewa United FC"])
        self.assertEqual([s for s, _ in llm.steps], ["query pencarian", "satu pertanyaan", "pemeriksa fakta"])
        self.assertEqual(result.label, "REFUTED")
        self.assertEqual([p["passage_id"] for p in result.evidence], ["pemain", "klub"])
        self.assertEqual(len(result.calls), 3)
        self.assertFalse(result.trace["retry"])

    def test_answer_not_in_evidence_falls_back_to_claim(self):
        _, _, retriever = self.run_b4('{"query": ["klub Ricky", "markas [Q1]"]}', VERIFY,
                                      {"klub Ricky": [CLUB]}, '{"jawaban": "Persija Jakarta"}')
        self.assertEqual(retriever.queries[1], CLAIM.text)

    def test_parallel_queries_need_no_bridge(self):
        _, llm, retriever = self.run_b4('{"query": ["klub Ricky", "riwayat Ricky"]}', VERIFY,
                                        {"klub Ricky": [CLUB], "riwayat Ricky": [GROUND]})
        self.assertEqual(retriever.queries, ["klub Ricky", "riwayat Ricky"])
        self.assertEqual(len(llm.steps), 2)

    def test_weak_query_is_retried_once_with_claim(self):
        weak = hit("lemah", "Teks lain.", score=0.5)
        result, _, retriever = self.run_b4('{"query": ["klub Ricky", "riwayat Ricky"]}', VERIFY,
                                           {"klub Ricky": [CLUB], "riwayat Ricky": [weak], CLAIM.text: [GROUND]})
        self.assertEqual(retriever.queries, ["klub Ricky", "riwayat Ricky", CLAIM.text])
        self.assertTrue(result.trace["retry"])
        self.assertNotIn("lemah", [p["passage_id"] for p in result.evidence])

    def test_fixed_variant_searches_claim_once_without_planner(self):
        weak = hit("lemah", "Teks lain.", score=0.5)
        llm = ScriptedLLM('{"query": ["klub Ricky"]}', VERIFY)
        retriever = TableRetriever({CLAIM.text: [weak]})
        result = B4Fixed(llm, retriever).predict(CLAIM, 1)
        self.assertEqual(retriever.queries, [CLAIM.text])
        self.assertEqual([step for step, _ in llm.steps], ["pemeriksa fakta"])
        self.assertFalse(result.trace["retry"])

    def test_noretry_variant_keeps_weak_query(self):
        weak = hit("lemah", "Teks lain.", score=0.5)
        llm = ScriptedLLM('{"query": ["klub Ricky", "riwayat Ricky"]}', VERIFY)
        retriever = TableRetriever({"klub Ricky": [CLUB], "riwayat Ricky": [weak], CLAIM.text: [GROUND]})
        result = B4NoRetry(llm, retriever).predict(CLAIM, 1)
        self.assertEqual(retriever.queries, ["klub Ricky", "riwayat Ricky"])
        self.assertFalse(result.trace["retry"])
        self.assertEqual(result.trace["best_scores"][1], 0.5)
        self.assertIn("lemah", [p["passage_id"] for p in result.evidence])

    def test_quote_missing_from_evidence_abstains(self):
        made_up = VERIFY.replace("Stadion Internasional Banten", "Stadion Jakarta")
        result, _, _ = self.run_b4('{"query": ["klub Ricky", "riwayat Ricky"]}', made_up,
                                   {"klub Ricky": [CLUB], "riwayat Ricky": [GROUND]})
        self.assertEqual(result.label, "NOT_ENOUGH_EVIDENCE")
        self.assertIn("nilai_bukti", result.trace["abstain"])

    def test_paraphrased_quote_is_accepted_when_value_is_in_evidence(self):
        paraphrase = VERIFY.replace("Dewa United FC sejak 2023 ... ground: Stadion Internasional Banten", "Markasnya di Banten")
        result, _, _ = self.run_b4('{"query": ["klub Ricky", "riwayat Ricky"]}', paraphrase,
                                   {"klub Ricky": [CLUB], "riwayat Ricky": [GROUND]})
        self.assertEqual(result.label, "REFUTED")

    def test_value_not_in_claim_abstains(self):
        off_topic = VERIFY.replace('"nilai_klaim": "Stadion Madura"', '"nilai_klaim": "Penyerang"')
        result, _, _ = self.run_b4('{"query": ["klub Ricky", "riwayat Ricky"]}', off_topic,
                                   {"klub Ricky": [CLUB], "riwayat Ricky": [GROUND]})
        self.assertEqual(result.label, "NOT_ENOUGH_EVIDENCE")
        self.assertIn("nilai_klaim", result.trace["abstain"])

    def check(self, claim, as_of, quote, value, passages, label="SUPPORTED"):
        data = {"kutipan": quote, "nilai_bukti": value, "nilai_klaim": value, "label": label}
        return B4Lama.check_answer(data, Claim("X-2", claim, as_of), passages, date_rule=True)

    COACH = {**hit("pelatih", "Tim nasional sepak bola Indonesia (Wikidata) - kepala pelatih\n"
                   "Pelatih kepala Tim nasional sepak bola Indonesia adalah Shin Tae-yong sejak 1 Januari 2020 hingga "
                   "6 Januari 2025. Pelatih kepala Tim nasional sepak bola Indonesia adalah Patrick Kluivert sejak "
                   "8 Januari 2025 hingga 16 Oktober 2025. Pelatih kepala Tim nasional sepak bola Indonesia "
                   "adalah John Herdman sejak Januari 2026 [nilai utama]."), "title": "Tim nasional sepak bola Indonesia"}
    ERA = hit("era", "Tim nasional sepak bola Indonesia\n2020–2024: Era Shin Tae-yong. PSSI memperkenalkan Shin Tae-yong sebagai pelatih baru.")
    STY = "Pelatih kepala tim nasional Indonesia adalah Shin Tae-yong"
    STY_QUOTE = ("Pelatih kepala Tim nasional sepak bola Indonesia adalah Shin Tae-yong sejak 1 Januari 2020 "
                 "hingga 6 Januari 2025.")

    def test_ended_fact_does_not_support_claim(self):
        reason = self.check(self.STY, "2026-07-01", self.STY_QUOTE, "Shin Tae-yong", [self.COACH, self.ERA])
        self.assertEqual(reason, "fakta sudah berakhir sebelum as_of")
        # Kutipan dua kalimat sekaligus, keduanya sudah berakhir.
        both = " ".join(self.COACH["text"].split("\n")[1].split(". ")[:2]) + "."
        self.assertIsNotNone(self.check(self.STY, "2026-07-01", both, "Shin Tae-yong", [self.COACH, self.ERA]))
        # Kutipan tidak persis: kalimat dicari lewat nilai_bukti.
        self.assertIsNotNone(self.check(self.STY, "2026-07-01", "Pelatihnya Shin", "Shin Tae-yong", [self.COACH]))
        # Tanggal akhir sama dengan as_of dihitung sudah berakhir.
        self.assertIsNotNone(self.check(self.STY, "2025-01-06", self.STY_QUOTE, "Shin Tae-yong", [self.COACH]))

        verify = json.dumps({"kutipan": self.STY_QUOTE, "bukti": [1], "nilai_bukti": "Shin Tae-yong",
                             "nilai_klaim": "Shin Tae-yong", "label": "SUPPORTED", "alasan": "Sesuai."})
        claim = Claim("X-2", self.STY, "2026-07-01")
        # Pipeline tidak memakai aturan tanggal: label LLM dipakai apa adanya.
        result = B4Lama(ScriptedLLM('{"query": ["pelatih"]}', verify), TableRetriever({"pelatih": [self.COACH]})
                    ).predict(claim, 1)
        self.assertEqual(result.label, "SUPPORTED")
        self.assertNotIn("abstain", result.trace)

    def test_final_llm_receives_every_passage_in_full(self):
        long = hit("panjang", " ".join(f"kata{i}" for i in range(2000)) + " AKHIR.")
        passages = [self.COACH, long, GROUND]
        prompt = B4Lama(ScriptedLLM("", ""), TableRetriever({})).build_messages(CLAIM, passages)[-1]["content"]
        for passage in passages:
            self.assertIn(passage["text"], prompt)

    def test_fact_still_valid_at_as_of_is_kept(self):
        self.assertIsNone(self.check(self.STY, "2024-07-01", self.STY_QUOTE, "Shin Tae-yong", [self.COACH]))
        # Hanya tahun: dianggap berlaku sampai akhir tahun itu.
        club = hit("klub", "Ricky bermain untuk Persib sejak 2023 hingga 2025.")
        self.assertIsNone(self.check("Ricky bermain untuk Persib", "2025-07-01", club["text"], "Persib", [club]))
        self.assertIsNotNone(self.check("Ricky bermain untuk Persib", "2026-01-01", club["text"], "Persib", [club]))

    def test_sentence_without_end_date_is_unchanged(self):
        # Riwayat Shin di potongan yang sama tidak membatalkan Kluivert.
        quote = "Pelatih kepala Tim nasional sepak bola Indonesia adalah Patrick Kluivert sejak 8 Januari 2025"
        self.assertIsNone(self.check("Pelatih kepala tim nasional Indonesia adalah Patrick Kluivert", "2025-07-01",
                                     quote, "Patrick Kluivert", [self.COACH]))
        self.assertIsNone(self.check("Ricky bermain untuk Dewa United FC", "2026-07-01", CLUB["text"],
                                     "Dewa United FC", [CLUB]))
        # Pernah pergi lalu kembali ke klub yang sama.
        back = hit("klub", "Ricky bermain untuk Persib sejak 2019 hingga 2021. Ricky bermain untuk Persib sejak 2024.")
        self.assertIsNone(self.check("Ricky bermain untuk Persib", "2026-07-01", "Ricky bermain untuk Persib",
                                     "Persib", [back]))

    def test_end_date_only_matters_for_present_supported_claims(self):
        self.assertIsNone(self.check("Shin Tae-yong pernah melatih tim nasional Indonesia", "2026-07-01",
                                     self.STY_QUOTE, "Shin Tae-yong", [self.COACH]))
        self.assertIsNone(self.check(self.STY, "2026-07-01", self.STY_QUOTE, "Shin Tae-yong", [self.COACH], "REFUTED"))

    def test_b4_reads_top_three_full_articles_and_keeps_llm_label(self):
        def doc(name, score=1.0):  # skor rendah: tetap masuk, tanpa cari ulang
            return {**hit(f"{name}#f1", f"potongan {name}", score), "doc_id": name}

        reply = json.dumps({"kutipan": "tidak ada", "bukti": [1], "keadaan": "-", "label": "SUPPORTED", "alasan": "Ya."})
        retriever = TableRetriever({"pelatih": [doc("a"), {**doc("a"), "passage_id": "a#f2"}, doc("b"), doc("c")],
                                    self.STY: [doc("d")]})
        llm = ScriptedLLM('{"query": ["pelatih"]}', reply, reply)
        result = B4(llm, retriever, articles={n: f"artikel utuh {n}" for n in "abcd"}
                    ).predict(Claim("X-3", self.STY, "2026-07-01"), 1)
        question = llm.steps[-1][1]
        self.assertEqual(retriever.queries, ["pelatih", self.STY])
        self.assertEqual([e["text"] for e in result.evidence], ["artikel utuh a", "artikel utuh d", "artikel utuh b"])
        for e in result.evidence:
            self.assertIn(e["text"], question)
        self.assertIn(f'Pada tanggal 1 Juli 2026, apakah benar pernyataan ini: "{self.STY}"', question)
        self.assertEqual((result.label, result.trace["check"]), ("SUPPORTED", "kutipan tidak ada di bukti"))

    def test_names_are_matched_to_article_titles(self):
        from pipeline.b4.artikel import fix_names

        titles = ["Shin Tae-yong", "Rizky Ridho", "Yakob Sayuri", "Yance Sayuri", "Tim nasional sepak bola Indonesia"]
        self.assertEqual(fix_names("shintayong pelatih timnas indonesia", titles),
                         "Shin Tae-yong pelatih tim nasional sepak bola indonesia")
        self.assertEqual(fix_names("Rizki Ridho lahir di Surabaya.", titles), "Rizky Ridho lahir di Surabaya.")
        self.assertEqual(fix_names("Yance Sayuri bermain untuk Malut.", titles), "Yance Sayuri bermain untuk Malut.")
        self.assertEqual(fix_names("Patrick Kluivert pelatih.", titles), "Patrick Kluivert pelatih.")

    def test_broken_plan_searches_claim(self):
        result, _, retriever = self.run_b4("bukan JSON", VERIFY, {CLAIM.text: [CLUB, GROUND]})
        self.assertEqual(retriever.queries, [CLAIM.text])
        self.assertFalse(result.trace["plan_ok"])
        self.assertEqual(result.label, "REFUTED")


class FakeAdapterModel:
    """Mencatat apakah adapter dimatikan saat model dipanggil."""

    def __init__(self):
        self.disabled = False

    def disable_adapter(self):
        model = self

        class Off:
            def __enter__(self):
                model.disabled = True

            def __exit__(self, *exc):
                model.disabled = False
        return Off()


class B5Test(unittest.TestCase):
    def test_adapter_only_in_verifier(self):
        from pipeline.b5 import B5, B5Lama, WithAdapter

        llm = ScriptedLLM('{"query": ["klub Ricky", "markas [Q1]"]}', VERIFY, '{"jawaban": "Dewa United FC"}')
        llm.model = FakeAdapterModel()
        used = []
        original = llm.generate
        llm.generate = lambda messages, seed: (used.append(llm.model.disabled), original(messages, seed))[1]
        with unittest.mock.patch.object(WithAdapter, "attach_adapter"):
            stage = B5Lama(llm, TableRetriever({"klub Ricky": [CLUB], "markas Dewa United FC": [GROUND]}))
        result = stage.predict(CLAIM, 1)
        self.assertEqual(used, [True, True, False])  # plan dan bridge tanpa adapter, verify dengan adapter
        self.assertEqual(result.label, "REFUTED")

        used.clear()
        club, ground = ({**p, "doc_id": p["passage_id"]} for p in (CLUB, GROUND))
        with unittest.mock.patch.object(WithAdapter, "attach_adapter"):
            stage = B5(llm, TableRetriever({"klub Ricky": [club], "markas Dewa United FC": [ground]}), articles={})
        result = stage.predict(CLAIM, 1)
        self.assertEqual(used, [True, True, False])
        self.assertEqual([e["passage_id"] for e in result.evidence], ["pemain", "klub"])


if __name__ == "__main__":
    unittest.main()

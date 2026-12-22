"""Test B4 tanpa GPU: LLM dan pencarian tiruan."""

import unittest
import unittest.mock

from pipeline.b4 import B4, B4Fixed, B4NoRetry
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
        return B4(llm, retriever).predict(CLAIM, 1), llm, retriever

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
        from pipeline.b5 import B5

        llm = ScriptedLLM('{"query": ["klub Ricky", "markas [Q1]"]}', VERIFY, '{"jawaban": "Dewa United FC"}')
        llm.model = FakeAdapterModel()
        used = []
        original = llm.generate
        llm.generate = lambda messages, seed: (used.append(llm.model.disabled), original(messages, seed))[1]
        with unittest.mock.patch.object(B5, "attach_adapter"):
            stage = B5(llm, TableRetriever({"klub Ricky": [CLUB], "markas Dewa United FC": [GROUND]}))
        result = stage.predict(CLAIM, 1)
        self.assertEqual(used, [True, True, False])  # plan dan bridge tanpa adapter, verify dengan adapter
        self.assertEqual(result.label, "REFUTED")


if __name__ == "__main__":
    unittest.main()

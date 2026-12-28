# -*- coding: utf-8 -*-
# Copyright 2026 EsseTech by DueEsseTi Srl
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
"""FS-001 §7.3 — recognizer of the law-reference texts (pure function, no ORM).

Every input text is a way of writing a law reference seen in practice, or the
fixture text of the spec.

Contract: ``recognize(text, nature) -> (keys, kind)``
- ``keys``: list of concordance keys ``(old_norm, old_article, old_comma, old_letter)``,
  ``old_norm`` in the code form of the contract (``"DPR633"``, ``"DL331"``, ``"L244"`` …);
- ``kind``: one of ``norm`` (norm written in the text), ``inferred`` (article without a
  norm, norm deduced from the article), ``multiple``, ``already_tu``, ``non_vat``,
  ``no_norm`` (text without any norm: the wizard falls back to the nature default),
  ``empty``.
"""

from __future__ import unicode_literals

import unittest2

from openerp.addons.l10n_it_tu_iva.models.recognizer import CITATION, cites_norm, loose_detail, recognize, rewrite_citations, splits_detail

CASES = [
    # (text, nature, expected keys, expected kind)
    ("art. 8, c. 1, lett. c) D.P.R. 633/1972", "N3.5", [("DPR633", "8", "1", "c")], "norm"),
    ("Art. 8 c. 1 lett. c) DPR 633/72", "N3.5", [("DPR633", "8", "1", "c")], "norm"),
    ("Art. 15 DPR 633/1972", "N1", [("DPR633", "15", "", "")], "norm"),
    ("art.17, comma 5, D.P.R. 633/1972", "N6.2", [("DPR633", "17", "5", "")], "norm"),
    ("Art. 41, DL 331/93", "N3.2", [("DL331", "41", "", "")], "norm"),
    ("Vend.N.I. art.41, comma 1, D.L.331/1993", "N3.2", [("DL331", "41", "1", "")], "norm"),
    ("art.74, comma 7-8, D.P.R. 633/1972", "N6.1", [("DPR633", "74", "7-8", "")], "norm"),
    ("art 17, comma 6, lett. a-ter, D.P.R. 633/1972", "N6.7", [("DPR633", "17", "6", "a-ter")], "norm"),
    (
        "art.17, comma 6, lett. d-bis, d-ter, d-quater, D.P.R. 633/1972",
        "N6.8",
        [("DPR633", "17", "6", "d-bis,d-ter,d-quater")],
        "norm",
    ),
    ("Art. 7ter, DPR 633/1972", "N2.1", [("DPR633", "7-ter", "", "")], "norm"),
    ("Art. 74-sexies del DPR 633/1972", "N7", [("DPR633", "74-sexies", "", "")], "norm"),
    ("Art. 10 c. 1 n. 18) DPR 633/72", "N4", [("DPR633", "10", "1", "n.18")], "norm"),
    ("Art. 1, c. 96-117, L. 244/2007 (regime dei minimi)", "N2.2", [("L244", "1", "96-117", "")], "norm"),
    ("Art. 27, c. 1-2, DL 98/2011", "N2.2", [("DL98", "27", "1-2", "")], "norm"),
    ("Op. fuori campo art.26-bis L.196/97", "N2.2", [("L196", "26-bis", "", "")], "norm"),
    ("Acq. art. 17 comma 2", "", [("DPR633", "17", "2", "")], "inferred"),
    ("Reverse Charge Art.38", "", [("DL331", "38", "", "")], "inferred"),
]


class TestRecognizer(unittest2.TestCase):
    def test_recognized_formats(self):
        """FS-001 par. 7.3: every known format gives its concordance key."""
        for text, nature, keys, kind in CASES:
            if True:
                got_keys, got_kind = recognize(text, nature)
                self.assertEqual([tuple(k) for k in got_keys], keys)
                self.assertEqual(got_kind, kind)

    def test_rc_comma_6_without_letter_takes_letter_from_nature(self):
        """FS-001 par. 7.3 / C231: "art. 17 c. 6" without a letter -> letter from the nature (N6.3 = a, N6.7 = a-ter)."""
        keys, kind = recognize("Art. 17 c.6 DPR 633/1972", "N6.3")
        self.assertEqual([tuple(k) for k in keys], [("DPR633", "17", "6", "a")])
        self.assertEqual(kind, "norm")
        keys, _kind = recognize("Art 17 c. 6 DPR 633/72", "N6.7")
        self.assertEqual([tuple(k) for k in keys], [("DPR633", "17", "6", "a-ter")])

    def test_multiple_artt_8_8bis_9(self):
        """FS-001 par. 7.3 "Riferimento multiplo": "Artt.8-8 bis-9" gives one key per article."""
        keys, kind = recognize("Artt.8-8 bis-9 DPR 633/1972", "N3.1")
        self.assertEqual(kind, "multiple")
        self.assertEqual(
            [tuple(k) for k in keys],
            [("DPR633", "8", "", ""), ("DPR633", "8-bis", "", ""), ("DPR633", "9", "", "")],
        )

    def test_multiple_da_7_a_7_septies(self):
        """FS-001 par. 7.3: "artt. da 7 a 7-septies" is a multiple reference of DPR 633."""
        keys, kind = recognize("non soggette ad IVA ai sensi degli artt. da 7 a 7-septies del DPR 633/72", "N2.1")
        self.assertEqual(kind, "multiple")
        self.assertGreater(len(keys), 1)
        self.assertTrue(all(k[0] == "DPR633" and k[1].startswith("7") for k in keys))

    def test_already_tu(self):
        """FS-001 par. 7.3 "Gi? sul TU": a TU text, even with "ex art. ? DPR" inside, is not re-recognized as DPR."""
        for text in (
            "Art. 5 TU IVA DLgs 10/2026",
            "Art. 45 c. 1 lett. d) D.Lgs. 10/2026 (ex art. 8 c. 1 lett. c) DPR 633/72)",
        ):
            if True:
                keys, kind = recognize(text, "N3.5")
                self.assertEqual(kind, "already_tu")
                self.assertEqual(list(keys), [])

    def test_a_text_on_the_tu_is_left_alone(self):
        """art. 5 TU IVA" is the TU art. 5, not the art. 5 of DPR 633 (TU art. 4): reference, name and note agree on it."""
        for text in (
            "45-Fuori campo art. 5 TU IVA",
            "Escluso art. 17 TU IVA - S",
            "ART71-Vaticano e San Marino art. 50 TU IVA",
            "art. 45 c.1 lett. d TU",
            "Art. 5 T.U. IVA",
            "art. 5 (TU IVA)",
            "TU IVA art. 5",
            "art. 5 del nuovo TU IVA",
            "art. 5 D.Lgs. 10/26",
            "art. 5 del D.Lgs. n. 10/2026",
            "art. 5 decreto legislativo 10/2026",
            "art. 45 TU (ex art. 8 DPR 633/72)",
        ):
            if True:
                self.assertEqual(recognize(text, "N2.2"), ([], "already_tu"))
                self.assertEqual(rewrite_citations(text, lambda match: "REWRITTEN"), (text, 0))
                self.assertFalse(cites_norm(text))
        for text in ("Fuori campo art. 5", "art. 5 DPR 633/72", "Tutela art. 5", "art. 5 L. 110/2026"):
            if True:
                self.assertIn("REWRITTEN", rewrite_citations(text, lambda match: "REWRITTEN")[0])
                self.assertTrue(cites_norm(text))
        self.assertTrue(cites_norm("art. 45 TU e art. 9 DPR 633/72"))

    def test_paragraph_and_letter_after_the_norm(self):
        """The letter changes in the TU (c -> d): left behind the rewritten article it would cite another case."""
        text = "Esente IVA ex art. 8 del DPR n.633/72 co. 1 lett.c (debito)"
        self.assertEqual(recognize(text, "N3.5"), ([("DPR633", "8", "1", "c")], "norm"))
        self.assertEqual(rewrite_citations(text, lambda match: "X"), ("Esente IVA ex X (debito)", 0))
        self.assertEqual(rewrite_citations("art. 74, del DPR n.633/72 co. 7 e 8 (debito)", lambda match: "X"), ("X (debito)", 0))

    def test_a_list_after_the_norm_is_not_cut(self):
        for text, comma in (
            ("art. 8 DPR 633/72 c. 1 lett. a e b", "1"),
            ("art. 8 DPR 633/72 c. 1 lett. a) e b)", "1"),
            ("art. 10 DPR 633/72 c. 1 n. 18", "1"),
            ("art. 8 DPR 633/72 c. 2 e 3", "2"),
            ("artt. 8 e 9 DPR 633/72 c. 1", "1"),
        ):
            if True:
                self.assertTrue(splits_detail(CITATION.search(text), comma))
        for text, comma in (("art. 74 DPR 633/72 co. 7 e 8", "7-8"), ("art. 8 DPR 633/72 c. 1 lett. c (debito)", "1"), ("artt. 8 e 9 DPR 633/72", "")):
            if True:
                self.assertFalse(splits_detail(CITATION.search(text), comma))
        self.assertEqual(rewrite_citations("art. 8 DPR 633/72 lettera di addebito", lambda match: "X")[0], "X lettera di addebito")

    def test_detail_written_before_the_article(self):
        """The letter changes in the TU (a-ter -> c): kept before the rewritten article it would cite another case."""
        for text in (
            "Imp. Escluso lettera a-ter Art.17 (debito)",
            "Inversione contabile ai sensi della lettera a-ter), comma 6, art. 17 DPR 633/72",
            "Inversione contabile, lett. a-ter) art. 17 c. 6 DPR 633/72",
            "Non imponibile lettera c) dell'art. 8 c. 1 DPR 633/72",
            "Non imponibile lett. a) e b) dell'art. 8 DPR 633/72",
            "Esente n. 18) dell'art. 10 DPR 633/72",
            "Esente n. 18 dell’art. 10 DPR 633/72",
            "commi 7 e 8 dell'art. 74 DPR 633/72",
            "sesto comma dell'art. 17 DPR 633/72",
            "lett. a-ter) di cui all'art. 17 DPR 633/72",
            "Operazione esente n. 18 art. 10",
            "Operazione esente n° 18 art. 10",
            "Operazione esente punto 18 art. 10",
            "Operazione esente n. 8-ter art. 10",
            "Reverse charge a-ter art. 17",
            "Inversione contabile lettera a-ter, comma 6° art. 17 DPR 633/72",
            "Non imponibile lettere a, b, c dell'art. 8 DPR 633/72",
            "lettera a-ter) ai sensi dell'art. 17 DPR 633/72",
            "co 6 art. 17 DPR 633/72",
            "<strong>lettera a-ter)</strong> dell'art. 17 DPR 633/72",
            "lettera c) dell'<b>art. 8 DPR 633/72</b>",
            # why: the number of a document looks the same, better a line to check than a wrong text
            "Fattura n. 18, art. 10 DPR 633/72",
        ):
            if True:
                self.assertTrue(loose_detail(CITATION.search(text)))
        for text in (
            "Imponibile Escluso Art.17",
            "Inversione contabile art. 17 c. 6 lett. a-ter) DPR 633/72",
            "Esente IVA ex art. 8 del DPR n.633/72 co. 1 lett.c (debito)",
            "Lettera d'intento, art. 8 c. 1 lett. c) DPR 633/72",
            "Operazione (esente) art. 10 DPR 633/72",
            "0% S art. 7-ter",
            "DPR n. 633/72 art. 17",
            "Reverse charge 22% art. 17",
        ):
            if True:
                self.assertFalse(loose_detail(CITATION.search(text)))

    def test_detail_written_after_the_article(self):
        """The same letter after the article, in a form the citation does not take: "art. 17 co. 6 lett. a-ter)"."""
        for text in (
            "Inv. cont. art. 17 co. 6 lett. a-ter)",
            "Inv. cont. art. 17, sesto comma, lett. a-ter)",
            "Inv. cont. art. 17 (lett. a-ter)",
            "Non imp. art. 8 co. 1 lett. c)",
            "Non imp. art. 8/C",
            "Non imp. art. 8 C",
            "Non imp. art. 74 I c (credito)",
            "Non imp. art. 8 (c)",
            "Non imp. art. 8 lett. a) e b)",
            "Non imp. art. 8 e 9",
            "Acquisti art. 74 c. 7 e 8 - 22%",
            "Acquisti art. 74 c. 7/8 rottami",
            "Ces. immob. art. 17 c. 6 lett a)-bis",
            "Esente art. 10 n° 18",
            "Esente art. 10 n. da 1) a 9)",
            "Esente art. 10 N4",
            "Esente art. 10 D.P.R.633",
            "art. 17 DPR 633/72, sesto comma, lett. a-ter)",
            "art. 10 DPR 633/72 punto 18",
            "ai sensi dell'art. 17, comma 2 del DPR 26/10/1972 n. 633",
        ):
            if True:
                self.assertTrue(loose_detail(CITATION.search(text)))
        for text in ("Esente nr. 18 art. 10", "Escluso num. 3 art. 15"):
            if True:
                self.assertTrue(loose_detail(CITATION.search(text)))

    def test_nature_rate_and_side_are_not_a_detail(self):
        for text in (
            "[N1] Escluse ex art. 15",
            "N2.1 art. 7-ter",
            "N3.2 Art. 41 DL 331/93",
            "N4 Esente art. 10",
            "Non imp. art. 8 N3.1",
            "Escluso art. 15 [N1]",
            "Non imp. (V) art. 8",
            "Reverse charge art. 17 c. 6 22% (A)",
            "Escluso art. 15, 22%",
            "Art. 17 C. 2 (Iva 22) RC servizi",
            "Operazione non imponibile art. 8, c. 1, lett. c) D.P.R. 633/1972 - lettera d'intento n. 123",
            "Fuori campo art. 26 DPR 633/72 (variazione senza IVA)",
        ):
            if True:
                self.assertFalse(loose_detail(CITATION.search(text)))

    def test_detail_of_the_previous_citation(self):
        """The letter belongs to art. 8, art. 9 is still rewritten."""
        first, second = CITATION.finditer("Non imp. art. 8 c. 1 lett. a), art. 9 DPR 633/72")
        self.assertFalse(loose_detail(first))
        self.assertFalse(loose_detail(second))

    def test_enasarco_is_ignored(self):
        """FS-001 par. 7.3 "Non IVA": Enasarco is not a VAT reference and gives no key."""
        keys, kind = recognize("Contributo Enasarco", "")
        self.assertEqual(kind, "non_vat")
        self.assertEqual(list(keys), [])

    def test_fuori_campo_iva_has_no_norm(self):
        """FS-001 AC-03: "Fuori campo IVA" has no norm, the wizard will use the nature default."""
        for text, nature in (("Fuori campo IVA", "N2.1"), ("Operazione fuori campo IVA", "N2.2")):
            if True:
                keys, kind = recognize(text, nature)
                self.assertEqual(kind, "no_norm")
                self.assertEqual(list(keys), [])

    def test_empty_text(self):
        """FS-001 par. 7.3 "testo vuoto": empty or missing text gives no key."""
        for text in ("", "   ", False, None):
            if True:
                keys, kind = recognize(text, "N4")
                self.assertEqual(kind, "empty")
                self.assertEqual(list(keys), [])

    def test_handwritten_forms(self):
        """The references users write by hand: abbreviated, with the paragraph before its sign or a bar before the letter."""
        for text, nature, key in (
            ('N3.5 art 8 1c lett c DPR 633/72', 'N3.5', ('DPR633', '8', '1', 'c')),
            ('N3.1 NI art 8 c1 lett A', 'N3.1', ('DPR633', '8', '1', 'a')),
            ('Non imponibile Art.8 C1/lett A DPR 633/72 (debito extr)', 'N3.1', ('DPR633', '8', '1', 'a')),
            ('N4 esente Art 10 ', 'N4', ('DPR633', '10', '', '')),
            ('N6.1 art 74 c7', 'N6.1', ('DPR633', '74', '7', '')),
            ('N3 art 41 DL 331/93', 'N3.2', ('DL331', '41', '', '')),
            ('N2.1 ART 7 ter 633/72', 'N2.1', ('DPR633', '7-ter', '', '')),
        ):
            self.assertEqual(recognize(text, nature)[0], [key], text)

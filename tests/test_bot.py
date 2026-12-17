"""Offline tests (no network): run `python3 -m pytest tests -q` or
`python3 -m unittest discover -s tests -v` inside WSL."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pemilu2024_bot import archive as archmod
from pemilu2024_bot import export as expmod
from pemilu2024_bot import infocand
from pemilu2024_bot import sirekap


class TestPaths(unittest.TestCase):
    def test_segments(self):
        self.assertEqual(sirekap.segments("1101010001"),
                         ["11", "1101", "110101", "1101010001"])
        self.assertEqual(sirekap.segments("11"), ["11"])

    def test_wilayah_urls(self):
        self.assertTrue(sirekap.wilayah_children_url("ppwp", "")
                        .endswith("/wilayah/pemilu/ppwp/0.json"))
        self.assertTrue(sirekap.wilayah_children_url("ppwp", "11")
                        .endswith("/wilayah/pemilu/ppwp/11.json"))
        self.assertTrue(
            sirekap.wilayah_children_url("ppwp", "1101010001")
            .endswith("/wilayah/pemilu/ppwp/11/1101/110101/1101010001.json"))

    def test_hhcw_tps_url(self):
        self.assertTrue(sirekap.hhcw_url("ppwp", "1101010001001")
                        .endswith("/pemilu/hhcw/ppwp/11/1101/110101/"
                                  "1101010001/1101010001001.json"))

    def test_image_urls_in(self):
        obj = {"chart": {"1": 5},
               "images": ["https://x/a.jpg", "https://x/b.png"],
               "lainnya": "https://x/c.pdf"}
        self.assertEqual(sirekap.image_urls_in(obj),
                         ["https://x/a.jpg", "https://x/b.png",
                          "https://x/c.pdf"])


class TestExport(unittest.TestCase):
    def _fixture(self, root):
        d = os.path.join(root, "hhcw", "ppwp", "tps")
        os.makedirs(d)
        sample = {
            "chart": {"100025": 10, "100026": 20},
            "administrasi": {"suara_sah": 30, "suara_total": 31},
            "psu": 0, "status_suara": 1,
            "images": ["https://x/a.jpg"],
        }
        with open(os.path.join(d, "1101010001001.json"), "w") as f:
            json.dump(sample, f)
        w = os.path.join(root, "wilayah", "ppwp")
        os.makedirs(w)
        with open(os.path.join(w, "_index.json"), "w") as f:
            json.dump([{"kode": "11", "nama": "ACEH"},
                       {"kode": "1101", "nama": "KAB. SIMEULUE"}], f)

    def test_collect_and_csv_xml(self):
        with tempfile.TemporaryDirectory() as td:
            raw = os.path.join(td, "raw")
            self._fixture(raw)
            rows = expmod.collect_rows(raw)
            self.assertEqual(len(rows), 1)
            r = rows[0]
            self.assertEqual(r["chart_100025"], 10)
            self.assertEqual(r["adm_suara_sah"], 30)
            self.assertEqual(r["nama_provinsi"], "ACEH")
            out = os.path.join(td, "out")
            expmod.write_csv(rows, os.path.join(out, "a.csv"))
            expmod.write_xml(rows, os.path.join(out, "a.xml"))
            expmod.write_jsonl(expmod.to_long(rows), os.path.join(out, "a.jsonl"))
            self.assertIn("chart_100026", open(os.path.join(out, "a.csv")).read())
            self.assertIn("<chart_100025>10</chart_100025>",
                          open(os.path.join(out, "a.xml")).read())
            long_lines = open(os.path.join(out, "a.jsonl")).read().strip().splitlines()
            self.assertEqual(len(long_lines), 2)


class TestArchive(unittest.TestCase):
    def test_mirror_dest(self):
        self.assertEqual(
            archmod.mirror_dest("/raw", "https://sirekap-obj-data.kpu.go.id/"
                                "pemilu/hhcw/ppwp.json"),
            "/raw/hhcw/ppwp/nasional/nasional.json")
        self.assertTrue(archmod.mirror_dest(
            "/raw", "https://sirekap-obj-data.kpu.go.id/pemilu/hhcw/ppwp/"
                    "11/1105/110501/1105012015/1105012015001.json")
            .endswith("/raw/hhcw/ppwp/tps/1105012015001.json"))
        self.assertTrue(archmod.mirror_dest(
            "/raw", "https://sirekap-obj-data.kpu.go.id/wilayah/pemilu/"
                    "pdpr/11/1101.json")
            .endswith("/raw/wilayah/pdpr/11/1101.json"))

    def test_mirror_image(self):
        dest = archmod.mirror_dest(
            "/raw", "https://sirekap-obj-formc.kpu.go.id/e7c4/pemilu/ppwp/"
                    "11/05/06/20/01/1105062001001-20240217-181422--abc.jpg")
        self.assertTrue(dest.endswith(
            "/raw/images/ppwp/1105062001001/"
            "1105062001001-20240217-181422--abc.jpg"), dest)

    def test_latest_per_url(self):
        rows = [{"original": "u", "timestamp": "20240201"},
                {"original": "u", "timestamp": "20240301"},
                {"original": "v", "timestamp": "20240202"}]
        self.assertEqual(archmod.latest_per_url(rows),
                         {"u": "20240301", "v": "20240202"})


class TestCaleg(unittest.TestCase):
    def test_parse_caleg_rows(self):
        html = ("<img src=\"../berkas-sipol/parpol/profil/gambar_parpol/x.png\" width=\"30\">"
                "Partai Kebangkitan Bangsa")
        row = ["<center><i>Dapil</i><br>ACEH I</center>",
               "<center><i>nomor urut</i><br><b><font size=\"3\">1</font></b></center>",
               "<center><img src=\"https://infopemilu.kpu.go.id/berkas-calon/dprri/1171042112670001.jpeg\" width=\"75\"></center>",
               "H. IRMAWAN, S.Sos., M.M.", "LAKI - LAKI", "KOTA BANDA ACEH", ""]
        obj = {"data": [[html, *row]]}
        out = infocand.parse_caleg_rows(obj)
        self.assertEqual(len(out), 1)
        r = out[0]
        self.assertEqual(r["nama"], "H. IRMAWAN, S.Sos., M.M.")
        self.assertEqual(r["jenis_kelamin"], "LAKI - LAKI")
        self.assertEqual(r["alamat"], "KOTA BANDA ACEH")
        self.assertEqual(r["dapil"], "ACEH I")
        self.assertEqual(r["nomor_urut"], "1")
        self.assertTrue(r["foto"].endswith("1171042112670001.jpeg"))
        self.assertIn("Partai Kebangkitan Bangsa", r["partai"])

    def test_caleg_keys(self):
        self.assertEqual(set(infocand.CALEG), {"dpr", "dprd_prov", "dprd_kabko", "dpd"})


if __name__ == "__main__":
    unittest.main()

from pathlib import Path
import unittest
import pandas as pd

from src.deteksi_lonjakan import (
    deteksi_anomali_multivariat,
    deteksi_lonjakan_ambang,
    jalankan_analisis_lengkap,
)
from src.pola_antarmuka import (
    rekap_bandwidth_per_gedung,
    terjemahkan_kode_interface,
    terjemahkan_tabel_antarmuka,
)
from src.rekap_bandwidth import muat_log_trafik, rekap_per_subnet

AKAR_REPO = Path(__file__).resolve().parents[1]
JALUR_SAMPEL = AKAR_REPO / "data" / "log_trafik_lab.csv"


class TestNetwatchMikrotik(unittest.TestCase):
    def test_muat_log_trafik_dan_estimasi_volume(self) -> None:
        df = muat_log_trafik(JALUR_SAMPEL, interval_menit=15)
        self.assertEqual(len(df), 72)
        self.assertIn("total_kbps", df.columns)
        self.assertIn("estimasi_volume_mb", df.columns)
        baris_awal = df.iloc[0]
        ekspektasi_mb = round((baris_awal["total_kbps"] * 15 * 60) / 8000.0, 2)
        self.assertAlmostEqual(baris_awal["estimasi_volume_mb"], ekspektasi_mb)

    def test_penerjemahan_pola_kode_antarmuka(self) -> None:
        info_vlan = terjemahkan_kode_interface("VLAN10_lab_jarkom")
        self.assertEqual(info_vlan["nomor_vlan"], 10)
        self.assertEqual(info_vlan["kelompok_gedung"], "Gedung Lab Komputer (Jarkom)")
        self.assertEqual(info_vlan["peran_jaringan"], "Subnet Praktikum")

        info_wan = terjemahkan_kode_interface("ether1-wan-isp")
        self.assertEqual(info_wan["jenis_port"], "Ethernet")
        self.assertEqual(info_wan["kelompok_gedung"], "Gerbang Internet Kampus")

        info_wlan = terjemahkan_kode_interface("wlan1-perpus-lt2")
        self.assertEqual(info_wlan["kelompok_gedung"], "Gedung Perpustakaan Lantai 2")

        info_asing = terjemahkan_kode_interface("bridge99-uji")
        self.assertEqual(info_asing["kelompok_gedung"], "Zona Jaringan Tidak Terpetakan")

    def test_rekap_per_subnet_dan_gedung(self) -> None:
        df = terjemahkan_tabel_antarmuka(muat_log_trafik(JALUR_SAMPEL))
        tabel_subnet = rekap_per_subnet(df)
        tabel_gedung = rekap_bandwidth_per_gedung(df)

        self.assertEqual(len(tabel_subnet), 6)
        self.assertEqual(len(tabel_gedung), 6)
        self.assertEqual(
            tabel_gedung.iloc[0]["kelompok_gedung"],
            "Gerbang Internet Kampus",
        )

    def test_deteksi_lonjakan_menangkap_kejadian_padat(self) -> None:
        hasil = jalankan_analisis_lengkap(JALUR_SAMPEL)
        lonjakan = hasil["daftar_lonjakan"]
        self.assertEqual(len(lonjakan), 6)

        antarmuka_terdampak = set(lonjakan["kode_interface"].tolist())
        self.assertIn("vlan10-lab-jarkom", antarmuka_terdampak)
        self.assertIn("wlan1-perpus-lt2", antarmuka_terdampak)
        self.assertIn("vlan20-lab-rpl", antarmuka_terdampak)

    def test_deteksi_multivariat_menghasilkan_skor_valid(self) -> None:
        df = terjemahkan_tabel_antarmuka(muat_log_trafik(JALUR_SAMPEL))
        df_uji = deteksi_anomali_multivariat(deteksi_lonjakan_ambang(df), kontaminasi=0.06)
        self.assertIn("skor_anomali", df_uji.columns)
        self.assertIn("anomali_multivariat", df_uji.columns)
        self.assertTrue(df_uji["anomali_multivariat"].any())
        self.assertIn(
            df_uji["metode_deteksi"].iloc[0],
            {"isolation_forest", "robust_mad_fallback"},
        )

    def test_validasi_kolom_kurang_melempar_galat(self) -> None:
        df_rusak = pd.DataFrame({"waktu": ["2026-11-18 08:00:00"]})
        with self.assertRaises(KeyError):
            terjemahkan_tabel_antarmuka(df_rusak)


if __name__ == "__main__":
    unittest.main()

"""Sistem Pakar Diagnosis Kerusakan Printer Berbasis Web (Forward Chaining).

Aplikasi Streamlit untuk mendiagnosis kemungkinan kerusakan printer dari gejala
yang dipilih pengguna. Penalaran memakai Forward Chaining: gejala menjadi fakta
awal, aturan IF-THEN diperiksa berulang kali, dan aturan yang seluruh
premisnya terpenuhi diaktifkan sampai tidak ada fakta baru yang dapat diturunkan.

Struktur berkas ini:
    1. Basis pengetahuan  : GEJALA, FAKTA_ANTARA, KERUSAKAN, ATURAN
    2. Mesin inferensi    : forward_chain() dan fungsi pendukungnya
    3. Skenario pengujian : SKENARIO
    4. Antarmuka          : CSS, komponen tampilan, dan satu fungsi per halaman

Hasil diagnosis hanya indikasi awal, bukan pengganti pemeriksaan teknisi.
"""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from typing import Iterable

import pandas as pd
import streamlit as st

APP_TITLE = "Sistem Pakar Diagnosis Kerusakan Printer"
DISCLAIMER = (
    "Hasil diagnosis adalah indikasi awal berdasarkan aturan prototipe, bukan "
    "pengganti pemeriksaan oleh teknisi. Jika masalah berlanjut atau ada risiko "
    "keselamatan (bau terbakar, percikan, kabel rusak), hentikan penggunaan dan "
    "hubungi teknisi."
)


# =============================================================================
# 1. BASIS PENGETAHUAN
# =============================================================================
@dataclass(frozen=True)
class Symptom:
    """Fakta awal yang dapat dipilih pengguna."""

    code: str
    name: str
    category: str


@dataclass(frozen=True)
class Damage:
    """Kesimpulan akhir (jenis kemungkinan kerusakan)."""

    code: str
    name: str
    icon: str
    description: str
    advice: tuple[str, ...]


@dataclass(frozen=True)
class Rule:
    """Aturan produksi: JIKA semua premis terpenuhi MAKA kesimpulan."""

    id: str
    premises: tuple[str, ...]
    conclusion: str
    note: str


# 12 gejala (fakta awal), dikelompokkan agar form mudah diisi.
GEJALA: dict[str, Symptom] = {
    s.code: s
    for s in (
        Symptom("G01", "Printer tidak menyala", "Daya dan koneksi"),
        Symptom("G04", "Printer tidak terdeteksi komputer", "Daya dan koneksi"),
        Symptom("G12", "Dokumen tertahan di antrean cetak", "Daya dan koneksi"),
        Symptom("G02", "Kertas tersangkut", "Kertas"),
        Symptom("G07", "Printer menarik kertas lebih dari satu", "Kertas"),
        Symptom("G11", "Printer tidak menarik kertas", "Kertas"),
        Symptom("G03", "Hasil cetak bergaris", "Hasil cetak"),
        Symptom("G05", "Hasil cetak kosong", "Hasil cetak"),
        Symptom("G08", "Hasil cetak buram", "Hasil cetak"),
        Symptom("G09", "Tinta tidak keluar", "Tinta"),
        Symptom("G06", "Lampu indikator berkedip", "Indikator dan pesan"),
        Symptom("G10", "Printer mengeluarkan pesan error", "Indikator dan pesan"),
    )
}
KATEGORI_GEJALA = [
    "Daya dan koneksi",
    "Kertas",
    "Hasil cetak",
    "Tinta",
    "Indikator dan pesan",
]

# Fakta antara: bukan gejala dan bukan kesimpulan akhir, diturunkan oleh aturan
# lalu dipakai aturan lain. Inilah yang membuat inferensi berjalan beberapa iterasi.
FAKTA_ANTARA: dict[str, str] = {
    "H1": "Komputer tidak dapat berkomunikasi dengan printer",
}

# 5 jenis kemungkinan kerusakan (kesimpulan akhir).
KERUSAKAN: dict[str, Damage] = {
    d.code: d
    for d in (
        Damage(
            "K1",
            "Kemungkinan masalah catu daya",
            "🔌",
            "Printer tidak mendapat daya yang cukup: kabel daya, stopkontak, "
            "adaptor, atau tombol power.",
            (
                "Pastikan kabel daya terpasang kuat di printer dan stopkontak.",
                "Coba stopkontak atau kabel daya lain yang diketahui berfungsi.",
                "Jika printer memakai adaptor terpisah, periksa konektornya.",
                "Tekan tombol power sedikit lebih lama, lalu tunggu printer bersiap.",
                "Jika tetap mati, hentikan percobaan dan serahkan ke teknisi. "
                "Jangan membongkar printer sendiri.",
            ),
        ),
        Damage(
            "K2",
            "Kemungkinan masalah jalur kertas atau roller",
            "📄",
            "Kertas tidak bergerak normal di jalur kertas: tersangkut, tertarik "
            "ganda, atau tidak tertarik karena roller.",
            (
                "Matikan printer, lalu keluarkan kertas tersangkut perlahan searah "
                "jalur kertas. Jangan menarik paksa.",
                "Periksa sisa sobekan kertas atau benda asing di jalur kertas.",
                "Gunakan kertas kering, tidak melengkung, dan jangan mengisi tray "
                "terlalu penuh. Kipas-kipas tumpukan kertas sebelum dimasukkan.",
                "Bersihkan roller penarik sesuai panduan printer Anda.",
                "Jika berulang, minta teknisi memeriksa roller dan sensor kertas.",
            ),
        ),
        Damage(
            "K3",
            "Kemungkinan kepala cetak tersumbat",
            "🖨️",
            "Nozzle pada kepala cetak tersumbat sebagian sehingga hasil cetak "
            "bergaris atau buram.",
            (
                "Jalankan fitur nozzle check dan head cleaning dari driver atau "
                "menu printer.",
                "Ulangi pembersihan seperlunya. Terlalu sering akan memboroskan tinta.",
                "Cetak halaman uji untuk melihat apakah garis atau buram berkurang.",
                "Jika tidak membaik, minta teknisi memeriksa kepala cetak.",
            ),
        ),
        Damage(
            "K4",
            "Kemungkinan masalah cartridge atau tinta",
            "💧",
            "Tinta habis, cartridge tidak terpasang sempurna, atau kontak "
            "cartridge bermasalah.",
            (
                "Periksa level tinta atau toner pada driver atau panel printer.",
                "Keluarkan lalu pasang ulang cartridge sampai terkunci.",
                "Bersihkan kontak cartridge dengan kain lembut yang kering "
                "sesuai panduan printer.",
                "Ganti cartridge dengan tipe yang sesuai jika sudah habis.",
            ),
        ),
        Damage(
            "K5",
            "Kemungkinan masalah koneksi atau driver",
            "🔗",
            "Komputer tidak dapat mengirim data ke printer karena kabel, jaringan, "
            "driver, atau antrean cetak.",
            (
                "Periksa kabel USB atau koneksi jaringan atau Wi-Fi printer.",
                "Restart printer dan komputer.",
                "Hapus dokumen yang menumpuk di antrean cetak, lalu coba cetak lagi.",
                "Pasang ulang driver printer dari situs resmi produsen.",
                "Pastikan printer yang benar dipilih sebagai printer utama.",
            ),
        ),
    )
}

# 10 aturan produksi. Urutan aturan memengaruhi urutan tampilan, bukan hasil.
ATURAN: tuple[Rule, ...] = (
    Rule("R01", ("G01",), "K1", "Printer yang sama sekali tidak menyala mengarah ke daya"),
    Rule("R02", ("G02", "G06"), "K2", "Kertas tersangkut disertai lampu berkedip"),
    Rule("R03", ("G07",), "K2", "Kertas tertarik ganda mengarah ke roller atau kertas"),
    Rule("R04", ("G11", "G10"), "K2", "Kertas tidak tertarik disertai pesan error"),
    Rule("R05", ("G03", "G08"), "K3", "Cetak bergaris dan buram mengarah ke kepala cetak"),
    Rule("R06", ("G03", "G09"), "K3", "Cetak bergaris dan tinta tidak keluar sebagian"),
    Rule("R07", ("G05", "G09"), "K4", "Cetak kosong dan tinta tidak keluar mengarah ke tinta"),
    Rule("R08", ("G06", "G09"), "K4", "Lampu berkedip dan tinta tidak keluar"),
    Rule("R09", ("G04", "G12"), "H1", "Tidak terdeteksi dan antrean tertahan (fakta antara)"),
    Rule("R10", ("H1",), "K5", "Komunikasi komputer dan printer bermasalah"),
)

RULE_BY_ID = {r.id: r for r in ATURAN}


def validate_knowledge_base() -> None:
    """Pastikan basis pengetahuan konsisten dan memenuhi ukuran minimal."""
    known = set(GEJALA) | set(FAKTA_ANTARA) | set(KERUSAKAN)
    assert len(GEJALA) >= 10, "Minimal 10 gejala"
    assert len(ATURAN) >= 10, "Minimal 10 aturan"
    assert len(KERUSAKAN) >= 5, "Minimal 5 jenis kerusakan"
    assert len({r.id for r in ATURAN}) == len(ATURAN), "ID aturan harus unik"
    for rule in ATURAN:
        assert rule.conclusion in FAKTA_ANTARA or rule.conclusion in KERUSAKAN, rule.id
        assert all(p in known for p in rule.premises), f"Premis tidak dikenal di {rule.id}"
        assert rule.conclusion not in rule.premises, f"{rule.id} merujuk dirinya sendiri"
    for sym in GEJALA.values():
        assert sym.category in KATEGORI_GEJALA, sym.code


validate_knowledge_base()


def fact_label(code: str) -> str:
    """Nama yang mudah dibaca untuk sebuah fakta."""
    if code in GEJALA:
        return f"{code} - {GEJALA[code].name}"
    if code in FAKTA_ANTARA:
        return f"{code} - {FAKTA_ANTARA[code]}"
    if code in KERUSAKAN:
        return f"{code} - {KERUSAKAN[code].name}"
    return code


def rule_text(rule: Rule) -> str:
    """Bentuk teks aturan: JIKA G04 DAN G12 MAKA H1."""
    return f"JIKA {' DAN '.join(rule.premises)} MAKA {rule.conclusion}"


# =============================================================================
# 2. MESIN INFERENSI: FORWARD CHAINING
# =============================================================================
@dataclass
class RuleCheck:
    """Hasil pemeriksaan satu aturan pada satu iterasi."""

    rule: Rule
    satisfied: bool
    missing: tuple[str, ...]


@dataclass
class Iteration:
    """Satu putaran pemeriksaan seluruh aturan yang belum aktif."""

    number: int
    checks: list[RuleCheck]
    fired: list[Rule]
    new_facts: list[str]


@dataclass
class Conclusion:
    """Satu kemungkinan kerusakan beserta dukungannya."""

    code: str
    support_rules: list[Rule]
    matched_symptoms: list[str]

    @property
    def score(self) -> tuple[int, int]:
        """Urutan peringkat: jumlah aturan pendukung, lalu jumlah premis."""
        return (len(self.support_rules), sum(len(r.premises) for r in self.support_rules))


@dataclass
class InferenceResult:
    initial_facts: list[str]
    final_facts: list[str]
    iterations: list[Iteration]
    fired_rules: list[Rule]
    conclusions: list[Conclusion] = field(default_factory=list)

    @property
    def derived_facts(self) -> list[str]:
        return [f for f in self.final_facts if f not in self.initial_facts]

    @property
    def top_conclusions(self) -> list[Conclusion]:
        """Kemungkinan dengan dukungan tertinggi (bisa lebih dari satu jika setara)."""
        if not self.conclusions:
            return []
        best = self.conclusions[0].score
        return [c for c in self.conclusions if c.score == best]


def _supporting_rules(code: str, fired_by_conclusion: dict[str, list[Rule]], seen: set[str]) -> list[Rule]:
    """Kumpulkan aturan aktif yang mengarah ke sebuah kesimpulan, termasuk rantai
    aturan yang menurunkan fakta antara yang dipakainya."""
    found: list[Rule] = []
    for rule in fired_by_conclusion.get(code, []):
        if rule.id in seen:
            continue
        seen.add(rule.id)
        found.append(rule)
        for premise in rule.premises:
            if premise in FAKTA_ANTARA:
                found.extend(_supporting_rules(premise, fired_by_conclusion, seen))
    return sorted(found, key=lambda r: r.id)


def forward_chain(selected_symptoms: Iterable[str]) -> InferenceResult:
    """Jalankan Forward Chaining dari gejala terpilih.

    Algoritma:
        1. Fakta awal = gejala terpilih.
        2. Pada setiap iterasi, periksa semua aturan yang belum aktif terhadap
           fakta yang ada di awal iterasi. Aturan aktif jika seluruh premisnya
           ada di fakta.
        3. Kesimpulan aturan yang aktif ditambahkan sebagai fakta baru di akhir
           iterasi, sehingga dapat dipakai aturan lain pada iterasi berikutnya.
        4. Berhenti jika satu iterasi penuh tidak mengaktifkan aturan apa pun.
    """
    initial = [code for code in GEJALA if code in set(selected_symptoms)]
    facts: set[str] = set(initial)
    fired_ids: set[str] = set()
    fired_rules: list[Rule] = []
    iterations: list[Iteration] = []

    number = 0
    while True:
        number += 1
        snapshot = set(facts)  # fakta di awal iterasi
        checks: list[RuleCheck] = []
        fired_now: list[Rule] = []
        for rule in ATURAN:
            if rule.id in fired_ids:
                continue
            missing = tuple(p for p in rule.premises if p not in snapshot)
            satisfied = not missing
            checks.append(RuleCheck(rule, satisfied, missing))
            if satisfied:
                fired_now.append(rule)

        new_facts: list[str] = []
        for rule in fired_now:
            fired_ids.add(rule.id)
            fired_rules.append(rule)
            if rule.conclusion not in facts:
                facts.add(rule.conclusion)
                new_facts.append(rule.conclusion)

        iterations.append(Iteration(number, checks, fired_now, new_facts))
        if not fired_now:  # tidak ada aturan baru yang aktif: inferensi selesai
            break

    fired_by_conclusion: dict[str, list[Rule]] = {}
    for rule in fired_rules:
        fired_by_conclusion.setdefault(rule.conclusion, []).append(rule)

    conclusions: list[Conclusion] = []
    for code in KERUSAKAN:
        if code in facts:
            support = _supporting_rules(code, fired_by_conclusion, set())
            used = {p for r in support for p in r.premises if p in GEJALA}
            matched = [g for g in GEJALA if g in used]
            conclusions.append(Conclusion(code, support, matched))
    order = {code: i for i, code in enumerate(KERUSAKAN)}
    conclusions.sort(key=lambda c: (-c.score[0], -c.score[1], order[c.code]))

    ordered_facts = [f for f in list(GEJALA) + list(FAKTA_ANTARA) + list(KERUSAKAN) if f in facts]
    return InferenceResult(initial, ordered_facts, iterations, fired_rules, conclusions)


# =============================================================================
# 3. SKENARIO PENGUJIAN (hasil yang diharapkan ditulis manual dari aturan)
# =============================================================================
@dataclass(frozen=True)
class Scenario:
    id: str
    name: str
    symptoms: tuple[str, ...]
    expected_conclusions: tuple[str, ...]
    expected_rules: tuple[str, ...]
    expected_primary: tuple[str, ...]
    reason: str


SKENARIO: tuple[Scenario, ...] = (
    Scenario("S1", "Printer mati total", ("G01",), ("K1",), ("R01",), ("K1",),
             "G01 memenuhi R01, sehingga K1."),
    Scenario("S2", "Kertas macet dan lampu berkedip", ("G02", "G06"), ("K2",), ("R02",), ("K2",),
             "G02 dan G06 memenuhi R02, sehingga K2. R08 tidak aktif karena G09 tidak dipilih."),
    Scenario("S3", "Printer menarik kertas ganda", ("G07",), ("K2",), ("R03",), ("K2",),
             "G07 memenuhi R03, sehingga K2."),
    Scenario("S4", "Hasil cetak bergaris dan buram", ("G03", "G08"), ("K3",), ("R05",), ("K3",),
             "G03 dan G08 memenuhi R05, sehingga K3. R06 tidak aktif karena G09 tidak dipilih."),
    Scenario("S5", "Hasil cetak kosong dan tinta tidak keluar", ("G05", "G09"), ("K4",), ("R07",), ("K4",),
             "G05 dan G09 memenuhi R07, sehingga K4."),
    Scenario("S6", "Tidak terdeteksi dan antrean tertahan (berantai)", ("G04", "G12"), ("K5",),
             ("R09", "R10"), ("K5",),
             "Iterasi 1: R09 aktif dan menurunkan H1. Iterasi 2: R10 memakai H1, sehingga K5."),
    Scenario("S7", "Gejala tunggal tanpa aturan cocok", ("G09",), (), (), (),
             "G09 sendirian tidak memenuhi R06, R07, atau R08, sehingga belum ada kesimpulan."),
    Scenario("S8", "Gejala campuran dua kemungkinan", ("G03", "G05", "G08", "G09"), ("K3", "K4"),
             ("R05", "R06", "R07"), ("K3",),
             "R05 dan R06 mendukung K3 (dua aturan), R07 mendukung K4 (satu aturan), "
             "sehingga K3 menjadi kemungkinan utama."),
)


def run_scenario(scenario: Scenario) -> dict:
    """Jalankan satu skenario dan bandingkan dengan hasil yang diharapkan."""
    result = forward_chain(scenario.symptoms)
    actual_conclusions = tuple(sorted(c.code for c in result.conclusions))
    actual_rules = tuple(sorted(r.id for r in result.fired_rules))
    actual_primary = tuple(sorted(c.code for c in result.top_conclusions))
    ok = (
        actual_conclusions == tuple(sorted(scenario.expected_conclusions))
        and actual_rules == tuple(sorted(scenario.expected_rules))
        and actual_primary == tuple(sorted(scenario.expected_primary))
    )
    return {
        "scenario": scenario,
        "result": result,
        "ok": ok,
        "actual_conclusions": actual_conclusions,
        "actual_rules": actual_rules,
        "actual_primary": actual_primary,
    }


# =============================================================================
# 4. ANTARMUKA
# =============================================================================
CSS = """
<style>
:root {
  --navy: #12304f; --navy-2: #1d4a73; --teal: #0e9aa7; --teal-soft: #e3f4f6;
  --amber: #f2a33a; --amber-soft: #fff4e0; --green: #1f9d6b; --green-soft: #e4f6ee;
  --red: #c8454f; --red-soft: #fdeaec; --ink: #172433; --muted: #5d6b7b;
  --line: #dde5ee; --card: #ffffff; --bg: #f4f7fb;
}
.stApp { background: var(--bg); }
.block-container { padding-top: 3.6rem; padding-bottom: 3rem; max-width: 1180px; }
h1, h2, h3, h4 { color: var(--navy); letter-spacing: -0.01em; }
section[data-testid="stSidebar"] { background: linear-gradient(180deg, #0f2a45 0%, #17406a 100%); }
section[data-testid="stSidebar"] * { color: #e9f1f9; }
section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,0.18); }
.brand { display: flex; gap: .7rem; align-items: center; padding: .4rem 0 .2rem 0; }
.brand-icon { font-size: 1.9rem; background: rgba(255,255,255,.12); border-radius: 12px;
  width: 2.8rem; height: 2.8rem; display: flex; align-items: center; justify-content: center; }
.brand-title { font-weight: 700; font-size: 1.02rem; line-height: 1.15; }
.brand-sub { font-size: .78rem; opacity: .8; }
.hero { background: linear-gradient(120deg, var(--navy) 0%, var(--navy-2) 55%, var(--teal) 100%);
  border-radius: 20px; padding: 2rem 2.2rem; color: #fff; margin-bottom: 1.2rem;
  box-shadow: 0 10px 28px rgba(18,48,79,.22); }
.hero h1 { color: #fff; font-size: 2rem; margin: .4rem 0 .5rem 0; line-height: 1.2; }
.hero p { color: #e1edf7; font-size: 1.02rem; margin: 0; max-width: 46rem; line-height: 1.55; }
.hero-badge { display: inline-block; background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.3);
  padding: .22rem .7rem; border-radius: 999px; font-size: .8rem; letter-spacing: .02em; }
.page-head { margin-bottom: 1rem; }
.page-head h1 { font-size: 1.75rem; margin: 0 0 .25rem 0; }
.page-head p { color: var(--muted); margin: 0; font-size: 1rem; }
.stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 1rem; margin: 0 0 1.4rem 0; }
.stat { background: var(--card); border: 1px solid var(--line); border-radius: 16px; padding: 1.1rem 1.2rem;
  box-shadow: 0 2px 10px rgba(18,48,79,.06); }
.stat-top { display: flex; align-items: center; justify-content: space-between; }
.stat-icon { font-size: 1.5rem; background: var(--teal-soft); border-radius: 12px; width: 2.6rem; height: 2.6rem;
  display: flex; align-items: center; justify-content: center; }
.stat-value { font-size: 2.3rem; font-weight: 800; color: var(--navy); line-height: 1; }
.stat-label { color: var(--muted); font-size: .92rem; margin-top: .55rem; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 16px; padding: 1.1rem 1.3rem;
  box-shadow: 0 2px 10px rgba(18,48,79,.05); margin-bottom: 1rem; }
.card h4 { margin: 0 0 .4rem 0; font-size: 1.05rem; }
.card p { margin: .2rem 0; color: var(--ink); line-height: 1.5; }
.steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 1rem; margin-bottom: 1.4rem; }
.step { background: var(--card); border: 1px solid var(--line); border-radius: 16px; padding: 1rem 1.1rem;
  box-shadow: 0 2px 10px rgba(18,48,79,.05); }
.step-num { width: 2rem; height: 2rem; border-radius: 50%; background: var(--navy); color: #fff; font-weight: 700;
  display: inline-flex; align-items: center; justify-content: center; margin-bottom: .5rem; }
.step b { display: block; color: var(--navy); margin-bottom: .2rem; }
.step span { color: var(--muted); font-size: .92rem; line-height: 1.45; }
.dmg-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 1rem; margin-bottom: 1.2rem; }
.dmg { background: var(--card); border: 1px solid var(--line); border-radius: 16px; padding: 1rem 1.1rem;
  box-shadow: 0 2px 10px rgba(18,48,79,.05); }
.dmg .ic { font-size: 1.6rem; }
.dmg b { display: block; color: var(--navy); margin: .3rem 0 .2rem 0; }
.dmg span { color: var(--muted); font-size: .9rem; line-height: 1.45; }
.notice { background: var(--amber-soft); border: 1px solid #f3d9a8; color: #6b4a0f; border-radius: 14px;
  padding: .85rem 1.1rem; margin: .4rem 0 1rem 0; line-height: 1.5; }
.notice-ok { background: var(--green-soft); border-color: #bfe6d3; color: #14573b; }
.notice-bad { background: var(--red-soft); border-color: #f2c4c8; color: #7d2630; }
.chip { display: inline-block; background: var(--teal-soft); color: #0b6670; border: 1px solid #bfe3e7;
  border-radius: 999px; padding: .22rem .7rem; font-size: .85rem; margin: 0 .35rem .4rem 0; }
.chip-navy { background: #e6eef7; color: var(--navy); border-color: #c9d8ea; }
.chip-amber { background: var(--amber-soft); color: #7a5412; border-color: #f3d9a8; }
.chip-green { background: var(--green-soft); color: #14573b; border-color: #bfe6d3; }
.result-hero { background: linear-gradient(120deg, #0f3b5f 0%, #0e7f8c 100%); color: #fff; border-radius: 20px;
  padding: 1.6rem 1.8rem; margin-bottom: 1.1rem; box-shadow: 0 10px 28px rgba(14,127,140,.25); }
.result-hero .tag { display: inline-block; background: rgba(255,255,255,.18); border-radius: 999px;
  padding: .2rem .7rem; font-size: .8rem; }
.result-hero h2 { color: #fff; margin: .5rem 0 .4rem 0; font-size: 1.7rem; }
.result-hero p { color: #e3f1f6; margin: .2rem 0; line-height: 1.5; }
.iter-title { font-weight: 700; color: var(--navy); }
.small { color: var(--muted); font-size: .88rem; }
div[data-testid="stMetric"] { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: .8rem 1rem; }
div.stButton > button { border-radius: 12px; font-weight: 600; padding: .55rem 1.2rem; }
div.stButton > button[kind="primary"], button[data-testid="stBaseButton-primary"] { background: var(--navy); border-color: var(--navy); color: #fff; }
div.stButton > button[kind="primary"]:hover, button[data-testid="stBaseButton-primary"]:hover { background: var(--teal); border-color: var(--teal); color: #fff; }
div[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 16px; }
@media (max-width: 640px) {
  .hero { padding: 1.3rem 1.2rem; } .hero h1 { font-size: 1.45rem; }
  .stat-value { font-size: 1.9rem; } .result-hero h2 { font-size: 1.35rem; }
}
</style>
"""


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def render(*parts: str) -> None:
    """Tampilkan HTML. Baris digabung tanpa indentasi agar tidak dibaca sebagai kode."""
    st.markdown("".join(p.strip() for p in parts), unsafe_allow_html=True)


def page_head(title: str, subtitle: str) -> None:
    render(f'<div class="page-head"><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>')


def notice(text: str, kind: str = "") -> None:
    cls = {"ok": " notice-ok", "bad": " notice-bad"}.get(kind, "")
    render(f'<div class="notice{cls}">{esc(text)}</div>')


def chips(codes: Iterable[str], style: str = "") -> str:
    return "".join(f'<span class="chip {style}">{esc(fact_label(c))}</span>' for c in codes)


def show_table(df: pd.DataFrame) -> None:
    """Tabel selebar kontainer; kompatibel dengan beberapa versi Streamlit."""
    try:
        st.dataframe(df, width="stretch", hide_index=True)
    except Exception:  # versi Streamlit lama
        st.dataframe(df, use_container_width=True, hide_index=True)


def go_to(page: str) -> None:
    """Callback tombol untuk berpindah halaman."""
    st.session_state["nav"] = page


def init_state() -> None:
    st.session_state.setdefault("nav", "Dashboard")
    st.session_state.setdefault("selected_symptoms", [])
    st.session_state.setdefault("result", None)
    st.session_state.setdefault("test_runs", None)


PAGES = [
    "Dashboard",
    "Mulai Diagnosis",
    "Proses Diagnosis",
    "Hasil Diagnosis",
    "Basis Pengetahuan",
    "Pengujian Sistem",
    "Tentang Aplikasi",
]
PAGE_ICONS = {
    "Dashboard": "🏠",
    "Mulai Diagnosis": "🩺",
    "Proses Diagnosis": "⚙️",
    "Hasil Diagnosis": "📋",
    "Basis Pengetahuan": "📚",
    "Pengujian Sistem": "🧪",
    "Tentang Aplikasi": "ℹ️",
}


# ---------------------------------------------------------------- Dashboard
def page_dashboard() -> None:
    render(
        '<div class="hero"><span class="hero-badge">Sistem Pakar | Forward Chaining</span>',
        f"<h1>{esc(APP_TITLE)}</h1>",
        "<p>Pilih gejala yang dialami printer Anda, lalu sistem menalar dengan aturan "
        "IF-THEN untuk menunjukkan kemungkinan kerusakan, aturan yang aktif, dan saran "
        "pemeriksaan awal.</p></div>",
    )
    stats = [
        ("🩺", len(GEJALA), "Gejala (fakta awal)"),
        ("📐", len(ATURAN), "Aturan produksi"),
        ("🛠️", len(KERUSAKAN), "Jenis kerusakan"),
        ("🧪", len(SKENARIO), "Skenario pengujian"),
    ]
    cards = "".join(
        f'<div class="stat"><div class="stat-top"><div class="stat-value">{v}</div>'
        f'<div class="stat-icon">{i}</div></div><div class="stat-label">{esc(label)}</div></div>'
        for i, v, label in stats
    )
    render(f'<div class="stat-grid">{cards}</div>')

    st.subheader("Cara menggunakan")
    steps = [
        ("Pilih gejala", "Centang gejala yang benar-benar dialami printer."),
        ("Jalankan penalaran", "Gejala menjadi fakta awal, aturan IF-THEN dicocokkan."),
        ("Lihat prosesnya", "Setiap iterasi dan aturan aktif ditampilkan."),
        ("Baca hasil", "Kemungkinan kerusakan, gejala cocok, dan saran pemeriksaan."),
    ]
    render(
        '<div class="steps">'
        + "".join(
            f'<div class="step"><div class="step-num">{n}</div><b>{esc(t)}</b><span>{esc(d)}</span></div>'
            for n, (t, d) in enumerate(steps, 1)
        )
        + "</div>"
    )

    st.subheader("Jenis kerusakan yang dapat dikenali")
    render(
        '<div class="dmg-grid">'
        + "".join(
            f'<div class="dmg"><div class="ic">{d.icon}</div><b>{esc(d.name)}</b><span>{esc(d.description)}</span></div>'
            for d in KERUSAKAN.values()
        )
        + "</div>"
    )
    notice(DISCLAIMER)
    st.button("Mulai diagnosis sekarang", type="primary", on_click=go_to, args=("Mulai Diagnosis",))


# ---------------------------------------------------------- Mulai Diagnosis
def _clear_selection() -> None:
    for code in GEJALA:
        st.session_state[f"sym_{code}"] = False
    st.session_state["selected_symptoms"] = []


def _run_diagnosis() -> None:
    chosen = [c for c in GEJALA if st.session_state.get(f"sym_{c}", False)]
    st.session_state["selected_symptoms"] = chosen
    if not chosen:
        st.session_state["form_error"] = True
        return
    st.session_state["form_error"] = False
    st.session_state["result"] = forward_chain(chosen)
    st.session_state["nav"] = "Proses Diagnosis"


def page_diagnosis() -> None:
    page_head("Mulai Diagnosis", "Centang gejala yang dialami printer. Pilih yang benar-benar terjadi.")
    saved = set(st.session_state["selected_symptoms"])
    for category in KATEGORI_GEJALA:
        with st.container(border=True):
            st.markdown(f"**{category}**")
            members = [s for s in GEJALA.values() if s.category == category]
            cols = st.columns(2)
            for i, sym in enumerate(members):
                with cols[i % 2]:
                    key = f"sym_{sym.code}"
                    # Beri nilai awal hanya jika widget belum punya state (hindari peringatan Streamlit).
                    extra = {} if key in st.session_state else {"value": sym.code in saved}
                    st.checkbox(f"{sym.code} - {sym.name}", key=key, **extra)

    current = [c for c in GEJALA if st.session_state.get(f"sym_{c}", False)]
    st.markdown(f"**Gejala dipilih: {len(current)} dari {len(GEJALA)}**")
    if current:
        render(chips(current))
    if st.session_state.get("form_error"):
        notice("Pilih minimal satu gejala sebelum menjalankan diagnosis.", "bad")

    left, right, _ = st.columns([1.3, 1, 3])
    left.button("Jalankan diagnosis", type="primary", on_click=_run_diagnosis)
    right.button("Reset pilihan", on_click=_clear_selection)
    notice(DISCLAIMER)


# --------------------------------------------------------- Proses Diagnosis
def page_process() -> None:
    page_head("Proses Diagnosis", "Penalaran Forward Chaining, iterasi demi iterasi.")
    result: InferenceResult | None = st.session_state.get("result")
    if result is None:
        notice("Belum ada diagnosis. Pilih gejala di halaman Mulai Diagnosis terlebih dahulu.")
        st.button("Ke Mulai Diagnosis", type="primary", on_click=go_to, args=("Mulai Diagnosis",))
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Fakta awal (gejala)", len(result.initial_facts))
    c2.metric("Iterasi dijalankan", len(result.iterations))
    c3.metric("Aturan aktif", len(result.fired_rules))

    st.markdown("**Langkah 1. Gejala menjadi fakta awal**")
    render(chips(result.initial_facts, "chip-navy"))
    st.markdown("**Langkah 2 dan seterusnya. Pencocokan aturan**")
    st.caption(
        "Setiap iterasi memeriksa aturan yang belum aktif terhadap fakta di awal iterasi. "
        "Kesimpulan aturan aktif menjadi fakta baru dan baru dipakai pada iterasi berikutnya."
    )
    for it in result.iterations:
        final_round = not it.fired
        title = f"Iterasi {it.number}: " + (
            "tidak ada aturan baru yang aktif, inferensi berhenti"
            if final_round
            else f"{len(it.fired)} aturan aktif" + (f", fakta baru: {', '.join(it.new_facts)}" if it.new_facts else "")
        )
        with st.expander(title, expanded=not final_round):
            rows = []
            for chk in it.checks:
                if chk.satisfied:
                    status = f"✅ AKTIF, menyimpulkan {chk.rule.conclusion}"
                else:
                    status = "Belum aktif, belum ada: " + ", ".join(chk.missing)
                rows.append(
                    {
                        "Aturan": chk.rule.id,
                        "Premis (JIKA)": " DAN ".join(chk.rule.premises),
                        "Kesimpulan (MAKA)": chk.rule.conclusion,
                        "Status": status,
                    }
                )
            show_table(pd.DataFrame(rows))
            if it.new_facts:
                st.markdown("Fakta baru: ")
                render(chips(it.new_facts, "chip-green"))
    st.markdown("**Fakta akhir**")
    render(chips(result.final_facts, "chip-navy"))
    if result.derived_facts:
        st.caption("Fakta yang diturunkan sistem: " + ", ".join(result.derived_facts) + ".")

    if result.conclusions:
        notice(f"Inferensi selesai dengan {len(result.conclusions)} kemungkinan kerusakan.", "ok")
    else:
        notice("Inferensi selesai, tetapi belum ada aturan yang seluruh premisnya terpenuhi.")
    st.button("Lihat hasil diagnosis", type="primary", on_click=go_to, args=("Hasil Diagnosis",))


# --------------------------------------------------------- Hasil Diagnosis
def build_report_text(result: InferenceResult) -> str:
    lines = [APP_TITLE, "", "Gejala dipilih:"]
    lines += [f"- {fact_label(c)}" for c in result.initial_facts]
    lines += ["", "Aturan aktif:"]
    lines += [f"- {r.id}: {rule_text(r)}" for r in result.fired_rules] or ["- (tidak ada)"]
    lines += ["", "Kemungkinan kerusakan:"]
    if not result.conclusions:
        lines.append("- Sistem belum dapat menentukan kemungkinan kerusakan.")
    for c in result.conclusions:
        lines.append(f"- {KERUSAKAN[c.code].name} ({len(c.support_rules)} aturan pendukung)")
    lines += ["", DISCLAIMER]
    return "\n".join(lines)


def page_result() -> None:
    page_head("Hasil Diagnosis", "Kemungkinan kerusakan, gejala yang cocok, aturan aktif, dan saran.")
    result: InferenceResult | None = st.session_state.get("result")
    if result is None:
        notice("Belum ada diagnosis. Pilih gejala di halaman Mulai Diagnosis terlebih dahulu.")
        st.button("Ke Mulai Diagnosis", type="primary", on_click=go_to, args=("Mulai Diagnosis",))
        return

    if not result.conclusions:
        notice(
            "Sistem belum dapat menentukan kemungkinan kerusakan. Gejala yang dipilih belum "
            "memenuhi seluruh premis aturan mana pun. Coba tambahkan gejala lain yang dialami, "
            "atau hubungi teknisi.",
            "bad",
        )
        st.markdown("**Gejala yang Anda pilih**")
        render(chips(result.initial_facts, "chip-navy"))
        st.button("Ubah pilihan gejala", on_click=go_to, args=("Mulai Diagnosis",))
        st.download_button("Unduh ringkasan (.txt)", build_report_text(result), file_name="hasil_diagnosis_printer.txt")
        notice(DISCLAIMER)
        return

    tops = result.top_conclusions
    primary = tops[0]
    dmg = KERUSAKAN[primary.code]
    tie_note = ""
    if len(tops) > 1:
        names = " dan ".join(KERUSAKAN[t.code].name.replace("Kemungkinan ", "") for t in tops)
        tie_note = f"<p><b>Catatan:</b> beberapa kemungkinan memiliki dukungan setara ({esc(names)}).</p>"
    render(
        '<div class="result-hero"><span class="tag">Kemungkinan utama</span>',
        f"<h2>{dmg.icon} {esc(dmg.name)}</h2>",
        f"<p>{esc(dmg.description)}</p>",
        f"<p>Didukung {len(primary.support_rules)} aturan aktif "
        f"({esc(', '.join(r.id for r in primary.support_rules))}).</p>",
        tie_note,
        "</div>",
    )

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown("**Gejala yang cocok dengan aturan**")
            render(chips(primary.matched_symptoms))
            others = [c for c in result.initial_facts if c not in primary.matched_symptoms]
            if others:
                st.caption("Gejala lain yang dipilih (tidak dipakai untuk kemungkinan utama):")
                render(chips(others, "chip-navy"))
    with right:
        with st.container(border=True):
            st.markdown("**Aturan yang aktif**")
            for r in result.fired_rules:
                st.markdown(f"- **{r.id}**: `{rule_text(r)}`  \n  {r.note}")

    st.subheader("Saran pemeriksaan")
    with st.container(border=True):
        st.markdown(f"**{dmg.icon} {dmg.name}**")
        for i, tip in enumerate(dmg.advice, 1):
            st.markdown(f"{i}. {tip}")

    if len(result.conclusions) > 1:
        st.subheader("Kemungkinan lain")
        for c in result.conclusions:
            if c.code == primary.code:
                continue
            d = KERUSAKAN[c.code]
            with st.expander(f"{d.icon} {d.name} ({len(c.support_rules)} aturan pendukung)"):
                st.write(d.description)
                st.markdown("Gejala yang cocok:")
                render(chips(c.matched_symptoms))
                st.markdown("Saran pemeriksaan:")
                for i, tip in enumerate(d.advice, 1):
                    st.markdown(f"{i}. {tip}")

    notice(DISCLAIMER)
    c1, c2, _ = st.columns([1.2, 1.2, 3])
    c1.button("Lihat proses inferensi", on_click=go_to, args=("Proses Diagnosis",))
    c2.download_button("Unduh ringkasan (.txt)", build_report_text(result), file_name="hasil_diagnosis_printer.txt")


# -------------------------------------------------------- Basis Pengetahuan
def page_knowledge() -> None:
    page_head("Basis Pengetahuan", "Gejala, aturan produksi, dan jenis kerusakan yang dipakai sistem.")
    notice(
        "Aturan pada prototipe ini disusun dari pengetahuan umum tentang printer dan belum "
        "divalidasi oleh teknisi atau pakar. Validasi dengan buku panduan printer atau teknisi "
        "sebelum dipakai di luar keperluan belajar."
    )
    tab1, tab2, tab3 = st.tabs(["Daftar gejala", "Aturan produksi", "Jenis kerusakan"])

    with tab1:
        usage: dict[str, list[str]] = {}
        for r in ATURAN:
            for p in r.premises:
                usage.setdefault(p, []).append(r.id)
        show_table(
            pd.DataFrame(
                [
                    {
                        "Kode": s.code,
                        "Gejala": s.name,
                        "Kelompok": s.category,
                        "Dipakai pada aturan": ", ".join(usage.get(s.code, [])) or "-",
                    }
                    for s in sorted(GEJALA.values(), key=lambda s: s.code)
                ]
            )
        )
        st.caption(f"{len(GEJALA)} gejala. Fakta antara (diturunkan sistem): " + "; ".join(f"{k} = {v}" for k, v in FAKTA_ANTARA.items()))

    with tab2:
        show_table(
            pd.DataFrame(
                [
                    {
                        "Aturan": r.id,
                        "JIKA (IF)": " DAN ".join(r.premises),
                        "MAKA (THEN)": r.conclusion,
                        "Hasil": fact_label(r.conclusion).split(" - ", 1)[1],
                        "Keterangan": r.note,
                    }
                    for r in ATURAN
                ]
            )
        )
        st.caption(
            "Aturan R09 menurunkan fakta antara H1, lalu R10 memakai H1 untuk menyimpulkan K5. "
            "Inilah contoh rantai penalaran pada Forward Chaining."
        )

    with tab3:
        show_table(
            pd.DataFrame(
                [
                    {
                        "Kode": d.code,
                        "Kemungkinan kerusakan": d.name,
                        "Penjelasan": d.description,
                        "Aturan penyimpul": ", ".join(r.id for r in ATURAN if r.conclusion == d.code),
                    }
                    for d in KERUSAKAN.values()
                ]
            )
        )
        for d in KERUSAKAN.values():
            with st.expander(f"{d.icon} Saran pemeriksaan: {d.name}"):
                for i, tip in enumerate(d.advice, 1):
                    st.markdown(f"{i}. {tip}")


# --------------------------------------------------------- Pengujian Sistem
def _load_scenario(symptoms: tuple[str, ...]) -> None:
    st.session_state["selected_symptoms"] = list(symptoms)
    for code in GEJALA:
        st.session_state[f"sym_{code}"] = code in symptoms
    st.session_state["nav"] = "Mulai Diagnosis"


def _run_all_tests() -> None:
    st.session_state["test_runs"] = [run_scenario(s) for s in SKENARIO]


def page_testing() -> None:
    page_head("Pengujian Sistem", "Jalankan skenario dan bandingkan hasil aktual dengan hasil yang diharapkan.")
    st.caption(
        "Hasil yang diharapkan ditulis manual dari aturan (alasannya ada pada rincian skenario di bawah), bukan dihitung ulang "
        "oleh mesin inferensi. Ini pengujian fungsional, bukan ukuran akurasi diagnosis di dunia nyata."
    )
    st.button("Jalankan semua skenario", type="primary", on_click=_run_all_tests)
    runs = st.session_state.get("test_runs")
    if runs:
        passed = sum(1 for r in runs if r["ok"])
        c1, c2, c3 = st.columns(3)
        c1.metric("Skenario dijalankan", len(runs))
        c2.metric("Sesuai harapan", f"{passed}/{len(runs)}")
        c3.metric("Tidak sesuai", len(runs) - passed)
        if passed == len(runs):
            notice("Semua skenario menghasilkan keluaran yang sesuai dengan aturan.", "ok")
        else:
            notice("Ada skenario yang tidak sesuai. Periksa tabel di bawah.", "bad")

        def summary(conclusions: tuple[str, ...], rules: tuple[str, ...]) -> str:
            if not conclusions:
                return "Belum dapat ditentukan"
            return f"{', '.join(conclusions)} lewat {', '.join(rules)}"

        rows = []
        for r in runs:
            s: Scenario = r["scenario"]
            rows.append(
                {
                    "Skenario": f"{s.id} - {s.name}",
                    "Status": "✅ Sesuai" if r["ok"] else "❌ Tidak sesuai",
                    "Gejala input": ", ".join(s.symptoms),
                    "Diharapkan": summary(tuple(sorted(s.expected_conclusions)), tuple(sorted(s.expected_rules))),
                    "Aktual": summary(r["actual_conclusions"], r["actual_rules"]),
                    "Iterasi": len(r["result"].iterations),
                }
            )
        show_table(pd.DataFrame(rows))

    st.subheader("Rincian skenario")
    for s in SKENARIO:
        with st.expander(f"{s.id} - {s.name}"):
            st.markdown("Gejala input:")
            render(chips(s.symptoms))
            st.markdown(f"**Alasan hasil yang diharapkan:** {s.reason}")
            st.button("Coba di Mulai Diagnosis", key=f"load_{s.id}", on_click=_load_scenario, args=(s.symptoms,))


# --------------------------------------------------------- Tentang Aplikasi
def page_about() -> None:
    page_head("Tentang Aplikasi", "Metode Forward Chaining dan cara kerja aplikasi.")
    st.subheader("Apa itu Forward Chaining?")
    st.write(
        "Forward Chaining adalah metode penalaran maju pada sistem pakar. Penalaran dimulai dari "
        "fakta yang diketahui (di sini: gejala yang dipilih pengguna), lalu aturan IF-THEN diperiksa. "
        "Aturan yang seluruh premisnya terpenuhi menjadi aktif dan kesimpulannya ditambahkan sebagai "
        "fakta baru. Proses berulang sampai tidak ada aturan baru yang dapat diaktifkan."
    )
    st.subheader("Cara kerja aplikasi")
    steps = [
        "Pengguna memilih gejala pada halaman Mulai Diagnosis.",
        "Gejala yang dipilih menjadi fakta awal.",
        "Mesin inferensi memeriksa semua aturan yang belum aktif terhadap fakta saat ini.",
        "Aturan yang seluruh premisnya ada di fakta menjadi aktif, dan kesimpulannya menjadi fakta baru.",
        "Langkah 3 dan 4 diulang sampai satu iterasi tidak mengaktifkan aturan apa pun.",
        "Kesimpulan akhir diurutkan menurut jumlah aturan pendukung, lalu ditampilkan beserta saran.",
        "Jika tidak ada aturan yang cocok, sistem menyatakan belum dapat menentukan kemungkinan kerusakan.",
    ]
    for i, text in enumerate(steps, 1):
        st.markdown(f"{i}. {text}")

    st.subheader("Contoh rantai penalaran")
    st.code(
        "Fakta awal : G04 (tidak terdeteksi komputer), G12 (dokumen tertahan di antrean)\n"
        "Iterasi 1  : R09 JIKA G04 DAN G12 MAKA H1  -> aktif, fakta baru H1\n"
        "Iterasi 2  : R10 JIKA H1 MAKA K5           -> aktif, kesimpulan K5\n"
        "Iterasi 3  : tidak ada aturan baru         -> selesai",
        language="text",
    )
    st.subheader("Pengurutan hasil")
    st.write(
        "Jika beberapa kemungkinan muncul, kemungkinan dengan aturan pendukung terbanyak menjadi "
        "kemungkinan utama. Jumlah aturan pendukung menunjukkan banyaknya aturan yang aktif, "
        "bukan peluang atau akurasi. Jika dukungannya sama, semuanya ditampilkan sebagai setara."
    )
    st.subheader("Teknologi")
    render(
        '<span class="chip chip-navy">Python</span><span class="chip chip-navy">Streamlit</span>'
        '<span class="chip chip-navy">Pandas</span><span class="chip chip-navy">Forward Chaining</span>'
    )
    st.subheader("Batasan")
    st.markdown(
        "- Aturan disusun dari pengetahuan umum dan belum divalidasi oleh teknisi atau pakar.\n"
        "- Sistem tidak memakai nilai kepastian; hasilnya berupa kemungkinan berdasarkan aturan yang aktif.\n"
        "- Gejala tunggal tertentu (misalnya hanya G09) belum cukup untuk mengaktifkan aturan.\n"
        "- Aplikasi tidak menyimpan riwayat diagnosis."
    )
    notice(DISCLAIMER)


# ------------------------------------------------------------------ main
def main() -> None:
    st.set_page_config(page_title=APP_TITLE, page_icon="🖨️", layout="wide", initial_sidebar_state="auto")
    init_state()
    st.markdown(CSS, unsafe_allow_html=True)

    with st.sidebar:
        render(
            '<div class="brand"><div class="brand-icon">🖨️</div><div>'
            '<div class="brand-title">Sistem Pakar Printer</div>'
            '<div class="brand-sub">Forward Chaining</div></div></div>'
        )
        st.divider()
        st.radio(
            "Navigasi",
            PAGES,
            key="nav",
            format_func=lambda p: f"{PAGE_ICONS[p]}  {p}",
        )
        st.divider()
        n = len(st.session_state["selected_symptoms"])
        st.caption(f"Gejala terpilih: {n}")
        st.caption("Hasil bersifat indikasi awal, bukan pengganti teknisi.")

    page = st.session_state["nav"]
    {
        "Dashboard": page_dashboard,
        "Mulai Diagnosis": page_diagnosis,
        "Proses Diagnosis": page_process,
        "Hasil Diagnosis": page_result,
        "Basis Pengetahuan": page_knowledge,
        "Pengujian Sistem": page_testing,
        "Tentang Aplikasi": page_about,
    }[page]()


if __name__ == "__main__":
    main()

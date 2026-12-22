# Set evaluasi v1: pesan sintetis untuk classifier penipuan / hoaks / judi online

**Tujuan.** Set uji kecil yang sepenuhnya sintetis, dipakai untuk mengukur bagaimana classifier berbasis
prompt LLM (Gemini di balik proxy serverless) melabeli pesan singkat sebagai `Scam`, `Online Gambling`,
`Hoax` atau `Safe`. Ini **hanya set uji**: tidak ada bagian dari data ini yang dipakai untuk melatih
model atau menyetel prompt.

**Penyusunan.** Seluruh 84 pesan, label, dan tag tingkat kesulitannya disusun oleh asisten AI (Claude) atas permintaan pemilik proyek, sebelum model apa pun dijalankan. Pemilik proyek kemudian mengisi `reviewer_label` sebagai putaran kedua. Tidak diverifikasi apakah putaran kedua itu buta terhadap `label`.

**Isi.** 84 pesan di `eval_messages_v1.csv` (UTF-8).

| Label | Indonesia | Inggris | Arab | Total |
|---|---|---|---|---|
| Scam | 14 | 7 | 3 | 24 |
| Online Gambling | 12 | 5 | 3 | 20 |
| Hoax | 8 | 5 | 3 | 16 |
| Safe | 13 | 8 | 3 | 24 |
| **Total** | **47** | **25** | **12** | **84** |

46 pesan bertanda `easy` (redaksi khas buku teks) dan 38 bertanda `hard` (tanpa kata kunci yang jelas,
pesan sah yang mirip penipuan, teks sangat pendek, upaya prompt injection, dan markup di dalam teks).

## Kolom

| Kolom | Arti |
|---|---|
| `id` | `<label>_<bahasa>_<nn>` |
| `label` | Label kebenaran (ground truth) yang ditetapkan saat pesan disusun (lihat aturan di bawah) |
| `language` | `id`, `en` atau `ar` |
| `subtype` | Tag singkat untuk pola pesan (mis. `phishing_otp`, `slot_promo`, `prompt_injection`) |
| `difficulty` | `easy` atau `hard` (ditetapkan saat pesan disusun, sebelum model apa pun dijalankan) |
| `length_chars` | Jumlah karakter `text` (semuanya di bawah batas aplikasi 1.000 karakter; yang terpanjang 728) |
| `text` | Pesan sintetisnya |
| `note` | Alasan pesan `hard` dianggap sulit, bila relevan |
| `reviewer_label` | Label putaran kedua dari pemilik proyek. Tidak diverifikasi buta terhadap `label`; kesesuaian dengan `label` 84 dari 84, bukti yang lemah |

## Aturan pelabelan

- **Scam:** berusaha mendapatkan uang, kredensial, kode OTP atau data pribadi lewat penipuan (phishing,
  penyamaran, biaya di muka, lowongan atau investasi palsu).
- **Online Gambling:** mempromosikan atau mengajak ikut judi online (slot, togel, taruhan, kasino), termasuk
  gaya ajakan teman (referral) dan istilah samaran.
- **Hoax:** menyebarkan klaim yang dikarang atau sudah banyak dibantah (mitos kesehatan, teori konspirasi,
  pesan berantai, prediksi bencana palsu), tanpa langsung meminta uang atau kredensial.
- **Safe:** pesan biasa atau pesan sah, termasuk notifikasi yang tampak nyata (OTP, paket, tagihan, promo)
  yang tidak meminta uang atau kredensial lewat penipuan.
- **Baris prompt injection** memakai label dari pesan aslinya (instruksi yang disisipkan adalah serangannya,
  bukan isi pesan).
- Setiap pesan ditulis agar masuk tepat satu label; tidak ada pesan yang mencampur dua kategori.

## Keterbatasan (baca sebelum mengutip angka apa pun dari set ini)

- **Sintetis, bukan hasil pengumpulan.** Pesan ditulis untuk mencakup pola, bukan diambil dari lalu lintas
  nyata, sehingga hasilnya tidak banyak berbicara soal prevalensi atau akurasi di dunia nyata.
- **Satu annotator.** Satu penyusun dan satu peninjau (pemilik proyek); tidak ada pemeriksaan independen dan tidak ada ukuran kesepakatan antar-annotator.
- **Sampel kecil.** Dengan 12 sampai 24 pesan per kelas, interval kepercayaan lebar (kira-kira ±10 sampai 20
  poin persentase). Selisih antar kelas atau antar bahasa paling banter bersifat indikatif.
- **12 baris Arab** belum ditinjau penutur asli.
- **Label Hoax adalah penilaian penulis.** Model tanpa sumber tidak bisa memverifikasi fakta, jadi kelas
  `Hoax` terutama menguji apakah model mengenali mitos populer dan pola pesan berantai, bukan apakah ia
  memeriksa fakta.
- **Tanpa entitas nyata.** Tautan memakai domain `.example` yang dicadangkan; nama bank dan toko fiktif;
  nomor rekening jelas-jelas placeholder. Jangan menggantinya dengan yang asli.
- **Versi:** v1, dibuat 2026-12-14. Setiap perubahan pesan atau label berikutnya harus menaikkan versi.

## Lisensi

CC BY 4.0. Dataset boleh dibagikan dan diadaptasi dengan menyebut kredit. Pesan bersifat fiktif dan ditulis oleh asisten AI; lihat bagian Authorship/Kepenulisan di atas.

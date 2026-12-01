# Acquisition log

Every downloaded evidence file is checked against the SHA-1 published on NIST's CFReDS hash page (https://cfreds-archive.nist.gov/data_leakage_case/hash_values.html) with `Get-FileHash -Algorithm SHA1`. A file is used only after its hash matches.

## CFReDS Data Leakage Case

| File | Expected SHA-1 (NIST) | Checked | Result |
|---|---|---|---|
| `cfreds_2015_data_leakage_pc.E01` | `72432916933F5A309A8C456B40C9601D1F8D2A4F` | 2026-11-30 | Match |
| `cfreds_2015_data_leakage_pc.E02` | `0CAF4261ED8432A8B3BAA019B1B28FDF96F79130` | pending | Not downloaded yet |
| `cfreds_2015_data_leakage_pc.E03` | `BE836C891736C4C0C2253C6803399BF0F2A599BA` | pending | Not downloaded yet |
| `cfreds_2015_data_leakage_pc.E04` | `9159BFFD56097495F73FBBF967B75EB288B1E3DE` | pending | Not downloaded yet |
| `cfreds_2015_data_leakage_rm#1.E01` | `FFD0F3CBA3DFE3291F786B845A06A8AA56C1CD8C` | 2026-11-30 | Match |
| `cfreds_2015_data_leakage_rm#2.E01` | `2228554CD6FDD3C85BB80E0A0CD7F21A2364DC99` | 2026-11-30 | Match |
| `cfreds_2015_data_leakage_rm#3_type3.E01` | `75C106FDB2FD2F8068190E951589FF1F9860257E` | 2026-11-30 | Match |
| `cfreds_2015_data_leakage_seed_files.7z` | `E79C8C245F990EA8E79D9A099B0AA7A1E78EC0DE` | 2026-11-30 | Match |
| `cfreds_2015_data_leakage_pc.7z.001` | `F07632FAA66A47088DEB07BDB45CC568E4BF650B` | 2026-11-30 | Match (alternative raw-image route, to be deleted once the E01 set is complete) |
| `cfreds_2015_data_leakage_pc.7z.002` | `5DEE46ABF6FA833268E5AE199A13854CCF42689B` | 2026-11-30 | Match (as above) |

Answer key: `leakage-answers.pdf` (NIST, dated 23 July 2018).

## Seed reference set

- 2026-12-01: `seed_files.7z` extracted to `data/raw/seed_files/` (git-ignored). 39 files: 22 `secret_project` files (20 unique by SHA-1, two documents appear in two locations) and 17 `shared_data` files.
- All 39 SHA-1 values match NIST's `seed_file_hash_values.tsv`, 0 mismatches. Stored in `data/labels/seed_hashes.csv`.
- The sensitivity lexicon (`docs/sensitivity_keywords_v1.txt`) was committed before the seed documents were opened.

## Image integrity (to do after extraction)

The acquisition hashes of the disk contents are listed in Section 4 of the answer key. Verify each image with FTK Imager (Verify Image) before analysis and record the result here.

## M57-Patents

Not acquired yet. Planned: E01 versions of `charlie-2009-12-11` and `terry-2009-12-11-002`, after the CFReDS model is frozen.

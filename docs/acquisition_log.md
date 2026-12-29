# Acquisition log

Every downloaded evidence file is checked against the SHA-1 published on NIST's CFReDS hash page (https://cfreds-archive.nist.gov/data_leakage_case/hash_values.html) with `Get-FileHash -Algorithm SHA1`. A file is used only after its hash matches.

## CFReDS Data Leakage Case

| File | Expected SHA-1 (NIST) | Checked | Result |
|---|---|---|---|
| `cfreds_2015_data_leakage_pc.E01` | `72432916933F5A309A8C456B40C9601D1F8D2A4F` | 2026-11-30 | Match |
| `cfreds_2015_data_leakage_pc.E02` | `0CAF4261ED8432A8B3BAA019B1B28FDF96F79130` | 2026-12-27 | Match |
| `cfreds_2015_data_leakage_pc.E03` | `BE836C891736C4C0C2253C6803399BF0F2A599BA` | 2026-12-27 | Match |
| `cfreds_2015_data_leakage_pc.E04` | `9159BFFD56097495F73FBBF967B75EB288B1E3DE` | 2026-12-27 | Match |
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

## M57-Patents (Digital Corpora, 2009-m57-patents/drives-redacted)

Downloaded 2026-12-14. Stored in C:\Dataset\M57. SHA-1 computed 2026-12-25 with PowerShell Get-FileHash.
No SHA-1 values are published for these files, so these hashes are the integrity reference from download.

| File | SHA-1 | Status |
|---|---|---|
| charlie-2009-12-11.E01 | EE1D5FEBB63DEF90C2900B6984D21A6A137F00CE | Recorded 2026-12-25 |
| charlie-work-usb-2009-12-11.E01 | E49BF6048856570CC3D49B1485D6D87AAAB6AB0A | Recorded 2026-12-25 |
| terry-2009-12-11-002.E01 | 4B9630D9BD343B1005381E5CDD3A3AA5D79F6595 | Recorded 2026-12-25 |
| terry-work-usb-2009-12-11.E01 | 7709ECA151DAA2BAA1DB258DDB74432D540793AD | Recorded 2026-12-25 |

## M57-Patents (Digital Corpora, 2009-m57-patents/drives-redacted)

Downloaded 2026-12-14. Stored in C:\Dataset\M57.
SHA-1 of each E01 file computed 2026-12-25 with PowerShell Get-FileHash. No published values exist, so these are the reference from download.
Embedded hashes verified 2026-12-25 with FTK Imager (File, Verify Drive/Image). Computed MD5 matched the MD5 stored in each image at acquisition.

| File | SHA-1 of E01 file | MD5 of disk contents | SHA-1 of disk contents | Embedded MD5 check |
|---|---|---|---|---|
| charlie-2009-12-11.E01 | EE1D5FEBB63DEF90C2900B6984D21A6A137F00CE | 0377b3d41bbbc295a1c9f00aa07ee174 | e05a5e29d0c2e0b90c50b484f724b1b54535aa0c | Match |
| charlie-work-usb-2009-12-11.E01 | E49BF6048856570CC3D49B1485D6D87AAAB6AB0A | 9c0de6c8532d7a66ddcf01861dfb6535 | 9c447061522365407af77a0b42b57e8d8b4d78c1 | Match |
| terry-2009-12-11-002.E01 | 4B9630D9BD343B1005381E5CDD3A3AA5D79F6595 | 0008836bc52d4a4e717b43b09b558e58 | 5f6b7934df76bf1c80a62983755243ce56e65217 | Match |
| terry-work-usb-2009-12-11.E01 | 7709ECA151DAA2BAA1DB258DDB74432D540793AD | e07f26954b23db1a44dfd28ecd717da9 | 5ac072fe65d67a9cc03e8003bdd4d60945680dec | Match |

## Derived images

| File | Made from | Tool | MD5 | SHA-1 | Verify |
|---|---|---|---|---|---|
| Derived\rm3_raw.dd2.001 (raw dd) | cfreds_2015_data_leakage_rm#3_type3.E01 | FTK Imager, 2026-12-26 | df914108fb3d86744eb688eba482fbdf | 7f3c2eb1f1e2db97be6e963625402a0e362a532c | Match, no bad blocks |

Reason: Autopsy cannot parse the UDF file system on the CD-R, so a raw copy was made for carving with PhotoRec (as the answer key recommends, Q56).

## Extracted files

| File | Taken from | Tool | Size | SHA-1 |
|---|---|---|---|---|
| data/extracted/cfreds/iaman.informant@nist.gov.ost | PC image, suspect's Outlook data file | Exported from Autopsy, 2026-12-29 | 16,818,176 bytes | E133182F58E9F1726F2166BF9FCD7D3F71B06AD9 |

Reason: the Autopsy email export lacks most message bodies and the deleted email "It's me". The extraction is described in `docs/data_preparation.md`.

## Label freeze

| Dataset | File | SHA-1 | Date | Contents |
|---|---|---|---|---|
| CFReDS | data/labels/cfreds_labels.csv | 3A37D4CBAE5AAE5F7687406281A37A35DB84D51A | 2026-12-29 | 68 grade 2, 75 grade 1, 2,955 grade 0. Folds: 5 x 5 stratified group k-fold, seeds 42 to 46 |
| CFReDS (replaces the row above) | data/labels/cfreds_labels.csv | C1F3766EF515786FA1F0961A1CB37CF8B2268D3A | 2026-12-29 | 68 grade 2, 76 grade 1, 2,955 grade 0. Folds made again with the same settings |

Reason for the second freeze: the deleted email "It's me" was recovered from the OST and added at grade 1. The other 3,098 labels did not change, and no model had been trained.

The SHA-1 values are of the file with Windows line endings. A checkout with Unix line endings gives a different value.

# PRISM Feature Schema — v1.3

Status: **frozen for the PoC** (changes after this point go in the change log below, with a reason).

One row of `features.csv` = one exhibit (a document or an image). All feature columns are numeric.
`NaN` means missing and is never filled with 0 or a mean.

- **Structural NaN**: the feature does not apply to this modality (document features on an image, and vice versa). This is a fact about the modality, not about the exhibit.
- **Genuine NaN**: the feature applies but the value could not be recovered (for example, timestamps of a carved file). This is a fact about the exhibit.
- **Unavailable NaN**: the feature applies, but the artefact it is computed from does not exist on this file system or OS version (for example, no NTFS change journal on a FAT32 USB stick or a default Windows XP install). This is a fact about the device, not the exhibit. See "Transferability" below.
- ⚠ = closely tracks how this dataset was constructed or scripted. These features must be justified from the literature and included in the shortcut ablation.

## Required (non-feature) columns

| Column | Type | Definition |
|---|---|---|
| `exhibit_id` | str | Unique id, shared with `manifest.csv` and `labels.csv` |
| `modality` | `document` / `image` | From the file signature (header bytes), not the extension |
| `grade` | 0 / 1 / 2 | From `labels.csv` (label protocol) |
| `group_id` | str | Copies of the same content share one id; every background file has its own id |

## Group A — File metadata (all exhibits)

| # | Feature | Type | Definition | Source | Notes |
|---|---|---|---|---|---|
| A1 | `size_log` | float | log10(file size in bytes + 1) | manifest | |
| A2 | `is_deleted` | 0/1 | File is unallocated / recovered from file-system metadata | Autopsy | |
| A3 | `is_carved` | 0/1 | Recovered by signature carving; no file-system metadata | PhotoRec | Explains genuine NaNs |
| A4 | `dev_system` | 0/1 | Found on the system disk | manifest | One-hot (A4–A6) |
| A5 | `dev_usb` | 0/1 | Found on a USB device | manifest | |
| A6 | `dev_optical` | 0/1 | Found on optical media (CD/DVD) | manifest | |
| A7 | `in_user_space` | 0/1 | Path under the user profile (`Users\<name>` on Vista/7, `Documents and Settings\<name>` on XP) or a user-created folder on removable media | manifest | Genuine NaN for carved files |
| A8 | `ext_signature_mismatch` | 0/1 | File extension does not match the type identified by the file signature | manifest | ⚠ |
| A9 | `byte_entropy` | float | Shannon entropy of file bytes (0–8) | script | |
| A10 | `has_copy_elsewhere` | 0/1 | Another exhibit on a *different* device has the same SHA-1 (or ssdeep ≥ 90) | manifest | Binary so it does not depend on how many devices a case imaged |
| A11 | `off_hours_activity` | 0/1 | Any of the file's created, modified or accessed times fall outside 08:00–18:00 in the case's local time zone (read from the system registry) | MFTECmd / registry | Genuine NaN for carved files |
| A12 | `recency_pct` | float 0–1 | Percentile rank of the file's latest timestamp within its own case (1 = most recent) | MFTECmd | ⚠; percentile so cases of different length (CFReDS ~4 days, M57 ~4 weeks) are comparable; genuine NaN for carved files |

## Group B — User activity (all exhibits; 0 when no trace is found)

| # | Feature | Type | Definition | Source | Notes |
|---|---|---|---|---|---|
| B1 | `open_count` | int | Number of LNK (shortcut) files pointing to this file (matched by path, or name + size) | LECmd | LNK only, on every dataset: Jump Lists exist only from Windows 7, so using them would make the feature mean different things across cases |
| B2 | `opened_from_removable` | 0/1 | Any LNK target for this file is on a removable or optical drive | LECmd | LNK only, as B1 |
| B3 | `was_renamed` | 0/1 | NTFS change journal (`$J`) contains a rename event for this file where the name stem or extension changes, excluding application save patterns (temporary-file swaps such as `~WRL*.tmp`, `~$*`, `*.tmp`) | MFTECmd (`$J`) | ⚠; Office "safe save" renames temp files on every save, so unfiltered rename events would fire on ordinary edits; unavailable NaN on FAT/exFAT/UDF devices and where the journal is disabled (default on Windows XP) |
| B4 | `in_burn_staging` | 0/1 | File present in the OS's CD-burn staging area (Windows 7/Vista: `AppData\Local\Microsoft\Windows\Burn\Burn`; XP: `Local Settings\Application Data\Microsoft\CD Burning`) | manifest | ⚠; path mapped per OS version |

## Group C — Document content (documents only; structural NaN for images)

| # | Feature | Type | Definition | Source | Notes |
|---|---|---|---|---|---|
| C1 | `kind_word` | 0/1 | Word-processing document (doc, docx, odt, rtf) | signature | One-hot (C1–C5); OpenDocument formats included because the M57 machines use OpenOffice |
| C2 | `kind_sheet` | 0/1 | Spreadsheet (xls, xlsx, ods, csv) | signature | |
| C3 | `kind_slides` | 0/1 | Presentation (ppt, pptx, odp) | signature | |
| C4 | `kind_pdf` | 0/1 | PDF | signature | |
| C5 | `kind_text` | 0/1 | Plain text | signature | |
| C6 | `token_count_log` | float | log10(number of word tokens + 1) | text extraction | Genuine NaN if extraction fails |
| C7 | `text_entropy` | float | Shannon entropy of the token distribution | text extraction | |
| C8 | `numeric_density` | float | Share of tokens that are numbers or currency values | text extraction | |
| C9 | `sensitivity_term_rate` | float | Matches per 1,000 tokens against a fixed DLP lexicon (confidential, proprietary, internal, restricted, …), defined from the literature before looking at the data | text extraction | ⚠; lexicon file is versioned |
| C10 | `nlp_sensitivity_score` | float 0–1 | Zero-shot classifier probability that the text is "confidential business information" (pretrained NLI model, first 512 tokens) | NLP model | The NLP → named-feature translation (contribution C2) |
| C11 | `internal_fs_time_gap_days` | float | Document-internal creation date (OOXML `core.xml`, OLE summary info, or ODF `meta.xml`) minus file-system creation date, in days | script + MFTECmd | ⚠ (seed files come from Govdocs1, so their internal dates are older); can be negative; genuine NaN if either is missing |

## Group D — Image content (images only; structural NaN for documents)

| # | Feature | Type | Definition | Source | Notes |
|---|---|---|---|---|---|
| D1 | `exif_stripped` | 0/1 | JPEG/TIFF with no EXIF block | exiftool / Pillow | Structural NaN for formats that do not carry EXIF (PNG, GIF, BMP) |
| D2 | `ocr_text_chars_log` | float | log10(characters recognised by OCR + 1) | Tesseract | |
| D3 | `cnn_doc_likeness` | float 0–1 | Pretrained vision model (CLIP zero-shot) probability that the image is a document, slide or screenshot rather than a photograph | vision model | The CNN → named-feature translation (contribution C2) |
| D4 | `is_thumbnail_cache_entry` | 0/1 | Image extracted from an OS thumbnail cache (Vista/7: `thumbcache_*.db` in the user profile; XP: per-folder `Thumbs.db`) | thumbnail parser | Both formats parsed |

**Total: 31 features** (A 12, B 4, C 11, D 4).

## Transferability (CFReDS → M57)

The model is trained on CFReDS (Windows 7) and tested once on M57 (Charlie: Windows XP; Terry: Windows Vista). Every feature must mean the same thing on both.

### Availability matrix

A = available, same source · M = mapped (different artefact or path, same meaning) · U = unavailable (unavailable NaN) · 0 = applies, value is 0 by definition

| Feature | CFReDS PC (Win 7, NTFS) | CFReDS USB / CD (exFAT, FAT32, UDF) | M57 Charlie (XP, NTFS) | M57 Terry (Vista, NTFS) |
|---|---|---|---|---|
| A1–A6, A8, A9 | A | A | A | A |
| A7 `in_user_space` | A | A | M (`Documents and Settings`) | A |
| A10 `has_copy_elsewhere` | A | A | A | A |
| A11 `off_hours_activity` | A | A | M (case time zone) | M (case time zone) |
| A12 `recency_pct` | A | A | A | A |
| B1, B2 (LNK) | A | A (via the PC's LNK files) | M (XP `Recent` folder) | A |
| B3 `was_renamed` | A | U (no change journal) | U unless the journal is found enabled | A (check per image) |
| B4 `in_burn_staging` | A | 0 | M (XP staging path) | M (check path) |
| C1–C10 | A | A | A (incl. ODF) | A (incl. ODF) |
| C11 `internal_fs_time_gap_days` | A | A | M (ODF `meta.xml`) | M (ODF `meta.xml`) |
| D1–D3 | A | A | A | A |
| D4 thumbnail cache | A | 0 | M (`Thumbs.db`) | A |

Confirm every U and M cell against the actual images during extraction and update this table.

### Rules

1. **Define features by behaviour, not by artefact.** One extractor per OS family produces the same named feature (dependency injection: the extractor is chosen per image).
2. **Use the artefact every version has**, even when a richer one exists on CFReDS (LNK, not Jump Lists).
3. **Make case-dependent scales comparable**: percentile ranks within the case (`recency_pct`) and binary flags (`has_copy_elsewhere`), not raw hours or counts.
4. **Let the model see unavailable values during training.** CFReDS already contains real unavailable NaNs (`was_renamed` on the USB and CD images). Additionally: (a) randomly mask transfer-risk features (B3, B4, D4, C11) in a share of CFReDS training rows, and (b) train a second model on only the features available on all four device types. Report both on M57.
5. **Freeze schema, extractors, model and threshold before any M57 extraction.** Nothing is tuned afterwards.
6. **Check distribution shift after the freeze**, for interpretation only: train a classifier to separate CFReDS background rows from M57 background rows (adversarial validation; features only, no labels). Features it relies on most are flagged as shifted in the results discussion. It must not be used to change features, or rule 5 is broken.

### Sentinel encoding (proposal: record the decision in PROGRESS.md)

ShaRP (`xai-sharp` 0.1.1) rejects NaN, so every NaN is converted to a sentinel at the schema boundary. One sentinel for all three kinds of missingness would make the model and the explainer treat them as the same thing. Proposed codes, chosen outside every feature's natural range (C11 can be negative, so −1 is unsafe):

| Missingness | Code |
|---|---|
| Structural (feature does not apply to this modality) | −999 |
| Genuine or unavailable (feature applies but has no value) | −998 |

`validate_schema` should assert that no natural value falls at or below −900.

### Known coverage gap

Charlie's exfiltration in M57 hides data in a JPEG (`astronaut1.jpg`) by steganography. No v1 feature detects steganography, so a low rank for that exhibit is reported as a coverage limit of the schema, not as a model failure.

## Considered and excluded

| Candidate | Reason for exclusion |
|---|---|
| Seed-file hash match | This *is* the label (label protocol); including it leaks the answer |
| File names, path tokens, raw timestamps | Leak scenario specifics (for example "Secret Project Data") rather than generic signals |
| `author_mismatch` (document author ≠ account owner) | Seed files come from Govdocs1, so their author fields almost always mismatch; this is a dataset-construction artefact rather than a forensic signal |
| `exif_present` | Redundant with `exif_stripped` |
| `dims_log`, `aspect_ratio` (former D5, D6) | Removed in v1.2. Serhal & Le-Khac (2021) do use X/Y resolution, mainly to separate thumbnails and icons from user content; PRISM already filters tiny images before ranking, so not restored |
| TF-IDF vectors, BERT embeddings | Thousands of unnamed dimensions cannot carry named pairwise explanations; a similarity-to-suspicious-corpus score needs the labels to build, so it leaks them |
| PRNU camera fingerprints, object detectors (weapons, drugs), image captions | Built for other crime types (source-camera attribution, contraband), not insider data theft |
| SIFT keypoint matching | Matches thumbnails to screenshots; not a suspiciousness signal |
| Email-attachment and cloud-upload links | Requires PST and Google Drive parsing; deferred past the PoC |
| Steganography indicators | Not present in CFReDS; revisit for M57 (Charlie) |

## Citations

Every feature needs a literature justification before it appears in the thesis. University rule: sources dated before 2020 are used only when foundational, and each one is marked as such. Status: **Confirmed exists** = the work was found and its relevant content corroborated by a second source; **Plausible** = real work, relevant claim still unchecked. Nothing is "Verified" until you have read the original and found the passage.

### Primary sources (2020 or later)

| Feature(s) | Source | Status | Note |
|---|---|---|---|
| Metadata-driven triage overall; A7, A12, D1 | Serhal & Le-Khac (2021), *Machine learning based approach to analyze file meta data for smart phone file triage*, FSI: Digital Investigation (DFRWS USA) | **Checked in PDF** | 12 base features (Sec. 3.7) include `Delta Apprehended (Days)` (seizure date minus modified date → precedent for A12), `EXIF Flag (existence of EXIF data)` (→ D1), path depth and file path (→ A7), X/Y resolution. Real data: 1,998,950 files from 12 Android phones in terrorism cases, expert-labelled, 6% interesting. Missing data imputed (contrast for RQ3). Shows accuracy is misleading at 6% prevalence (a dummy all-negative classifier scores 94%) |
| Metadata features in ML forensics (review) | Dunsin et al. (2024), review of AI/ML in digital forensics and incident response | In your literature | Cite for the landscape; cite primaries it reviews only after reading them |
| A5, A6, B2, A10 | SEI/CERT (2022), *Common Sense Guide to Mitigating Insider Threats*, 7th ed. | Confirmed exists | Data egress points incl. removable media; find the exact passage |
| A2, A8, B3 (anti-forensics) | *Systematic Review: Anti-Forensic Computer Techniques* (2024), Applied Sciences 14(12):5302 | Confirmed exists | Data hiding, deletion, trail obfuscation categories |
| A8 (data hiding) | *Data hiding in file systems: current state* (2025), Forensic Science International: Digital Investigation (Fraunhofer FKIE) | Confirmed exists | File-system data hiding survey and dataset |
| B1, B2, B3, C11 | Palmbach & Breitinger (2020), *Artifacts for detecting timestamp manipulation in NTFS on Windows and their reliability*, FSI: Digital Investigation 32 | **Checked in PDF** | $UsnJrnl, LNK (target timestamps, volume serial), prefetch, event logs; no single artefact survives active wiping, so correlate several. Cite for artefact reliability, not for insider theft |
| B3, C11, A12 | Oh, Lee & Hwang (2024), *Forensic detection of timestamp manipulation for digital forensic investigation*, IEEE Access 12 | In your notebook | Journal-based detection most effective; file system tunneling (name reuse within 15 s inherits creation time) causes false positives if unfiltered |
| A3, A8 | Mittal et al. (2021), FiFTy | Plausible | Content-based file type identification |
| A9, C6–C9 | ForensiQ (Tamilselvi, 2025); Ko & Kim (2026) | In your literature | Align C7 to character entropy if citing ForensiQ |
| C10, D2 | Shill (2026) | Confirmed in your PDF | Zero-shot DeBERTa-v3; OCR text |
| D3 | Philip et al. (2026); Li & Liu (2023) | In your literature | Li & Liu is conceptual |
| D4 | Shang et al. (2025), Thumb | Confirmed in your PDF | Thumbnails as evidence only |

### Pre-2020 sources (foundational only)

| Feature(s) | Source | Why foundational |
|---|---|---|
| A2, A3, file-system metadata | Carrier (2005), *File System Forensic Analysis* | The standard reference on file-system forensics |
| A7 | Rogers et al. (2006), *Computer Forensics Field Triage Process Model* | The founding field-triage process model; check it prioritises user profiles |
| Schema design | McClelland & Marturana (2014), crime state vectors | Seminal ML triage on named file/metadata variables, already in your review |
| Metadata-based file prioritisation | Du & Scanlon (2019), ARES | First supervised metadata-based prioritisation of file artefacts; borderline (2019), pair with Serhal & Le-Khac (2021) |
| A10 | Roussev & Quates (2012), sdhash on M57 | Precedent on the M57 corpus itself |
| A8, USB | Toraskar et al. (2019), IEEE IBSSC | Borderline (2019); D1 now covered by Serhal & Le-Khac (2021), so likely droppable |
| A11 | CERT Guide to Insider Threats (2012): IP theft usually in business hours | Check whether the 2022 7th edition repeats it; if so, cite that instead |

Replaced and no longer needed: Al Fahdi et al. (2016), Marrington et al. (2011), Chabot et al. (2014), Carvey (2018).

**Do not cite (attributions that could not be traced):** Carrier (2005) for LNK files or extension mismatch; Quick & Choo for LNK analysis, staging folders or "forensic relative strength scoring"; Shang et al. (2025) for carving or EXIF stripping; Garfinkel et al. (2010) for carving; Bharath Bhushan & Metilda Florance (2022). Anything known only "as reviewed in" another paper stays secondhand until you read the original.

## Change log

| Version | Date | Change | Reason |
|---|---|---|---|
| 1.0 | 2026-11-23 | Initial frozen schema | — |
| 1.1 | 2026-11-30 | `copy_count` → `has_copy_elsewhere`; `hours_before_acquisition` → `recency_pct`; B1/B2 from LNK only; B4 and D4 defined per OS; ODF metadata added to C1/C11; time zone for A11; transferability section, availability matrix, third NaN kind and sentinel codes added | Make every feature mean the same on CFReDS (Win 7) and M57 (XP/Vista) before implementation starts |
| 1.2 | 2026-11-30 | Removed D5 `dims_log` and D6 `aspect_ratio`; citations table rebuilt with source status, post-2020 sources prioritised (university rule); literature approaches not adopted added to exclusions | No literature support for image dimensions as indicators; defensibility |
| 1.3 | 2026-11-30 | B3 `was_renamed` restricted to renames that change name stem or extension, excluding application save patterns | Office safe-save and file system tunneling create rename events on ordinary edits (Oh et al., 2024 on tunneling) |
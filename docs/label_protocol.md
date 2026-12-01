# PRISM Label Protocol, version 1

Status: written 1 Dec 2026, before any exhibit was labelled. The rules below are applied by `src/labels/make_labels.py`. Any change after labelling starts goes in the change log with a reason.

## 1. What gets a label

One label per exhibit. An exhibit is one file recovered from a disk image (documents and images in the PoC, email messages from January). Exhibits are selected by the extraction filter in the feature pipeline. The filter never looks at labels, and labels never look at feature values.

## 2. Sources of truth

| Source | What it provides |
|---|---|
| NIST CFReDS Data Leakage Case answer key (`leakage-answers.pdf`, dated 23 July 2018) | The scripted suspect behaviour: timeline (Section 3) and answers to the investigative questions (Section 6) |
| Seed reference set (`data/labels/seed_hashes.csv`) | SHA-1 of the 20 unique `secret_project` documents and the 17 `shared_data` documents, verified against NIST's `seed_file_hash_values.tsv` on 1 Dec 2026 (39 of 39 matched) |

Question numbers cited below come from the answer key. Check each one against the PDF while labelling.

## 3. Grades

| Grade | Meaning |
|---|---|
| 2 | Leaked material: a copy of one of the 20 confidential seed documents, wherever it is found and whatever it is called |
| 1 | Contextual: an artefact of a suspect action documented in the answer key that is not itself leaked material |
| 0 | Background: not connected to the scripted incident |

## 4. Rules, applied in order (first match wins)

**R1, grade 2, hash match.** The exhibit's SHA-1 equals the SHA-1 of a `secret_project` seed file. `key_ref` = `seed:<file name>`.

**R2, grade 2, confirmed partial or altered copy.** The exhibit is a candidate when its ssdeep similarity to a `secret_project` seed file is 50 or more, or when its path and name match a disguised file named in the rename answer (Q23) or a per-device file list (Q53, Q55, Q56). A candidate becomes grade 2 only after a manual check against that answer, recorded in `notes`. Carved files from the CD-R (Q56 marks some as partial) are the expected case.

**R3, grade 0 confirmed, shared data.** The exhibit's SHA-1 equals the SHA-1 of a `shared_data` file. `key_ref` = `shared:<file name>`.

**R4, grade 1, documented suspect activity.** The exhibit is listed in `data/labels/grade1_manual.csv` with the answer-key section or question that documents it and a one-line reason. Candidate categories, all to be confirmed against the key:
- emails between the suspect and the conspirator (Q21, deleted emails Q45)
- traces of the leakage and anti-forensics web searches (Q16, Q17)
- CD-burn staging traces (Q34)
- thumbnail-cache images of the confidential slides (Q39)
- decoy files and wiped temporary images used during anti-forensics (Q52, Q57)

**R5, grade 0 presumed.** Every other exhibit. These are background because the key does not connect them to the incident. That is an assumption, so these rows carry `label_basis = presumed` and are sampled in the validation.

If one exhibit matches more than one rule, the earlier rule wins (a seed copy that is also an email attachment is grade 2).

## 5. Output: `data/labels/labels.csv`

| Column | Content |
|---|---|
| `exhibit_id` | Same id as `manifest.csv` and `features.csv` |
| `grade` | 0, 1 or 2 |
| `group_id` | The seed file name for grade 2 copies (copies with the same SHA-1 share one group), the shared file name for R3 rows, the exhibit id otherwise |
| `label_rule` | R1 to R5 |
| `key_ref` | Answer-key question or section, or `seed:` / `shared:` reference |
| `label_basis` | `confirmed` (R1 to R4) or `presumed` (R5) |
| `notes` | Manual check results for R2, anything unusual |

## 6. Independence rules

- Labels are produced from the answer key and the reference hashes only.
- Features are computed without labels. No feature may use the seed hashes, the answer key, file paths that name the project, or any column of `labels.csv`.
- The keyword lexicon (`docs/sensitivity_keywords_v1.txt`) was committed before the seed files were opened.

## 7. Validation by independent annotators

- A blind, stratified sample of 60 to 100 exhibits, weighted towards grade 1 and `presumed` grade 0 rows, where interpretation is involved.
- Annotators get: the grade definitions, a one-page scenario summary without the answer key, and a plain-language description of each technical artefact (for example, what a shortcut file or a thumbnail-cache entry is). They do not see the answer key or these labels.
- A calibration round of 5 to 10 items, discussed and excluded from the results.
- Agreement reported as weighted Cohen's kappa against these labels, and between annotators if there are two.
- Annotator role, experience and training are recorded for the thesis.

## 8. M57-Patents (test case)

The same grades and rules apply, with these sources:
- Primary case, insider data theft: Charlie's corporate espionage key (instructor packet).
- Secondary case, insider asset theft: Terry's theft key, reported separately and never pooled with Charlie.

The M57 keys describe themselves as basic rather than comprehensive coverage, so more rows will be `presumed`, and a larger share of annotation goes to M57. Labels for M57 are produced only after the CFReDS model, schema and threshold are frozen.

## Change log

| Version | Date | Change | Reason |
|---|---|---|---|
| 1 | 2026-12-01 | Initial protocol | Written before labelling |

# CFReDS data preparation

This document describes how the CFReDS Data Leakage Case images become one table of labelled exhibits split into folds. Three scripts do the work, run from the repository root in this order.

| Step | Script | Output |
|---|---|---|
| 1 | `scripts/build_manifest_cfreds.py` | `data/processed/cfreds/manifest.csv`, one row per exhibit |
| 2 | `scripts/make_labels_cfreds.py` | `data/labels/cfreds_labels.csv` and `data/labels/cfreds_r2_candidates.csv` |
| 3 | `scripts/assign_folds_cfreds.py` | `data/processed/cfreds/folds.csv` |

## 1. Evidence and export

The PC image (E01 to E04) and the three removable media images (RM#1, RM#2, RM#3) were checked against the SHA-1 values NIST publishes. RM#3 is a CD-R with a UDF file system that Autopsy cannot parse. A raw copy was made with FTK Imager and its files were recovered by carving with PhotoRec. All hashes are in `docs/acquisition_log.md`.

The four sources were loaded into one Autopsy 4.23.1 case with the time zone set to America/New_York. The file list was exported with Generate Report (Files, Text), which covers every source in one file. Emails, web history, web downloads, web searches, recent documents, USB devices and extension mismatches were exported as CSV from the results tables. The exports are kept in `data/extracted/cfreds/`, which is excluded from Git because the file report alone is about 59 MB. The manifest uses the file report, emails, web history and web downloads.

## 2. Export problems and how each is handled

### File times

The file report prints times in the zone of the computer that ran Autopsy (IST, UTC+05:30) and not in the zone set for the case. The script reads the zone printed after each time and converts everything to UTC.

### Internet Explorer and Edge times

Autopsy exports the records of these two browsers 05:30 earlier than the answer key. The search "file sharing and tethering" is exported as 08:37:58 EDT, while the key records it at 14:07:58. The script adds 05:30 to every record from these two analysers and sets `time_corrected`, so the 1,447 affected rows can be traced. Chrome times are left alone.

### Search words

When a user types a new search on a Google results page, the address keeps the old words in the query string and puts the new ones after the `#`. Autopsy reads only the first `q=` and so reports the earlier search. The script parses the full address and prefers the words after the `#`. One record that Autopsy reports as "information leakage cases" is in fact a search for "intellectual property theft".

### Embedded parts of Office files

Autopsy unpacks documents and lists their images and XML parts next to real files. Any entry whose path passes through another file is dropped, which leaves only the document itself.

### Disguised files

The suspect gave confidential documents unrelated names and extensions on the removable media, for example `my_favorite_cars.db`, `winter_storm.amr` and `landscape.png`. A single list of ignored extensions would remove some of this evidence. The list is therefore applied to the PC only, where such extensions do belong to system files.

### Entries that are not files

Unallocated space chunks (`Unalloc_...`), volume label entries, slack space, alternate data streams and file-system files whose names begin with `$` are dropped.

## 3. Scope rules

Everything on RM#1, RM#2 and RM#3 is kept once the entries above are removed. On the PC, a file is kept only when it is in one of these places:

- the suspect's profile (`/Users/informant/`), leaving out `AppData`, which mostly holds application caches
- the CD burn staging folder, which is inside `AppData` but holds files the suspect prepared for burning
- the Recycle Bin
- the carved files

The image modality is out of scope. Files with image extensions stay in the manifest with `needs_type_check` set, because some are disguised documents. There are 284 of them. Their real type is decided from the file signature in the feature step.

## 4. Resulting exhibits

| Type | Source | Count |
|---|---|---|
| File | PC | 1,381 |
| File | RM#1 | 13 |
| File | RM#2 | 103 |
| File | RM#3 | 15 |
| Email | PC | 14 |
| Web search | PC | 55 |
| Web visit | PC | 1,512 |
| Web download | PC | 5 |
| Total | | 3,098 |

Each exhibit gets an id made from a hash of its identifying fields, so running the script again gives the same ids.

## 5. Labels and folds

The rules are defined in `docs/label_protocol.md`. They give 66 exhibits grade 2, 75 grade 1 and 2,957 grade 0. The grade 2 files cover 18 of the 20 unique confidential seed documents. No copies of `final_meeting.pptx` or `pricing_decision.xlsx` were found on the drives. No file matched a `shared_data` seed either, so every grade 0 label is presumed and none is confirmed by hash. The part of R4 for pages opened from a key search gives no labels, because Autopsy's referrer field repeats the page address.

Two carved copies of `progress_#3.doc` carry a seed name but do not match its hash. They stay at grade 0 until the manual check required by rule R2 is done.

Folds are made with stratified group k-fold, 5 folds repeated 5 times with seeds 42 to 46. Copies of one seed document share a group, and so do duplicate records of one search and the messages of one email thread. Each fold holds 591 or 592 grade 0, 15 grade 1 and 13 or 14 grade 2 exhibits. The script stops with an error if an exhibit is missing from a repeat or a group is split.

## 6. Carved files and shortcut risk

Carving recovers content without file-system metadata. Of the 1,512 files, 1,439 are carved, and exactly those files have no created, modified or accessed time. A missing file time and `is_carved` are therefore the same signal in this dataset.

| Files | Grade 0 | Grade 1 | Grade 2 | Share at grade 2 |
|---|---|---|---|---|
| Not carved | 44 | 2 | 27 | 37.0% |
| Carved | 1,400 | 0 | 39 | 2.7% |

A file that is not carved is about 14 times more likely to be grade 2. Used alone to separate grade 2 from the other files, `is_carved` gives an AUC of 0.69, below the 0.95 limit set for the shortcut check in `docs/benchmark_plan.md`. Most of the effect comes from where the files were found. The PC holds 1,362 carved files and only 14 of them are grade 2. Within the PC the AUC is 0.49 and within RM#2 it is 0.60, while on RM#1 no file is carved and on RM#3 every file is.

Two other properties separate the grades more strongly. Whether a file was on removable media gives an AUC of 0.87. Having an Office extension also gives 0.87, since 49 of the 61 such files are grade 2. Counting how many of these two hold gives 0.98. A model could reach a high score this way without using the suspect's behaviour. The single-feature check would not catch that, so the ablations should also remove `is_carved`, the device features and the features that exist only for documents, first separately and then together.

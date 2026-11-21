# Week 4 Data Quality and Bias Report: ReliefOps QA

Author: A24AI0052 | Date: 2026-11-22 | Scope: Topic 3 Pathway A (PDF), prepared corpus S01 to S04

Labels used: **Observed** (checked on the data), **Inferred risk** (plausible, not proven), **N.V.** (Not Verified).

## 1. Project and Data Overview

ReliefOps QA is a retrieval-augmented question-answering assistant for disaster relief volunteers in Malaysia. It answers non-clinical questions about shelters (PPS), supplies and volunteer coordination from approved documents, cites its sources, abstains when evidence is missing, and refuses medical diagnosis and rescue dispatch requests by redirecting to 999.

| Item | Detail |
| --- | --- |
| Topic 2 requirements audited | **FR3 / RAI4** (every document-grounded answer needs a verifiable source reference, so each record needs a valid `source` and `page`). **FR1 / FR2 / NFR2** (answers must match the approved sources, so the prepared text must be accurate, complete and not misleadingly duplicated). |
| Topic 3 pathway | Pathway A (PDF). Page-aware paragraph chunks of at most 500 characters. |
| Audited outputs | Part C: `data/pipeline_v1/documents_s01` to `documents_s04/prepared_text.jsonl` with the `pipeline_manifest.json` in each folder. Part B reference: `data/processed/` and `data/week3_manifest.json`. S03 and S04 prepared text is held in a private location (not in this repository); the repository holds `data/processed/restricted_sources_summary.json`. |
| Sources | S01 MKN Directive No. 20 (1997, public); S02 NADMA PPS guideline for COVID-19 (public, date N.V.); S03 Arahan NADMA No. 1: Dasar dan Mekanisme Pengurusan Bencana Negara (1 August 2024, publicly accessible, marked TERHAD); S04 JKM Peraturan Tetap Operasi Pengurusan Bencana (2018 amendment, used with permission). |
| Population and sample | Population: 982 chunk records (S01 139, S02 19, S03 638, S04 186). Automated rules were run on all 982. A 15-chunk sample was inspected: 6 chosen on purpose (known problem cases) and 9 chosen at random by source (`random.seed(42)`, minimum 120 characters). |
| Limitations | The sample is small and not representative of the whole corpus. Coverage counts are keyword based and do not judge relevance. S03 and S04 text is not shared in the repository, so reviewers cannot repeat the checks on them without the PDFs. The accuracy comparison covered 8 of the 15 inspected chunks (record IDs S01-p003-01, S01-p007-05, S02-p004-01, S03-p029-12, S03-p031-09, S04-p012-02, S04-p073-01 and S04-p050-03). |

## 2. Five-Dimension Quality Scorecard

| Dimension | Finding | Evidence | Impact | Decision |
| --- | --- | --- | --- | --- |
| Completeness | All 982 records have non-empty `source`, `page`, `source_sha256` and `text`. Contents, form and annex pages were excluded: S01 24 of 26 pages kept, S02 5 of 5, S03 70 of 80, S04 48 of 88. Content on excluded S04 and S03 pages is unverified. | Observed on 982 records; Cell 5A1 output. | Citation fields exist (FR3). A needed procedure on an excluded page would be missing (FR1, FR2). | Warning |
| Consistency | Schema is uniform (nine keys, one processing label, one hash per source, `record_id` matches source, page and chunk index). The PDF page index does not match the printed page in S03: records for PDF pages 22 and 23 both contain text from printed pages 10 and 11. | Observed on 982 records and on the S03 PDF. | A citation by PDF page may not match the page a volunteer finds (FR3, RAI4). | Warning |
| Accuracy | In a manual comparison against the source PDFs, all 8 sampled chunks matched the source text (8 of 8 Match, 0 Minor, 0 Error). The sample covers all four sources but is small and was not drawn at random from the whole corpus. | Observed: author's manual comparison of S01-p003-01, S01-p007-05, S02-p004-01, S03-p029-12, S03-p031-09, S04-p012-02, S04-p073-01 and S04-p050-03 against the PDFs. | No extraction errors were found in the sample, so the cleaning rules show no sign of altering content (FR1, NFR2). The result cannot be generalised to all 982 records. | Pass (sample of 8) |
| Timeliness | S03 is dated 1 August 2024 (confirmed from the published PDF) and states that it cancels and replaces Arahan MKN No. 20 (Semakan Semula, 30 March 2012) (S03-p012-03), so S01 (1997, 139 records) is outdated. S02 is COVID-19 specific (19 records flagged `covid_era`, 14 flagged `covid_health`). Both are flagged, not deleted. Publication date of S02: N.V. | Observed in S03-p012-03 and in record flags; S03 date checked on the published PDF. | Outdated or pandemic-specific steps could be returned as current guidance (FR1, RAI1). | Warning |
| Uniqueness | 302 records are duplicates within S03 (47.3% of S03 records, 30.8% of all records). Unique S03 chunks: 336 of 638. Three S04 chunks repeat S03 wording. | Observed on 982 records (normalised text comparison). | Duplicates can fill the top 3 retrieval results and lower precision@3 (NFR2). | Review (defect) |

## 3. Validation Findings

| Rule | Condition | Tested | Result | Action |
| --- | --- | --- | --- | --- |
| V1 (FR3, RAI4) | Every record has a non-empty `source`, an integer `page` from 1 to the PDF page count, a 64-character `source_sha256`, non-empty `text` and a unique `record_id`. | 982 | 982 pass, 0 fail | Hard fail if violated. Passed. V1 checks that `page` is valid, not that it equals the printed page. |
| V2 (NFR2, Week 3 transformation risk) | Within each source, no two records have identical normalised text (whitespace collapsed, lower case). | 982 | 680 pass, 302 fail, all in S03 (example: S03-p023-01 repeats S03-p022-01) | Review, then quarantine the duplicates (keep the lowest page) before indexing. |

## 4. Duplicate, Anomaly and Coverage Findings

**Duplicates (Observed).** The 302 S03 duplicates occur on consecutive PDF page pairs (for example pages 22 and 23). The printed pages 10 and 11 of S03 appear as separate pages in the PDF, yet the text of both appears on both PDF pages, which suggests that the text layer of each page contains both facing pages (Inferred). After removing the 302, 680 chunks remain. Globally unique chunks across all sources: 677.

**Exceptions that are not defects.** Three S04 chunks (S04-p028-02, S04-p029-01, S04-p029-02) repeat S03 role text; this is legitimate reuse across documents and they are kept with a warning. Ten chunks have fewer than 50 characters (S03 nine, S04 one), for example S03-p042-06, which is a heading fragment; they are kept for review. One chunk exceeds 500 characters (S02-p004-01, 1,139 characters) because the flowchart page was kept whole by design.

**Coverage of two required categories** (keyword search on 680 de-duplicated chunks; relevance not judged):

| Category | Expected evidence | Observed evidence / gap | Possible downstream effect |
| --- | --- | --- | --- |
| PPS registration and operation (FR1) | Procedures for registering evacuees and operating a PPS. | 117 chunks mention PPS or evacuation-centre terms (S01 5, S02 18, S03 20, S04 74); S04 supplies 63%. All S02 records are COVID-era. | Answers rely mostly on S04 (2018 amendment) and S02 (COVID-era), so general PPS questions may return COVID-specific steps. |
| Supply handling and triage categorisation (FR2) | Guidelines for handling and distributing supplies, and supply triage categories. | Supply terms appear in 91 chunks (S01 7, S02 1, S03 41, S04 42). Triage appears in one clear chunk (S03-p058-05), about medical triage, not supply categories. Supply triage categories: not found, N.V. pending manual check. | Triage questions may have no evidence and should trigger abstention (FR4). The medical triage chunk could conflict with the FR5 refusal rule if retrieved. |

## 5. Bias Assessment

**Pipeline-induced bias (main risk).** Preparation decision: page-aware extraction without de-duplication, with contents, form and annex pages excluded. Data skew: S03 is 65% of raw records but 49% of unique chunks (336 of 680), and 40 of 88 S04 pages, including operational forms, were excluded. Potential effect: S03 wording can crowd the top 3 retrieval results, S04 forms cannot be retrieved, and answers may cite S03 where S04 holds more operational detail. Control: de-duplicate before indexing, report the share of each source in later evaluation, and review whether selected S04 forms should be kept.

**Representation (Inferred risk).** Only S01 is in English (139 of 680 chunks, 20%), and it is the superseded 1997 directive. International-terminology queries may therefore match only outdated English content or depend on cross-lingual retrieval, which could create a gap against Malay queries (RAI3). Control: include English equivalents in the evaluation set and measure the gap. This is a risk, not proven unfairness; no system-level fairness claim is made.

## 6. Privacy, Rights and Governance

| Question | Record |
| --- | --- |
| Provenance and version | S01: MKN (1997), SHA-256 begins 1f9b2faf. S02: NADMA, date N.V., begins db47e10e. S03: NADMA, Arahan NADMA No. 1 (1 August 2024, date confirmed from the published PDF), begins cc648944. S04: JKM (2018 amendment), begins f3ec461e. Traced through `data/week3_manifest.json` and each `pipeline_manifest.json`. |
| Rights and permissions | S01 and S02 are public (licence N.V.). S03 and S04 are publicly accessible according to the author. The S03 URL was checked and the document is publicly accessible with the TERHAD label on its pages; the S04 URL could not be checked automatically (N.V.). The author also used both documents with permission from NADMA and the course lecturer; the form of that permission (written or verbal) is **N.V.**. Because S03 is marked TERHAD and the S04 status is unverified, neither text is redistributed in this repository. |
| Privacy and sensitive data | Observed: a scan of all 982 records found 0 email addresses, 0 telephone numbers, 0 twelve-digit identity numbers and 0 URLs. Personal names were not scanned (N.V.). No personal data is needed. The 8 remaining uses of the word "terhad" are ordinary words, not stamps. |
| Consent or collection basis | Not applicable to individuals: the data are institutional documents. The basis for use is the public availability and access permission above. |
| Ongoing maintenance | The project author reviews and corrects the data. Source owners are NADMA, JKM and MKN. Revalidate on a new source version, a permission change, any pipeline change, and before indexing. |

**Safeguards and required actions.** (1) S03 and S04 text is excluded from GitHub through `.gitignore`; only counts, hashes and manifests are committed. (2) Keep written evidence of the S03 and S04 permission in a private location and record its existence, not its content, in the data inventory. (3) Keep a private backup of the S03 and S04 PDFs and prepared text with restricted access. (4) `week2_requirements.md` states that only public documents are used; update it to v1.2 to state that S03 and S04 are publicly accessible according to the author, that S03 carries a TERHAD label, and that both are used with permission.

## 7. Mitigation and Impact on Requirements

| Priority | Improvement | Who and when | Requirements affected | Remaining risk |
| --- | --- | --- | --- | --- |
| 1 | De-duplicate the 302 S03 duplicates (keep the lowest page), add a printed-page reference to citations, re-run the pipeline, V1 and V2, and update counts, manifests and Week 3 documents. | Project author, before the Week 5 index is built. | FR3, RAI4, FR1, NFR2 | Printed-page mapping may need manual correction for some S03 pages. |
| 2 | Confirm manually whether supply-triage guidance exists in S03 or S04 (narrow FR2 or add a source if it does not), and make retrieval and answers use the `superseded` and `covid_era` flags. | Project author, before the Week 5 evaluation set is written. | FR2, FR1, RAI1, FR4 | Keyword counts do not show relevance, so further gaps may be found. |

## 8. Quality-Gate Decision

**GO WITH CONDITIONS** for the Week 3 prepared corpus (S01 to S04, 982 records, Part B and Part C outputs) as input to the coursework retrieval prototype in Weeks 4 and 5. This is not a claim about answer quality or fairness, and it does not approve publishing S03 or S04 text.

**Evidence.** V1 passed on 982 of 982 records. V2 failed on 302 records, all in S03. S01 is superseded by S03 and S02 is COVID-era. Supply-triage content was not found by keyword (one medical triage chunk only). The form of the S03 and S04 permission and the S04 source URL are N.V. Accuracy against the PDFs passed on a sample of 8 chunks (8 of 8 Match), which does not establish accuracy for the whole corpus.

**Conditions before indexing.**
1. S03 is de-duplicated and V2 reports 0 within-source duplicates.
2. After de-duplication, the accuracy spot-check is repeated on a sample of the rebuilt corpus and any Error is corrected.
3. Written permission evidence for S03 and S04 is kept privately and recorded in the inventory.
4. The `superseded` and `covid_era` flags are used in retrieval or in answer text.

**Triggers for re-review.** A new version of any source; a change or withdrawal of permission; any pipeline change; an Error found in the accuracy sample; V2 not at 0 after the fix; or a new source added.

**Residual risks.** Small, non-representative samples (15 inspected chunks, 8 compared with the PDFs); keyword-based coverage; page numbering differences in S03; S02 date unknown; checks on S03 and S04 cannot be reproduced by external reviewers.

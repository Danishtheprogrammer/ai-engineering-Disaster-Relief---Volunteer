# Week 3 Data Inventory

Project: ReliefOps QA | Pathway: A (PDF) | Environment: Google Colab | Pipeline version: week3-v1

## 1. Purpose

This inventory records the real project sources used by the V1 data pipeline. No synthetic practice dataset is used.

## 2. Requirements Served

| Requirement | How the data supports it |
| --- | --- |
| FR1 | Official directives supply the content for grounded answers on shelter operations and volunteer coordination. |
| FR2 | Partly supported. Registration and supply guidance exist, but there are no explicit supply triage categories. |
| FR3 / RAI4 | Every record carries the source file name, source hash and PDF page number, which supports source references. The Week 4 audit found that the PDF page index in S03 can differ from the printed page. |
| RAI3 | The corpus uses different terms for the same concept ("evacuation centre", "PPS", "Pusat Pemindahan"), which tests bilingual and hybrid retrieval. |

## 3. Source Register

| ID | Source | Language | Pages (kept/total) | Characters kept | Access | SHA-256 |
| --- | --- | --- | --- | --- | --- | --- |
| S01 | MKN Directive No. 20 (1997) | English | 24/26 | 52,722 | Public | 1f9b2faf796291454d741a1b7d66abd3cebf7ed3132f2bef7ecda675ac336ee4 |
| S02 | NADMA Garis Panduan PPS | Malay | 5/5 | 7,423 | Public (nadma.gov.my) | db47e10e04865c87fc6b1489f16d7ba3321cbf081e0919db6dcc7a380cd2aa87 |
| S03 | Arahan NADMA No. 1: Dasar dan Mekanisme Pengurusan Bencana Negara | Malay | 70/80 | 247,001 | Publicly accessible, marked TERHAD, used with permission | cc648944894c2ea079af5eb8fec571d3b349250b55461ecfef4dbf3c1a99c24f |
| S04 | JKM Peraturan Tetap Operasi Pengurusan Bencana (Pindaan 2018) | Malay | 48/88 | 69,601 | Publicly accessible according to the author, used with permission | f3ec461ea3ad3ed0d3495db73e8065ac2a300b57fe66eb90fd6e0cbf61945232 |

### Source details

| ID | Owner | Date or version | URL |
| --- | --- | --- | --- |
| S01 | National Security Council Malaysia (MKN) | 1997 (superseded by S03) | https://aipalync.org/document/national-security-council-directive-no-20-policy-and-mechanism-of-national-disaster-management-and-relief |
| S02 | National Disaster Management Agency (NADMA) | Not stated (COVID-19 period); Not Verified | https://www.nadma.gov.my/images/nadma/documents/PPSCOVID19/Garis_Panduan_PPS.pdf |
| S03 | NADMA, Prime Minister's Department | 1 August 2024 (confirmed from the published PDF) | https://www.nadma.gov.my/images/2024/RujukanDalaman/Arahan_NADMA_No_1.pdf |
| S04 | Department of Social Welfare Malaysia (JKM) | 2018 amendment | https://www.jkm.gov.my/portalassets/jkm/documents/PTO%20Bencana%202018(1).pdf (URL not checked automatically; Not Verified) |

## 4. Inspection Evidence

- S01: the contents pages (1 and 2) are excluded. Typographic ligatures are normalised, and stray "E" characters left by closing quotes are repaired. The directive is flagged `superseded`.
- S02: page 4 is a flowchart and is kept as one whole-page chunk. Pages 1 to 3 describe COVID controls, so the source is flagged `covid_era`.
- S03: "TERHAD" stamps, print artefacts of the form "teks NADMA New.indd N" and page numbers are removed. Contents and divider pages are excluded.
- S04: running page footers are removed. Contents, forms and annexes are excluded by explicit page lists.

## 5. Access and Provenance Caveats

- S01 and S02 are public documents.
- S03 and S04 were used with permission from NADMA and the course lecturer. S03 is publicly accessible but marked TERHAD; the status of the S04 link was not verified automatically. Their text is not redistributed in this repository.
- Raw PDFs and the prepared text of S03 and S04 are excluded by `.gitignore`. Only counts, hashes and manifests are committed.
- The source PDFs and the prepared text of S03 and S04 are stored privately on the author's personal computer.
- Source version and access rights are recorded as "Not verified" in the manifests, which is a prompt for the Topic 4 review. The Week 4 report records the checks made since then.
- Version note: S03 states that it cancels and replaces Arahan MKN No. 20 (Semakan Semula, 30 March 2012), so S01 (the 1997 text) is outdated and its records carry the `superseded` flag.

## 6. Sources Considered and Not Used

| Source | Reason |
| --- | --- |
| RELA Act (Akta 752) | Covers RELA membership and powers. It has no shelter or disaster content. |
| Ministry of Health Disaster Management Plan | About 60 pages are clinical, which conflicts with the non-clinical scope. It carries its own copyright notice. |
| NADMA ETS 8 volunteer slides, slides 53 to 66 | Optional extra (S05). Not part of the executed V1 run. |

## 7. Known Limitations

- S03 produces 65% of all records (638 of 982), which may bias retrieval. The Week 4 audit found that 302 of these records are duplicates, because the PDF text layer repeats facing-page text on consecutive PDF pages. S03 has 336 unique chunks, and its share is about 49% after de-duplication (680 chunks remain, 677 are unique across all sources). De-duplication is planned before indexing; the 982-record output is kept in this version for traceability.
- S01 and S02 contain outdated or COVID-era content. These are flagged, not deleted.
- Sources may give different values for the same procedure (for example food-label times), so answers must cite the source.
- The PDF page number recorded for S03 records can differ from the printed page number.

## 8. Week 4 Audit Reference

The Week 4 data quality and bias audit of this corpus is in `docs/week4_data_quality_report.md` (decision: GO WITH CONDITIONS). Non-sensitive evidence for the restricted sources is in `data/processed/restricted_sources_summary.json`, and the public prepared text (S01 and S02) is in `data/processed/prepared_text_public.jsonl`.

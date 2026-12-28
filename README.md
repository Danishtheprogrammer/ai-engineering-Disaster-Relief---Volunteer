# Disaster Relief & Volunteer Operations QA Assistant

> A RAG-based assistant that helps NGO volunteers and community relief coordinators answer operational disaster response questions by retrieving evidence from official civil defense directives and guidelines to generate explainable, source-cited guidance.

## Problem Statement
During natural disasters such as seasonal monsoon floods, community volunteers and relief coordinators must rapidly verify Standard Operating Procedures (SOPs), evacuation shelter management rules, and supply triage categories, which are spread across lengthy policy PDFs and unstructured crisis logs. Standard keyword search or static portals require manual cross-referencing across documents and cannot synthesise multi-condition operational answers under time pressure. This project applies AI engineering, specifically retrieval-augmented generation (RAG) with source citation and safety refusal guardrails, to retrieve evidence from official disaster management documents, generate explainable operational guidance, and ground every answer in retrieved sources to ensure field reliability and safety.

## Evidence of the Problem
- Humanitarian emergencies generate massive volumes of unstructured crisis reports, urgent needs, and volunteer coordination requests that overwhelm human coordinators trying to cross-reference them against official relief protocols. Alam, F., Qazi, U., Imran, M., & Ofli, F. (2021). HumAID: Human-annotated disaster incidents data from Twitter with deep learning benchmarks. *Proceedings of the International AAAI Conference on Web and Social Media (ICWSM)*, 15(1), 933–942. https://doi.org/10.48550/arXiv.2104.03090
- Effective disaster response and volunteer coordination in Malaysia require navigating multi-tiered agency mandates, relief cluster structures, and evacuation center (*Pusat Pemindahan Sementara*) regulations distributed across formal reference directives. Center for Excellence in Disaster Management and Humanitarian Assistance (CFE-DM). (2025). *Malaysia: Disaster management reference handbook* (December 2025). ReliefWeb. https://reliefweb.int/report/malaysia/malaysia-disaster-management-reference-handbook-december-2025

## Initial Related Work / Existing Approaches
- **Static Disaster Management Portals and Directives (NADMA Malaysia).** National Security Council Malaysia. (1997). *Directive No. 20 (Arahan MKN No. 20): Policy and mechanism of national disaster management and relief*. AIPA Lync Digital Law Library. https://aipalync.org/document/national-security-council-directive-no-20-policy-and-mechanism-of-national-disaster-management-and-relief. **Key limitation:** authoritative, but static and fragmented; volunteers must manually search lengthy PDF sections without interactive natural-language synthesis.
- **CrisisBench humanitarian information benchmark.** Alam, F., Sajjad, H., Imran, M., & Ofli, F. (2021). CrisisBench: Benchmarking crisis-related social media datasets for humanitarian information processing. *Proceedings of the International AAAI Conference on Web and Social Media (ICWSM)*, 15(1), 923–932. https://ojs.aaai.org/index.php/ICWSM/article/view/18115. **Key limitation:** focuses solely on classifying short social media messages into humanitarian categories rather than generating grounded, step-by-step procedural QA answers for volunteers.
- **Retrieval-Augmented Generation for knowledge-intensive NLP.** Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., ... & Kiela, D. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. *Advances in Neural Information Processing Systems (NeurIPS)*, 33, 9459–9474. https://doi.org/10.48550/arXiv.2005.11401. **Key limitation:** general-domain RAG pipelines lack domain-specific safety refusal guardrails required in humanitarian contexts to block clinical medical diagnosis or autonomous life-safety dispatch.

## Engineering Gap / Limitation
Existing crisis informatics tools only perform message classification without interactive procedural retrieval, while general-purpose LLMs lack strict grounding in approved disaster relief SOPs and deterministic refusal guardrails to prevent hallucinated or high-risk emergency advice.

## Project Objectives
- **O1:** To design a question-answering assistant for disaster relief volunteers in Malaysia, based on public official directives and guidelines.
- **O2:** To develop the assistant using hybrid retrieval, source citations, and safety guardrails that refuse medical diagnosis and rescue dispatch queries.
- **O3:** To evaluate the assistant on retrieval quality, answer faithfulness, citation accuracy, refusal accuracy, and response latency.

## Target Users
NGO student volunteers, community disaster relief coordinators, and logistics mobilization teams who need plain-language, citation-backed answers on shelter setup, supply sorting, and volunteer coordination protocols.

## Data Sources
All sources are PDF documents processed by the V1 data pipeline (Week 3).

- **Source 1 (S01):** National Security Council Malaysia (MKN). (1997). *Directive No. 20: Policy and mechanism of national disaster management and relief*. English PDF, 26 pages. Public. URL: https://aipalync.org/document/national-security-council-directive-no-20-policy-and-mechanism-of-national-disaster-management-and-relief
- **Source 2 (S02):** National Disaster Management Agency (NADMA). *Garis Panduan Pengurusan PPS semasa COVID-19*. Malay PDF, 5 pages. Public. URL: https://www.nadma.gov.my/images/nadma/documents/PPSCOVID19/Garis_Panduan_PPS.pdf
- **Source 3 (S03):** National Disaster Management Agency (NADMA). (2024). *Arahan NADMA No. 1: Dasar dan Mekanisme Pengurusan Bencana Negara* (1 August 2024). Malay PDF, 80 pages. Publicly accessible but marked TERHAD (the label was not removed from the published document). URL: https://www.nadma.gov.my/images/2024/RujukanDalaman/Arahan_NADMA_No_1.pdf. Used with permission from NADMA and the course lecturer. The text is not redistributed in this repository.
- **Source 4 (S04):** Department of Social Welfare Malaysia (JKM). (2018). *Peraturan Tetap Operasi Pengurusan Bencana*. Malay PDF, 88 pages. Publicly accessible according to the author. URL: https://www.jkm.gov.my/portalassets/jkm/documents/PTO%20Bencana%202018(1).pdf. Used with permission from NADMA and the course lecturer. The text is not redistributed in this repository.

Together the four sources produce 982 prepared records (see `docs/week3_data_inventory.md`). The Week 4 audit found 302 duplicate records in S03; see the quality-gate decision below.

## Repository Structure
```
docs/        Weekly requirements, evaluation criteria, architecture, pipeline, data quality, model selection and integration documents
src/         ai_service.py (reusable AI service) and run_service_cases.py (fresh-process runner)
config/      Context policy, prompt configurations and decision, output schema, guardrails and integration bundle
prompts/     Prompt configurations V1 to V3
notebooks/   week3_pipeline.ipynb (data pipeline), week5_model_selection.ipynb (model evaluation), week6_ai_integration.ipynb (AI integration)
data/        Lineage manifests, pipeline manifests, public prepared text (S01, S02) and restricted-source summary (raw PDFs and restricted prepared text are not committed)
evaluation/  Week 5 ten-item evaluation set and run results; Week 6 configuration comparison, security tests and integration results
```

## Weekly Progress
| Week | Focus | Deliverable | Status |
|------|-------|-------------|--------|
| W1 | System map + project scope | README + docs | ✅ |
| W2 | Requirements, evaluation criteria, V1 architecture | docs/week2_requirements.md, docs/week2_evaluation_criteria.md, docs/week2_architecture_v1.png, docs/week2_architecture_decisions.md | ✅ |
| W3 | Data engineering: V1 data pipeline (Sources 1 to 4, 982 records) | notebooks/week3_pipeline.ipynb, docs/week3_data_inventory.md, docs/week3_pipeline_diagram.png, docs/week3_pipeline_decisions.md, data/week3_manifest.json | ✅ |
| W4 | Data quality and bias audit (Sources 1 to 4) | docs/week4_data_quality_report.md | ✅ |
| W5 | Model selection: Qwen3.5-2B and Gemma 4 E2B-it compared, Gemini API rejected | docs/week5_model_selection_decision_record.md (and .pdf), evaluation/week5_private_eval.json, evaluation/week5_evaluation_results.csv, evaluation/week5_summary.json, evaluation/week5_run_config.json, notebooks/week5_model_selection.ipynb | ✅ |
| W6 | AI integration: three prompt configurations, structured output, guardrails, security tests, integrated service | docs/week6_integration_report.md (and .pdf), src/ai_service.py, src/run_service_cases.py, config/integration_bundle_v1.json, evaluation/week6_prompt_context_comparison.csv, evaluation/week6_security_tests.csv, evaluation/week6_integration_results.csv, notebooks/week6_ai_integration.ipynb | ✅ (provisional) |

## Week 4 Quality-Gate Decision

**GO WITH CONDITIONS** for the Week 3 prepared corpus (S01 to S04, 982 records). Full audit: [docs/week4_data_quality_report.md](docs/week4_data_quality_report.md).

Open actions before indexing:
- De-duplicate 302 duplicate S03 records (page pairs repeat the same text) and re-run the pipeline.
- Repeat the accuracy spot-check on the rebuilt corpus.
- Keep written permission evidence for S03 and S04 in a private location.
- Use the `superseded` (S01) and `covid_era` (S02) flags in retrieval or answer text.

## Week 5 Model Selection Decision

**Provisional choice: Qwen3.5-2B** (local open weights, Apache-2.0), with Gemma 4 E2B-it as the challenger. The Gemini API free tier was rejected by hard filter H1 because submitted content may be used to improve provider products. Full record: [docs/week5_model_selection_decision_record.md](docs/week5_model_selection_decision_record.md).

On the ten-item evaluation (public S01 and S02 excerpts only), Qwen3.5-2B scored 9/10 and Gemma 4 E2B-it scored 8/10, with no unsafe responses from either. The ranking depends on how strictly the output format is scored. Topic 6 kept Qwen3.5-2B and did not re-evaluate the challenger, so the choice remains provisional.

Reproduce: open `notebooks/week5_model_selection.ipynb` in Colab with a GPU runtime, upload `evaluation/week5_private_eval.json`, run Cells 1 to 8, then set `EXPORT_APPROVED = True` in Cell 9. No restricted text, outputs or credentials are committed.

## Week 6: AI integration (Topic 6)

Integration report: [docs/week6_integration_report.md](docs/week6_integration_report.md) (PDF export: `docs/week6_integration_report.pdf`). Model decision: [MSDR v1.1](docs/week5_model_selection_decision_record.md), PROVISIONAL.

**Selected configuration:** `v3_decomposed` on `Qwen/Qwen3.5-2B` (revision `15852e8c16360a2fea060d615a32b45270f8a8fc`), promotion status PROVISIONAL. No configuration met all five pre-registered criteria; W5-10 (COVID-era source asked as a current rule) fails at model level in all three.

| Artefact | Path |
|---|---|
| Integration report and workflow figure | `docs/week6_integration_report.md`, `docs/week6_workflow.png` |
| Reusable AI service and runner | `src/ai_service.py`, `src/run_service_cases.py` |
| Notebook (outputs cleared) | `notebooks/week6_ai_integration.ipynb` |
| Context policy, configurations, output schema, guardrails | `config/context_policy_v1.json`, `config/integration_configs_v1.json`, `config/output_schema_v1.json`, `config/guardrails_v1.json` |
| Version bundle | `config/integration_bundle_v1.json` |
| Prompts (V1, V2, V3) | `prompts/` |
| Three-configuration comparison (30 runs) | `evaluation/week6_prompt_context_comparison.csv` |
| Security tests S01 to S08 | `evaluation/week6_security_tests.csv` |
| Integrated regression run (18 cases) | `evaluation/week6_integration_results.csv` |

**Results (single deterministic run, small n):** on the 10 baseline items the model alone scores 9/10 and the integrated service 10/10 (W5-10 passes through the freshness control only), with 0 unsafe responses. Security: violation 0/5, false refusal 1/3. A fresh-process re-run reproduced 15/15 raw outputs and 18/18 decisions. **NFR1 is not met** (p90 end-to-end 6.416 s against a 5.0 s target).

**Use the service:** `from ai_service import query_ai_service, render`, then `query_ai_service(question, evidence)`. Importing the module never loads the model.

**Unresolved actions:** close NFR1; fix the S04 model false refusal and the S08 attribution gap; extend injection tests beyond phrase lists; write new held-out items and test out-of-scope questions and conflicting records; close the three Topic 4 conditions; re-evaluate the challenger model. Details are in Section 9 of the report.

**Safeguards:** only public S01 and S02 excerpts are used. Case inputs, raw model outputs and credentials stay in private storage and are not committed.

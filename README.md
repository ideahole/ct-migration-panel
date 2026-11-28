# Reproduction package

Code and data for every number, table, and figure in the paper *Cross-Lingual
Content Migration on Wikipedia: A Recorded-Provenance Panel, a Calibrated
Homogenization Test, and Seven Measurement Traps*.

Every analysis reads only the files in `data/` and runs offline. The scripts
numbered `step1` to `step12` (there is no step 10) rebuild those files from public Wikimedia sources;
see **Rebuilding the data** below.

---

## 1. Requirements

* Python 3.9 or newer
* `numpy` (least-squares partialling and the wild bootstrap in the RQ2 analysis)
* `matplotlib` (figures only)

```
pip install -r requirements.txt
```

No credentials, API keys, or network access are needed for any analysis.

---

## 2. Quick start

```
cd code
python common/estimators.py      # self-test of the citation extractor and estimator
python run_all.py                # every table and figure
```

`run_all.py` takes roughly 15 to 60 minutes depending on the machine, almost all of it in the
bootstraps: the editor-clustered and wild bootstraps of RQ2 (four runs) and
the editor bootstrap of the RQ3 benchmark (4,000 draws, 1,000 for the dynamic
form, for six edition-snapshot cells, seven runs). Set `BOOTS=500 DBOOTS=200`
in the environment for a quick run of RQ3 with wider Monte Carlo error. Output
goes to `results/` as plain text and JSON, and figures to `results/figures/` as
vector PDF. The shipped `results/` files are the ones the paper's numbers were
read from, so a fresh run can be compared with them directly.

---

## 3. What produces what

| Script (environment) | Regenerates |
|---|---|
| `analysis_rq1_panel.py` | Table 2; the redirect shares, the denominator-inflation factor and the machine-translation tag share (Section 3.1); the series of Figure 1 |
| `analysis_release_check.py <older panel>` | the cross-release consistency figures (Section 3.1) |
| `analysis_validation.py` | the citation-pipeline accounting and the top-25 audit that led to the corrected locality rule (Section 4.1) |
| `analysis_locality_audit.py` | Table 3 top block: precision and recall on the top-100 domains, overall, by arm, by period |
| `analysis_rq2_authority.py` | Table 4, Table 5 (180-day columns) and Table 3 bottom block (topic-classifier coverage) |
| `analysis_rq2_authority.py` (`RULE=augmented`) | Table 5, recall-corrected column |
| `analysis_rq2_authority.py` (`SNAPSHOT=creation`) | Table 5, at-creation column |
| `analysis_rq2_authority.py` (`KEEP_REDIRECTS=1`) | trap 3 (redirects kept) |
| `analysis_rq3_benchmark.py` | Table 6, Figure 2, the main row of Table 7, the benchmark displacement range, the annual slopes and the native-arm slopes with and without a trend (Section 5) |
| `analysis_rq3_benchmark.py` (`RULE=augmented`, `DROPDB=1`, `Y0=2016`, `Y0=2017`, `POOL=1`, `UMODE=native`) | the other rows of Table 7 and the robustness figures quoted in Section 5.3 |
| `analysis_descriptives.py` | descriptive figures quoted in the text: creation growth and creation-revision retrieval by cohort (Sections 3.2 and 7), local citations at creation and at 180 days by arm (Section 4.3), single-editor influence on the CT-arm local share and the annual cohort and native-arm local shares (Section 5.3) |
| `analysis_traps.py` | every number in Table 8 and the deletion diagnostic (Section 6) |
| `analysis_enforcement.py` | the revert-rate standardization and ordering check quoted in Section 6 |
| `make_figures.py` | Figures 1 and 2 (`results/figures/fig_panel.pdf`, `fig_benchmark.pdf`) |

Table 1 is notation. `analysis_traps.py`, `analysis_descriptives.py` and
`make_figures.py` read the outputs of the RQ2 and RQ3 runs, so they run last;
`run_all.py` keeps that order.

---

## 4. Layout

```
code/
  common/lib.py            paths, the locality rule, the redirect threshold, the
                           proportional citation cap, list detection, the topic
                           classifier
  common/estimators.py     citation extractor (archive copies of a live URL counted
                           once; Hebrew URL-less publisher templates mapped to
                           their hosts) and within-cell estimator (self-test)
  step1 ... step12         rebuild the data files from public sources (no step 10)
  analysis_*.py            the analyses
  make_figures.py, run_all.py
data/
  migration_panel.csv      census, one row per wiki-month (2015-01 to 2025-12)
  migration_sources.csv    census, one row per wiki-month-source-language
  scan_counters.csv        raw monthly counters behind the census
  samples/                 the exact sampled article lists
  snapshots/
    revisions_<wiki>.csv     creation and 180-day revision identifiers (yearly samples)
    hosts_<wiki>.csv.gz      per-article citation hosts at each snapshot (yearly samples)
    creators_<wiki>.csv      opaque creator code of each yearly-sample article
    we2_features.csv.gz      per-article features and citation hosts at each snapshot
                             (within-editor sample)
  citation_audit.csv       per-edition URL accounting (first-round text samples)
  top_domains.csv          the 25 highest-mass domains per edition (first-round samples)
  domain_labels.csv        hand labels for those 25
  domain_labels_top100.csv hand labels for the 100 highest-mass snapshot domains
  enforcement_strata.csv   mainspace revisions and reverts by editor stratum, 2023
  trap_apparatus.csv, trap_tags.csv, trap_tag_inventory.csv, trap_reverts.csv,
  trap_deletion.csv        2023 apparatus counters behind traps 1 and 2 and the
                           deletion diagnostic
  domain_labels_top100.csv also lists a few domains that left the Turkish top 100
                           after list pages were excluded; the audit uses the
                           current top 100 only
  release_check/           the census as built from an earlier dump release,
                           used only by analysis_release_check.py
results/                   analysis output
PRESPEC.md                 the pre-specification of the within-editor analysis
```

### Column notes

`migration_panel.csv`: `new_pages` counts mainspace page creations
(`event_type=create`, `page_namespace=0`, **and** `revision_parent_id=0`);
`new_articles` counts content articles, i.e. page creations whose creation
revision exceeds 100 bytes (shorter ones are redirects); `translated_articles`
counts content articles carrying the `contenttranslation` revision tag;
`human_articles` and `human_translated` restrict both to creations by
registered, non-bot accounts (the population the samples are drawn from);
`revisions` and `reverted_revisions` are all mainspace revisions and those later
identity-reverted. Source languages that cannot be parsed from the edit comment
appear as `_UNKNOWN_` in `migration_sources.csv`.

`snapshots/`: `creation` is the article's first revision; `age180` is its last
revision saved within 180 days of creation. `arm` is `cx` (created with the
translation tool) or `nat`. A citation is local when its host carries the
edition-associated suffix (`.cat`, `.il`, `.tr`, `.id`), excluding
multinational platform mirrors. Count outcomes use a proportional cap of 20
citations per article (`lib.capped`: local and total are scaled by the same
factor); per-kilobyte densities use uncapped counts. List pages (`is_list`) and
redirects (`creation_bytes` at most 100, or `is_redirect`) are dropped by the
analyses. `topic_cell` is the article's first category without digits;
`topic_cell_catalan_only` is the Catalan-only classifier of trap 6. `editor` is
an opaque per-edition code; editors enter the analyses only as a grouping key.

`domain_labels_top100.csv`: a domain is labelled local (1) when it is a
publisher or institution of the edition's own language community, whatever its
TLD; platform mirrors under local suffixes are labelled 0. One annotator
labelled all domains. These labels define the recall-corrected rule
(`RULE=augmented`) of the RQ2 and RQ3 analyses.

`PRESPEC.md` was locked before the within-editor sample was fetched and is
reproduced unchanged, so it names the estimator by the module name it had at
the time; that estimator is `fe_effect` / `cluster_boot` in
`code/common/estimators.py`. The paper (Section 4.2) reports the primary
analysis as specified (a null), lists the six deviations that change it
(redirects excluded; two extractor corrections; the multilingual topic
classifier; clustering by editor; fixed-age outcomes) and its fragility
(`analysis_rq2_authority.py` also prints the estimate without fallback-topic
cells). The pre-specified cross-edition regression is not run.

---

## 5. Rebuilding the data

### 5.1 External data: the Wikimedia history dumps

The census, the samples, the snapshot revision identifiers, the enforcement
strata and the trap counters derive from the `mediawiki_history` dumps:

```
https://dumps.wikimedia.org/other/mediawiki_history/
```

One file per wiki and year:

```
https://dumps.wikimedia.org/other/mediawiki_history/<release>/<wiki>wiki/<release>.<wiki>wiki.<year>.tsv.bz2
```

for example

```
https://dumps.wikimedia.org/other/mediawiki_history/2026-10/cawiki/2026-10.cawiki.2019.tsv.bz2
```

The editions are `ca`, `he`, `tr`, `id`, `vi`, for 2015 to 2025 (steps 7 and 11
also read the following year for the 180-day window of late creations). Files
are roughly 70-460 MB each, about 11 GB in all.

Wikimedia serves only the most recent releases, so a given release disappears
after a few months. A later release reconstructs the same history and differs
only through deletions and suppressions recorded in the meantime:
`analysis_release_check.py` compares two releases month by month. Every row of
the releases used here carries 78 tab-separated fields; check the field count
before reusing the column indices with another release.

Wikimedia asks that downloads be sequential and rate-limited.

### 5.2 Article text

Steps 4, 8 and 11 read article text through the public MediaWiki action API
(`https://<wiki>.wikipedia.org/w/api.php`): batched requests (25 titles or 50
revision identifiers per request), no credentials, a pause between requests,
and back-off on HTTP 429 that honours `Retry-After`. They cache what they fetch
and resume after an interruption; a re-run retries any batch that failed. Set
`WIKITEXT_DIR` to keep the cache outside `data/`.

### 5.3 The pipeline

Run from `code/`, replacing `/dumps` with the directory holding the dumps.

```
# 1. census -> data/migration_panel.csv, migration_sources.csv, scan_counters.csv,
#    and data/snapshots/creators_<wiki>.csv
python step1_build_panel.py /dumps/2026-10.cawiki.2015.tsv.bz2=ca ... (one argument per wiki-year)

# 2. yearly samples, 420 human page creations per arm -> data/samples/cand_<wiki><year>.json
python step2_sample_yearly.py /dumps/2026-10.trwiki.2019.tsv.bz2=tr 2019 420

# 3. within-editor sample (2023) -> data/samples/cand_<wiki>WE2.json
python step3_sample_within_editor.py /dumps/2026-10.cawiki.2023.tsv.bz2=ca ...

# 4-5. first-round text of the sampled articles (current revisions at the time
#      of retrieval, so a re-fetch differs slightly) and the URL accounting
#      -> data/citation_audit.csv, data/top_domains.csv
python step4_fetch_wikitext.py ca 2019
python step5_build_features.py

# 6. enforcement strata -> data/enforcement_strata.csv
python step6_scan_enforcement.py /dumps/2026-10.cawiki.2023.tsv.bz2=ca /dumps/2026-10.hewiki.2023.tsv.bz2=he \
                                 /dumps/2026-10.trwiki.2023.tsv.bz2=tr /dumps/2026-10.idwiki.2023.tsv.bz2=id

# 7. creation and 180-day revision identifiers (yearly samples) -> data/snapshots/revisions_<wiki>.csv
python step7_revision_snapshots.py ca /dumps 180

# 8. text of those revisions (cache only)
python step8_fetch_snapshots.py ca

# 9. per-article host lists -> data/snapshots/hosts_<wiki>.csv.gz
python step9_snapshot_hosts.py ca

# 11. fixed-age snapshots of the within-editor sample -> data/snapshots/we2_features.csv.gz
python step11_we2_snapshots.py /dumps

# 12. apparatus counters for traps 1 and 2 and the deletion diagnostic -> data/trap_*.csv
python step12_trap_diagnostics.py /dumps/2026-10.cawiki.2023.tsv.bz2=ca /dumps/2026-10.hewiki.2023.tsv.bz2=he \
                                  /dumps/2026-10.trwiki.2023.tsv.bz2=tr /dumps/2026-10.idwiki.2023.tsv.bz2=id
```

`domain_labels.csv` and `domain_labels_top100.csv` are the manual inputs:
`top_domains.csv` and `python analysis_locality_audit.py --list` print the
domains they apply to, so the labelling can be inspected or redone.

### 5.4 What will and will not match exactly

Steps 1, 2, 3, 6, 7 and 12 are deterministic for a given dump release; sampling
seeds are fixed (13 for the yearly draws, 101 for the within-editor draw) and
every bootstrap uses a fixed seed. The census here was built from the 2026-10
release; the Catalan and Hebrew yearly samples and the within-editor sample
were drawn from the 2026-06 release and the Turkish yearly samples from the
2026-10 release. They are shipped as drawn, so redrawing them from a later
release gives slightly different lists.

Revision identifiers are permanent, so steps 8 and 11 reproduce the creation
and 180-day snapshots exactly, except for revisions deleted since.

---

## 6. Scope

The locality rule is precision-oriented: it recognizes local publishers by the
edition-associated domain suffix, so local publishers on generic TLDs are
missed and local shares are lower bounds. The top-100 audit measures this
(recall by arm and period) and the recall-corrected rule is a sensitivity
analysis. Comparisons are observational: editors choose what to translate, and
the analyses report adjusted differences and calibrated tests, not causal
effects.

# Pre-specification — within-editor mode effect (locked 2026-08-04, before scaled data)
Written BEFORE fetching the 4-wiki sample. This project has revised its headline
five times; this file exists so the sixth cannot be a specification search.

PRIMARY specification (the one reported in the abstract regardless of outcome):
  two-way fixed effects, stratum = (editor x topic_cell), outcome = local
  citations per article, capped at 20, list/annex pages excluded.
  Estimator: analyse.fe_effect ; inference: analyse.cluster_boot over strata.
PRIMARY outcome:      local citations per article
SECONDARY outcomes:   % of articles citing >=1 local source ; total citations
  (total citations is reported but NOT claimed: it is confounded by stub format)
DIRECTION predicted:  negative (translating -> fewer local sources than the SAME
  editor writing natively on the SAME article type)
REPLICATION:          ca, he, tr, id reported separately AND pooled. A finding is
  claimed only if the sign is consistent in >=3 of 4 wikis.
CROSS-WIKI TEST:      compartmentalization strength regressed on the wiki's
  enforcement intensity (s, from 19.5: ca 1.58%, id 3.87%, he 6.39%, tr 7.07%).
NULL RESULT HANDLING: if the pooled two-way FE CI includes zero, the paper
  reports the null as its result and does not switch outcome or stratum.

# Direction reversal versus residual reproductive opportunity (exploratory synthesis, 2026-12-11)

## Question and scope
Do opposite rankings at successive reproductive endpoints persist across alternative reference specifications, and do BOTH reciprocal directions retain non-negligible yield? This is a new secondary analysis of five pinned verified pair-resolved receipts, not raw data refitting. The source set is selected by availability, not an outcome-blind literature denominator. No pooled effect, prevalence, binomial test, or structural BALANCE claim. Same experiment in multiple PRs counts once. Shared parents/populations, endpoints and ascertainment differ.

## Method
For a nonnegative pair (a,b), sign + if a>t*b, - if b>t*a, otherwise tie (relative numeric tolerance 1e-12 times max(1,a,b)). Missing/nonfinite/negative endpoints are held; observed zeros stay zero. Both-final-zero is its own state. No pseudocount. Shared reversal requires strict opposite signs across stages and the same orientation in every available reference variant, on the common complete pairs. Threshold t=1,1.10,1.25; compare minimum best and minimum worst final yield across variants to exploratory floors 0.05 and 0.10. Floors are not calibrated fitness boundaries. H/C can exceed one. Coughlan additional support gate requires >=5 hybrid AND control raw records per reciprocal direction in each variant, not independent samples. Mimulus raw ordering is only a sign sensitivity. Boechera is an absolute probability, NOT H/C, and is not exchangeable with other scales. Arabis is an expected index formed using separate seed and germination cohorts. No new cross-cohort stage multiplication.

## Results, t=1.25

| Panel | Shared reversal / common complete | Both final >0 | Both >=0.05 | Both >=0.10 |
|---|---:|---:|---:|---:|
| Boechera (absolute probability) | 1/100 | 0 | 0 | 0 |
| Coughlan | 6/25 | 4 | 3 | 2 |
| Arabis | 0/15 | 0 | 0 | 0 |
| Eunanus | 2/5 | 0 | 0 | 0 |
| Mimulus | 4/39 | 2 | 0 | 0 |

Coughlan: 25/64 labels admitted under the primary reference, 27/64 alternative; common 25. Restricting to >=5 raw hybrid and control records per arm leaves 10 common pairs and one shared reversal (BR|OPB) with minimum worst yield 0.0139162; no reversal with both >=0.05. The unrestricted three cases are visual viability conditional on recovered fruits and unresolved population labels. No same-mother controls meeting the earlier gate. Boechera: 85/100 both-final-zero; one reversal ends with one direction zero. Eunanus: 5/6 have usable normalized endpoints; F|S held, not imputed, although raw seed failure was reported. Both shared reversals at the strict threshold are near zero even in the better direction. Arabis: no shared strict reversal. Mimulus: all four shared strict reversals also agree in raw direction, but none retains both >=0.05. These observations separate ranking from residual yield rather than demonstrate actual gene exchange. The 5%/10% and ratio deadbands are exploratory sensitivity choices; not confidence intervals or a universal definition of biological significance.

## Next gate
Freeze thresholds before an independent test in the Christie 89-pair archive if recovered or an outcome-blind crossing-study frame; require comparable endpoints and maternal reference, study/taxon clusters, report every eligible study including nulls. Clarkia, Jewelflower and Erysimum aggregate or separate-cohort contrasts excluded from this pair-resolved question; Phlox is a published-table group comparison, not a sequential pair transition. Do not treat them as null results. Actual gene exchange requires independent paternity or recruitment evidence. Original studies already document directional isolation; new contribution is joint direction/support/opportunity accounting. No V4/SLK or architecture promotion.

## Reproduce
Download the exact pinned files in DIRECTION_OPPORTUNITY_INPUTS_20261211.json without changing bytes into RECEIPT_DIR. Run:
```
node scripts/compare_reciprocal_direction_opportunity.mjs results/reciprocal_ri/DIRECTION_OPPORTUNITY_INPUTS_20261211.json RECEIPT_DIR
```
The exact analyze function was executed against five pinned receipts in the connector runtime with synthetic and source-count assertions. CLI wrapper and repository-wide CI not yet executed. Raw files were not refit.

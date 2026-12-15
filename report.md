# Postfiatd price oracle update safety assessment

Pinned upstream: postfiatorg/postfiatd `0085a1ff885d6a446369cf73a4430f75af22be55`. All file:line citations are at this commit, verified in a local checkout of the pinned commit.

Labels: [source-derived] = read directly from pinned source; [modelled] = deterministic harness model of that source, not a live node run; [unsupported] = not established by this pack.

## Source inventory [source-derived]
- `src/xrpld/app/tx/detail/SetOracle.cpp#L40-L60` preflight: empty series temARRAY_EMPTY, over maxOracleDataSeries temARRAY_TOO_LARGE, provider/URI/asset-class length temMALFORMED.
- `SetOracle.cpp#L62-L180` preclaim: lastUpdateTime within maxLastUpdateTimeDelta of close time else tecINVALID_UPDATE_TIME; same-asset/duplicate pair/bad scale temMALFORMED; price-less entry deletes a pair on update; update must be strictly newer tecINVALID_UPDATE_TIME; provider/asset-class consistency temMALFORMED; deleting missing pair tecTOKEN_PAIR_NOT_FOUND; create requires provider+asset class; resulting series bounds tecARRAY_EMPTY/tecARRAY_TOO_LARGE; reserve tecINSUFFICIENT_RESERVE (2 units over 5 pairs).
- `src/xrpld/app/tx/detail/DeleteOracle.cpp#L30-L102`: missing tecNO_ENTRY, directory failure tefBAD_LEDGER, owner-count cleanup.

## Harness cases [modelled]
Deterministic model in `harness/oracle.py`, unedited output in `evidence/harness.log`, fresh-clone transcript in `evidence/transcript.txt`. 21 cases:
create, update-price, stale-update, future-update-time, past-update-time, empty-series, oversize-series, same-asset-pair, duplicate-pair, bad-scale, delete-pair, delete-missing-pair, create-missing-provider, insufficient-reserve, delete-oracle, delete-missing-oracle, amendment-gating-modelled, account-deletion-interaction-modelled, resource-exhaustion-max-series, shrunk-manifest, manifest-tamper (full SHA-256 digests printed).

## Findings
1. **HIGH** [source-derived] Freshness is enforced twice: wall-clock window around ledger close and strictly increasing lastUpdateTime. Consumers still must check age themselves — an oracle can simply stop updating. Remediation: consumers enforce max age and multiple providers.
2. **MEDIUM** [modelled] Partial updates merge with existing pairs; price-less entries delete pairs. A buggy publisher can silently drop pairs. Remediation: publishers diff resulting series; consumers alert on pair disappearance.
3. **MEDIUM** [source-derived] Reserve steps at >5 pairs (1 to 2 units) create a cost cliff. Remediation: plan series size against reserve.
4. **LOW** [source-derived] Duplicate/same-asset/bad-scale entries are malformed preclaim. Remediation: none.
5. **INFO** [unsupported] Live oracle amendment activation, aggregation across providers, and price accuracy are not measured here.

## Claim-to-evidence index
- Create/update: [source-derived] SetOracle.cpp#L62-L180; cases create, update-price, delete-pair, create-missing-provider.
- Freshness: [source-derived] SetOracle.cpp#L62-L130; cases stale-update, future-update-time, past-update-time.
- Bounds: [source-derived] SetOracle.cpp#L40-L60; cases empty-series, oversize-series, same-asset-pair, duplicate-pair, bad-scale, delete-missing-pair.
- Reserve/delete: [source-derived] SetOracle.cpp#L160-L180, DeleteOracle.cpp#L30-L102; cases insufficient-reserve, delete-oracle, delete-missing-oracle.
- Amendments: [modelled] case amendment-gating-modelled.
- Account deletion: [modelled] case account-deletion-interaction-modelled.
- Resource exhaustion: [modelled] case resource-exhaustion-max-series.
- Manifest guards: [modelled] cases shrunk-manifest, manifest-tamper, full digests in evidence/harness.log.

## Reproduction
`git clone <repo> && cd <repo> && sha256sum -c evidence/SHA256SUMS && bash run_all.sh; echo exit=$?` — see `evidence/transcript.txt`. CI verifies the committed manifest before regeneration. Exit 0, `harness=PASS`.

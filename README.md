# WattWindow · Reconciled price books

[Stable Studionet contract](https://explorer-studio.genlayer.com/address/0xCf64a2D34DBD437a2190dD2976a14b01FCBd9807) · [Transaction evidence](EVIDENCE.md) · [Source](contracts/main.py) · [V1 archive](archive/EVIDENCE.md)

Network 61999 · `https://studio.genlayer.com/api`
Deployment `0xCf64a2D34DBD437a2190dD2976a14b01FCBd9807`

Operators share one simulated 1 MW resource. A request names a UTC window, a contiguous duration, a total budget ceiling and a schedule revision. The contract finds the cheapest free block that both publication channels support. A disputed negative price cannot win a reservation.

## Why two publications matter

[Energy-Charts](https://api.energy-charts.info/) republishes Bundesnetzagentur data. The contract reads it alongside [SMARD's own hourly DE-LU data](https://www.smard.de/page/home/wiki-article/518/562), series 4169. These channels share an upstream market source. The comparison can detect publication lag, transformation errors and inconsistent revisions. It cannot detect the same error present in both.

1. Validators fetch a full UTC day plus the relevant SMARD weekly files. A UTC Sunday crosses the local Monday boundary, so two files may be necessary. The week starts follow Central European daylight-saving rules in the supported period. Millisecond timestamps are joined to UTC hours. Missing, duplicate, misaligned or fractional-cent data fails the index operation. Only complete hourly products are supported. Quarter-hour series are rejected.
2. Strict equivalence compares both complete ordered vectors across validators. The contract then compares the two channels hour by hour. Conflicting slots remain blocked. The ledger stores both signed cent values and keeps a copy of every original disagreement.
3. A booking skips any run touching a blocked hour. If disagreement alone prevents a free run, the call reverts without consuming a ticket. A caller can retry after correction. Otherwise, a valid request receives a permanent ticket. The cheapest admissible run wins, earliest first on ties.
4. Anyone may `recheck(day, revision)` for a disputed book. Validators retrieve the products again. Only newly agreeing disputed hours unlock. At least one must clear. The revision increases, the correction is logged and previously agreed prices and booked slots remain fixed.

## Calls on a fresh deployment

- `index_day("2024-06-02")` fixes the historical hourly series. Read `schedule(day)` for prices, direct publication, sources, disputes, occupancy and revision.
- `book(day, 0, 24, 3, 0, 0)` requests three hours in [0,24) with a zero-cent ceiling at revision zero. Each hour represents one MWh. This example reserves 12:00–15:00 UTC for −4449 cents.
- `ticket(day, checksummedAddress)` returns JSON. `NO_SPACE` and `OVER_BUDGET` consume the one request per wallet per day. A stale revision reverts without consuming it. An active holder can `release(day)` once, permanently changing the ticket to `RELEASED` and freeing those hours for another wallet.
- [The scenario](scripts/scenario.mjs) covers four signers. [Offline tests](tests/test_rules.py) inject a publication mismatch and partial correction. The real evidence day had no mismatch, so those tests are not chain evidence.

This is a scheduling primitive for historical simulation. It neither switches equipment nor transfers funds. No identity or meter attestation is provided. Consensus cannot make an unavailable upstream respond. Older price books remain on the separate V1 deployment.

Historical DE-LU prices © Bundesnetzagentur | SMARD.de, direct and via Fraunhofer ISE Energy-Charts. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Normalized to integer cents, aligned to UTC and compared.

## Verify the deployment

Use Node 24 and Python 3.12. The following commands do not send transactions.

```sh
npm ci
npm test
node --input-type=module <<'JS'
import { read } from './scripts/studionet.mjs';
console.log(await read('0xCf64a2D34DBD437a2190dD2976a14b01FCBd9807', 'schedule', ['2024-06-02']));
JS
npm run verify
npm run verify:v1
```

The verifier checks chain ID, deployed source, hashes, sender, destination, decoded calls, final execution, majority votes, expected errors, equivalence outputs and latest finalized state. Additional public activity in unrelated slots or rooms need not invalidate historical reservations or closed matches. A reset that removes receipts or code will fail verification. Local unit tests isolate the rule functions using a stubbed GenVM boundary.

Reproduce [official lint](LINT.json) using the SDK pinned on the first line of [the deployed source](contracts/main.py).

```sh
python -m pip install genvm-linter==0.11.0
GENVM_VERSION=v0.2.16 genvm-lint check contracts/main.py --json
sha256sum contracts/main.py
```

For a separate Studionet deployment only, use a disposable checkout and move `evidence.json` aside. Run `RUN_FILE=/tmp/WattWindow-fresh.keys STUDIONET_FAUCET=1 npm run accept` with a fresh, private path. This uses disposable test accounts and submits the scenario. Keep the checkpoint outside Git. Resume an interrupted run with the same checkpoint. Protect and remove it after use. Published browser links, if present, continue to target the original deployment.

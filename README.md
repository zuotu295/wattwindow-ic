# WattWindow

[Contract](https://explorer-studio.genlayer.com/address/0x4ff80ea3d4862a39B3607C524eaE71e2C75CD870) · [Receipts](EVIDENCE.md) · [Source](contracts/main.py)

A reservation primitive for replaying flexible industrial loads against a shared, hourly DE-LU price book. Multiple operators compete for one 1 MW resource. Each requests a contiguous run inside a UTC window and supplies a total ceiling. An operator cannot choose the official prices or displace a reserved run.

## Price book and tickets

GenLayer validators independently fetch the [Energy-Charts day-ahead product](https://api.energy-charts.info/price?bzn=DE-LU&start=2024-06-02T00:00Z&end=2024-06-02T23:00Z). The contract rejects deprecated products, wrong units, gaps, reordered timestamps and non-cent precision. Strict equivalence requires the same 24 signed prices in euro cents per MWh. Once indexed, the day is immutable except for occupancy and revision. A changed source cannot retroactively reprice a ticket.

1. `index_day("2024-06-02")` fixes the curve. Only 2019–2030 UTC dates with a complete hourly product are supported. Quarter-hour series are deliberately rejected.
2. Read `schedule(day)`. Then `book(day, 0, 24, 3, 0, 0)` asks for three hours inside [0,24) with a zero-cent maximum and expected revision zero. The cheapest contiguous free run wins, earliest first on ties. Each slot represents exactly 1 MWh.
3. `ticket(day, checksummedWallet)` returns JSON with the outcome. `NO_SPACE` and `OVER_BUDGET` consume the wallet's one request for the day without changing occupancy. A stale revision reverts and can be retried. A reservation increments the revision.
4. Only the holder can `release(day)`. Release increments the revision and frees the slots for another wallet. The original ticket becomes permanently `RELEASED`.

The ledger schedules simulated usage. It cannot dispatch hardware, transfer funds or certify a meter. A wallet can withhold a booking. A single upstream source can be unavailable or wrong. Historical price data from Bundesnetzagentur | SMARD.de via Fraunhofer ISE Energy-Charts, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), converted to integer cents.

## Studionet example

The June 2, 2024 book selected 12:00–15:00 UTC at −4449 cents. The second request hit occupied slots. The evening request needed 19742 cents against a 100-cent ceiling. A stale request reverted. After release, a second release reverted and another wallet acquired the same cheapest run at revision 2. The ledger reached revision 3. Later reservations in other slots are permitted by the verifier.

Stable Studionet · chain 61999 · `https://studio.genlayer.com/api`
Contract `0x4ff80ea3d4862a39B3607C524eaE71e2C75CD870`

From the repository root with Node 24 and Python 3.12, run the offline rules and read the deployed state.

```sh
npm ci
npm test
node --input-type=module <<'JS'
import { read } from './scripts/studionet.mjs';
console.log(await read('0x4ff80ea3d4862a39B3607C524eaE71e2C75CD870', 'schedule', ["2024-06-02"]));
JS
npm run verify
```

## Reproducibility

The [scenario](scripts/scenario.mjs) contains the ordered calls, signers and business assertions. Local unit tests stub the GenVM boundary to isolate rules. The read-only verifier checks the actual network, source bytes, sender, target, decoded arguments, final status, execution result, expected errors, majority decision, votes, equivalence outputs and finalized state against [the recorded evidence](evidence.json). A missing deployment or lost history after a network reset will fail verification.

Reproduce [GenVM lint](LINT.json) using the SDK dependency pinned on the first line of the contract.

```sh
python -m pip install genvm-linter==0.11.0
GENVM_VERSION=v0.2.16 genvm-lint check contracts/main.py --json
sha256sum contracts/main.py
```

For a separate deployment only, work in a disposable checkout and move `evidence.json` aside first. Run `RUN_FILE=/tmp/WattWindow-fresh.keys STUDIONET_FAUCET=1 npm run accept` with a fresh private checkpoint path. This creates test accounts, requests test units and submits the scenario. Protect the checkpoint outside Git. Reuse it to resume an interrupted run, then securely remove it. The verifier requires no keys.

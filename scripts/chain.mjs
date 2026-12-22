import { readFileSync, writeFileSync, existsSync, renameSync } from 'node:fs';
import { createHash, randomBytes } from 'node:crypto';
import assert from 'node:assert/strict';
import { abi } from 'genlayer-js';
import { feeOptions } from '../src/fees.js';
import { reader, read, signer, verify } from './studionet.mjs';
const legacy = process.argv[2] === 'original';
const { scenario, check } = await import(legacy ? './original.mjs' : './scenario.mjs');
const folder = legacy ? 'archive/' : '';

const replay = legacy || process.argv[2] === 'verify';
assert(
  replay || (process.argv[2] === 'accept' && !existsSync('evidence.json')),
  'Use verify or move evidence.json before a fresh deployment',
);
const checkpoint = process.env.RUN_FILE;
const source = readFileSync(legacy ? 'contracts/original.py' : 'contracts/main.py', 'utf8');
const hash = createHash('sha256').update(source).digest('hex');
const lint = JSON.parse(readFileSync(folder + 'LINT.json'));
assert(lint.ok && lint.validate.ok && lint.lint.ok);
assert.equal(Number(await reader.request({ method: 'eth_chainId' })), 61999);
const report = replay
  ? JSON.parse(readFileSync(folder + 'evidence.json'))
  : { chain: 61999, sha256: hash, accounts: [], transactions: {}, reads: [] };
assert.equal(report.chain, 61999);
assert.equal(report.sha256, hash);
const clients = [];
let state;
function save() {
  writeFileSync(checkpoint + '.new', JSON.stringify(state), { mode: 0o600 });
  renameSync(checkpoint + '.new', checkpoint);
}
if (!replay) {
  assert(
    checkpoint &&
      /^\/tmp\/[a-zA-Z0-9_-]+\.keys$/.test(checkpoint) &&
      process.env.STUDIONET_FAUCET === '1',
  );
  state = existsSync(checkpoint)
    ? JSON.parse(readFileSync(checkpoint))
    : {
        hash,
        keys: Array.from({ length: 4 }, () => '0x' + randomBytes(32).toString('hex')),
        tx: {},
        funded: [],
      };
  assert.equal(state.hash, hash);
  save();
  for (const [i, key] of state.keys.entries()) {
    const client = await signer(key);
    clients.push(client);
    report.accounts.push(client.account.address);
    if (!state.funded.includes(i)) {
      await client.request({
        method: 'sim_fundAccount',
        params: [client.account.address, 10 ** 18],
      });
      state.funded.push(i);
      save();
    }
  }
}
const seen = new Set();
async function action(label, index, method, args, rejection = '') {
  const client = clients[index];
  const old = report.transactions[label];
  let txHash = replay ? old.hash : state.tx[label];
  if (!txHash) {
    assert(!replay);
    const options = { args, leaderOnly: false, fees: await feeOptions(client) };
    txHash =
      method === 'deploy'
        ? await client.deployContract({ ...options, code: source })
        : await client.writeContract({
            ...options,
            address: report.address,
            functionName: method,
            value: 0n,
          });
    state.tx[label] = txHash;
    save();
  }
  assert(!seen.has(txHash));
  seen.add(txHash);
  console.log(label, txHash);
  const [tx, receipt] = await verify(txHash, rejection, method, args);
  const target = tx.data?.contract_address ?? tx.to_address;
  if (method === 'deploy' && !replay) report.address = target;
  assert.equal(target, report.address);
  assert.equal(receipt.from.toLowerCase(), report.accounts[index].toLowerCase());
  assert.equal(receipt.consensus, 'MAJORITY_AGREE');
  const leader = tx.consensus_data.leader_receipt.find((item) => item.mode === 'leader');
  const observations = Object.values(leader.eq_outputs ?? {}).map((item) => {
    const bytes = Buffer.from(typeof item === 'string' ? item : item.raw, 'base64');
    assert.equal(bytes[0], 0);
    return abi.calldata.decode(bytes.subarray(1));
  });
  const row = { ...receipt, method, args, observations };
  if (replay) assert.deepEqual(row, old);
  else report.transactions[label] = row;
  console.log(label, receipt.state, receipt.execution, receipt.consensus, target, observations);
}
const calls = [];
const queries = [];
await scenario(
  report.accounts,
  (...args) => calls.push(args),
  (method, ...args) => {
    queries.push({ method, args });
  },
);
if (replay) {
  assert.deepEqual(
    report.reads.map(({ method, args }) => ({ method, args })),
    queries,
  );
  assert.deepEqual(
    Object.keys(report.transactions),
    calls.map((call) => call[0]),
  );
  for (let i = 0; i < calls.length; i += 4)
    await Promise.all(calls.slice(i, i + 4).map((call) => action(...call)));
} else {
  report.reads = queries;
  for (const call of calls) await action(...call);
}
assert.equal(await reader.getContractCode(report.address), source);
for (const row of report.reads) {
  const value = await read(report.address, row.method, row.args);
  if (replay && row.method === 'schedule' && value.revision > row.value.revision) {
    // Other wallets can still reserve vacant hours.
    assert.deepEqual(value.prices, row.value.prices);
    if (legacy) assert.equal(value.source, row.value.source);
    else
      for (const field of ['sources', 'direct', 'conflicts', 'corrections', 'original_disputes'])
        assert.deepEqual(value[field], row.value[field]);
    row.value.slots.forEach((owner, i) => {
      if (owner) assert.equal(value.slots[i], owner);
    });
  } else if (replay) assert.deepEqual(value, row.value);
  else row.value = value;
  console.log(row.method, JSON.stringify(value));
}
check(report);
if (!replay) writeFileSync('evidence.json', JSON.stringify(report, null, 2) + '\n', { flag: 'wx' });
console.log(
  'Verified exact deployed source, final receipts, observations and state',
  report.address,
);

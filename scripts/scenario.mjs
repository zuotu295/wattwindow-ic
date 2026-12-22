import assert from 'node:assert/strict';
const day = '2024-06-02';
export function scenario(accounts, send, read) {
  send('deploy', 0, 'deploy', []);
  send('index', 0, 'index_day', [day]);
  send('negative', 0, 'book', [day, 0, 24, 3, 0, 0]);
  send('contention', 1, 'book', [day, 12, 15, 3, 500, 1]);
  send('expensive', 2, 'book', [day, 18, 23, 2, 100, 1]);
  send('stale', 3, 'book', [day, 0, 24, 3, 1000, 0], 'Schedule changed');
  send('release', 0, 'release', [day]);
  send('repeat', 0, 'release', [day], 'No active reservation');
  send('reuse', 3, 'book', [day, 0, 24, 3, 0, 2]);
  send('noDisputes', 1, 'recheck', [day, 3], 'No disputed prices');
  read('schedule', day);
  for (const actor of accounts) read('ticket', day, actor);
}
export function check({ reads, transactions }) {
  const [day, ...tickets] = reads.map((row) => row.value);
  assert.deepEqual(JSON.parse(transactions.index.observations[0]), [day.prices, day.direct]);
  assert.deepEqual(
    tickets.map((t) => t.state),
    ['RELEASED', 'NO_SPACE', 'OVER_BUDGET', 'RESERVED'],
  );
  assert.deepEqual(day.prices, day.direct);
  assert.deepEqual(day.conflicts, []);
  assert.equal(day.sources.length, 3);
  assert.equal(day.revision, 3);
  assert.equal(tickets[3].hour, tickets[0].hour);
  assert.equal(tickets[3].cost, -4449);
  assert.equal(day.slots.filter(Boolean).length, 3);
}

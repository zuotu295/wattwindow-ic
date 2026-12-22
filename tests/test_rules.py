"""Offline rule tests. The GenVM boundary is stubbed only for these tests."""
import json
import sys
import unittest
from types import SimpleNamespace as Namespace
from unittest.mock import patch

vm = Namespace(UserError=ValueError)
gl = Namespace(Contract=object, public=Namespace(write=lambda f: f, view=lambda f: f),
               message=Namespace(sender_address="0x01"), vm=vm,
               nondet=Namespace(), eq_principle=Namespace(strict_eq=lambda f: f()))
sdk = Namespace(gl=gl, u256=int, Address=str, TreeMap=dict)
with patch.dict(sys.modules, {"genlayer": sdk}):
    from contracts import main as contract


class Dispatch(unittest.TestCase):
    def setUp(self):
        self.data = dict(unit='EUR / MWh', deprecated=False, price=[-5.01]*24,
                         unix_seconds=[h*3600 for h in range(24)])

    def test_negative_prices(self):
        self.assertEqual(contract.prices(self.data, 0), [-501]*24)

    def test_wrong_product(self):
        for override in [dict(unit='USD'), dict(deprecated=True), dict(price=[1]*96),
                         dict(price=[0.011]*24), dict(unix_seconds=[0]*24)]:
            with self.assertRaises(ValueError):
                contract.prices(self.data | override, 0)

    def test_earliest_available_tie(self):
        day = dict(prices=[-100]*5, slots=['', 'occupied', '', '', ''])
        self.assertEqual(contract.cheapest(day, 0, 5, 2), (-200, 2))
        self.assertIsNone(contract.cheapest(day, 0, 3, 2))

    def test_owner_release_and_stale_request(self):
        c = contract.WattWindow()
        c.books = {'d': json.dumps(dict(prices=[-1]*24, slots=['']*24, conflicts=[], revision=0))}
        c.tickets = {}
        gl.message.sender_address = 'A'
        c.book('d', 0, 24, 2, 0, 0)
        gl.message.sender_address = 'B'
        with self.assertRaisesRegex(ValueError, 'No active'):
            c.release('d')
        with self.assertRaisesRegex(ValueError, 'changed'):
            c.book('d', 0, 24, 2, 0, 0)
        self.assertEqual(c.ticket('d', 'B'), 'null')
        gl.message.sender_address = 'A'
        c.release('d')
        self.assertFalse(any(json.loads(c.schedule('d'))['slots']))
        self.assertEqual(json.loads(c.schedule('d'))['revision'], 2)


class PublicationRules(unittest.TestCase):
    def test_multiple_weekly_files_and_daylight_change(self):
        date = contract.datetime.date
        self.assertEqual([u.split('_')[-1] for u in contract.weekly_urls(date(2024,6,2))],
                         ['1716760800000.json','1717365600000.json'])
        for month, day, hours in [(3,31,167), (10,27,169)]:
            urls = contract.weekly_urls(date(2024, month, day))
            stamps = [int(u.split('_')[-1][:-5]) for u in urls]
            self.assertEqual(stamps[1]-stamps[0], hours*3600000)

    def test_exact_join_and_ambiguous_data(self):
        rows = [[h*3600000, -0.01] for h in range(24)]
        docs = [dict(series=rows[:22]), dict(series=rows[22:])]
        self.assertEqual(contract.direct_prices(docs,0), [-1]*24)
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            contract.direct_prices(docs + docs, 0)
        with self.assertRaisesRegex(ValueError,'Incomplete'):
            contract.direct_prices(docs[:1], 0)

    def test_quarantine_and_partial_repair(self):
        primary = [5]*24
        direct = primary.copy()
        primary[1] = -999
        primary[7] = -99
        ledger = dict(prices=primary, direct=direct, slots=['']*24, revision=0, corrections=[],
                      conflicts=contract.compare(primary,direct))
        self.assertEqual(ledger['conflicts'], [1,7])
        self.assertEqual(contract.cheapest(ledger,0,4,2), (10,2))
        c = contract.WattWindow()
        c.books = {'2024-06-02':json.dumps(ledger)}
        c.tickets = {}
        gl.message.sender_address = 'A'
        with self.assertRaisesRegex(ValueError,'Await price'):
            c.book('2024-06-02',1,2,1,100,0)
        self.assertFalse(c.tickets)
        gl.message.sender_address = 'B'
        c.book('2024-06-02',2,4,2,10,0)
        pair = dict(prices=[1]*24, direct=[1]*24, conflicts=[7])
        pair['direct'][7] = 10
        with patch.object(contract, 'fetch_pair',return_value=pair):
            with self.assertRaisesRegex(ValueError,'Schedule changed'):
                c.recheck('2024-06-02',0)
            c.recheck('2024-06-02',1)
            with self.assertRaisesRegex(ValueError,'No agreement restored'):
                c.recheck('2024-06-02',2)
        final = json.loads(c.schedule('2024-06-02'))
        self.assertEqual(final['conflicts'],[7])
        self.assertEqual(final['slots'][2:4], ['B','B'])
        self.assertEqual(final['prices'][1:4], [1,5,5])
        self.assertEqual(final['revision'],2)
        gl.message.sender_address = 'A'
        c.book('2024-06-02',1,2,1,1,2)
        self.assertEqual(json.loads(c.ticket('2024-06-02','A'))['state'],'RESERVED')

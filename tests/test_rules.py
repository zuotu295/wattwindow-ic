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
        c.books = {'d': json.dumps(dict(prices=[-1]*24, slots=['']*24, revision=0))}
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

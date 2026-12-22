# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import json
import datetime
from decimal import Decimal
from genlayer import gl, TreeMap, u256


def prices(data, midnight):
    if data["unit"] != "EUR / MWh" or data["deprecated"] or len(data["price"]) != 24:
        raise gl.vm.UserError("Unsupported price product")
    if data["unix_seconds"] != [midnight + h * 3600 for h in range(24)]:
        raise gl.vm.UserError("Missing or misaligned UTC hours")
    result = []
    for price in data["price"]:
        cents = Decimal(str(price)) * 100
        if not -1000000 <= cents <= 1000000 or int(cents) != cents:
            raise gl.vm.UserError("Price precision or range mismatch")
        result.append(int(cents))
    return result


def cheapest(day, first, until, length):
    candidates = []
    for hour in range(first, until - length + 1):
        if not any(day["slots"][hour:hour + length]):
            candidates.append((sum(day["prices"][hour:hour + length]), hour))
    return min(candidates) if candidates else None


class WattWindow(gl.Contract):
    books: TreeMap[str, str]
    tickets: TreeMap[str, str]

    def __init__(self):
        pass

    @gl.public.write
    def index_day(self, day: str):
        date = datetime.date.fromisoformat(day)
        if date.isoformat() != day or not 2019 <= date.year <= 2030 or day in self.books:
            raise gl.vm.UserError("Invalid or already indexed day")
        midnight = (date - datetime.date(1970, 1, 1)).days * 86400
        url = f"https://api.energy-charts.info/price?bzn=DE-LU&start={day}T00:00Z&end={day}T23:00Z"

        def observe():
            response = gl.nondet.web.get(url)
            if response.status != 200:
                raise gl.vm.UserError("Price source unavailable")
            return json.dumps(prices(json.loads(response.body), midnight))

        series = json.loads(gl.eq_principle.strict_eq(observe))
        self.books[day] = json.dumps(dict(prices=series, source=url, slots=[""] * 24, revision=0))

    @gl.public.write
    def book(self, day: str, first: u256, until: u256, length: u256, ceiling: u256, revision: u256):
        if day not in self.books or not first < until <= 24 or not 1 <= length <= until - first:
            raise gl.vm.UserError("Invalid time window")
        if ceiling > 24000000:
            raise gl.vm.UserError("Ceiling out of range")
        actor = str(gl.message.sender_address)
        key = day + "/" + actor
        if key in self.tickets:
            raise gl.vm.UserError("One request per day")
        ledger = json.loads(self.books[day])
        if ledger["revision"] != revision:
            raise gl.vm.UserError("Schedule changed")
        chosen = cheapest(ledger, int(first), int(until), int(length))
        ticket = dict(first=int(first), until=int(until), length=int(length), ceiling=int(ceiling),
                      revision=int(revision), state="NO_SPACE")
        if chosen is not None:
            cost, hour = chosen
            ticket.update(cost=cost, hour=hour, state="OVER_BUDGET")
            if cost <= ceiling:
                ticket["state"] = "RESERVED"
                ledger["slots"][hour:hour + int(length)] = [actor] * int(length)
                ledger["revision"] += 1
                self.books[day] = json.dumps(ledger)
        self.tickets[key] = json.dumps(ticket)

    @gl.public.write
    def release(self, day: str):
        key = day + "/" + str(gl.message.sender_address)
        ticket = json.loads(self.tickets.get(key, "{}"))
        if ticket.get("state") != "RESERVED":
            raise gl.vm.UserError("No active reservation")
        ledger = json.loads(self.books[day])
        start = ticket["hour"]
        ledger["slots"][start:start + ticket["length"]] = [""] * ticket["length"]
        ledger["revision"] += 1
        ticket["state"] = "RELEASED"
        self.books[day] = json.dumps(ledger)
        self.tickets[key] = json.dumps(ticket)

    @gl.public.view
    def schedule(self, day: str) -> str:
        return self.books.get(day, "null")

    @gl.public.view
    def ticket(self, day: str, actor: str) -> str:
        return self.tickets.get(day + "/" + actor, "null")

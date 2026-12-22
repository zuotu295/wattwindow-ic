# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import json
import datetime
from decimal import Decimal
from genlayer import gl, TreeMap, u256


def cents_of(price):
    value = Decimal(str(price)) * 100
    if not -1000000 <= value <= 1000000 or int(value) != value:
        raise gl.vm.UserError("Price precision or range mismatch")
    return int(value)


def prices(data, midnight):
    if data["unit"] != "EUR / MWh" or data["deprecated"] or len(data["price"]) != 24:
        raise gl.vm.UserError("Unsupported price product")
    if data["unix_seconds"] != [midnight + h * 3600 for h in range(24)]:
        raise gl.vm.UserError("Missing or misaligned UTC hours")
    return [cents_of(value) for value in data["price"]]


def weekly_urls(date):
    # A SMARD file begins at local midnight on Monday in Central Europe.
    # A UTC Sunday extends into the following file. Use the offset at each
    # Monday separately, including weeks that straddle a DST change.
    monday = date - datetime.timedelta(days=date.weekday())
    urls = []
    for week in range(2 if date.weekday() == 6 else 1):
        start = monday + datetime.timedelta(days=7 * week)
        march = datetime.date(start.year, 3, 31)
        october = datetime.date(start.year, 10, 31)
        summer = march - datetime.timedelta(days=(march.weekday()+1) % 7)
        winter = october - datetime.timedelta(days=(october.weekday()+1) % 7)
        offset = 2 if summer < start < winter else 1
        stamp = ((start - datetime.date(1970, 1, 1)).days * 24 - offset) * 3600000
        urls.append(f"https://www.smard.de/app/chart_data/4169/DE/4169_DE_hour_{stamp}.json")
    return urls


def direct_prices(files, midnight):
    values = {}
    for doc in files:
        for stamp, price in doc["series"]:
            delta = stamp - midnight * 1000
            if 0 <= delta < 86400000:
                if delta % 3600000 or delta in values:
                    raise gl.vm.UserError("Duplicate or misaligned SMARD hour")
                values[delta] = cents_of(price)
    if len(values) != 24:
        raise gl.vm.UserError("Incomplete SMARD price series")
    return [values[hour * 3600000] for hour in range(24)]


def compare(a, b):
    return [hour for hour in range(24) if a[hour] != b[hour]]


def fetch_pair(day, date):
    midnight = (date - datetime.date(1970, 1, 1)).days * 86400
    urls = [f"https://api.energy-charts.info/price?bzn=DE-LU&start={day}T00:00Z&end={day}T23:00Z"]
    urls.extend(weekly_urls(date))

    def observe():
        docs = []
        for url in urls:
            response = gl.nondet.web.get(url)
            if response.status != 200:
                raise gl.vm.UserError("Price source unavailable")
            docs.append(json.loads(response.body))
        return json.dumps([prices(docs[0], midnight), direct_prices(docs[1:], midnight)])

    a, b = json.loads(gl.eq_principle.strict_eq(observe))
    return dict(sources=urls, prices=a, direct=b, conflicts=compare(a, b))


def reconcile(ledger, pair):
    # A correction may unlock previously contested hours only.
    cleared = []
    for h in ledger["conflicts"]:
        if h not in pair["conflicts"]:
            ledger["prices"][h] = pair["prices"][h]
            ledger["direct"][h] = pair["direct"][h]
            cleared.append(h)
    if not cleared:
        raise gl.vm.UserError("No agreement restored")
    ledger["conflicts"] = [h for h in ledger["conflicts"] if h not in cleared]
    ledger["revision"] += 1
    ledger["corrections"].append(dict(revision=ledger["revision"], cleared=cleared))


def cheapest(day, first, until, length):
    candidates = []
    for hour in range(first, until - length + 1):
        if any(h in day.get("conflicts", []) for h in range(hour, hour + length)):
            continue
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
        ledger = fetch_pair(day, date)
        ledger.update(slots=[""] * 24, revision=0, corrections=[],
                      original_disputes=[[h, ledger["prices"][h], ledger["direct"][h]]
                                         for h in ledger["conflicts"]])
        self.books[day] = json.dumps(ledger)

    @gl.public.write
    def recheck(self, day: str, revision: u256):
        ledger = json.loads(self.books.get(day, "{}"))
        if not ledger.get("conflicts"):
            raise gl.vm.UserError("No disputed prices")
        if ledger["revision"] != revision:
            raise gl.vm.UserError("Schedule changed")
        reconcile(ledger, fetch_pair(day, datetime.date.fromisoformat(day)))
        self.books[day] = json.dumps(ledger)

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
        if chosen is None and ledger["conflicts"]:
            unrestricted = dict(ledger, conflicts=[])
            if cheapest(unrestricted, int(first), int(until), int(length)) is not None:
                raise gl.vm.UserError("Await price reconciliation")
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

"""Periodic cash-flow bounds in development units. All schedules are hypothetical."""
from collections import Counter
from functools import lru_cache

PERIOD = 9
WIDTHS = (1, 2, 4, 8)
BATCHES = (1, 2, 4, 8)
P = 324
RESERVE = 419
FEE = 343
MATURITY = 20
TRANSFER = 299
GROSS = 3*P + 400
FEES = 4*RESERVE + 8*FEE
INITIAL = 10_000_000


def last_observation(width):
    return 15 + 8 // width + 6


def net(price, returned=0, provider_cost=0, producer_cost=0, fees_retained=FEES):
    """One complete term. A returning producer also recovers its own transfer fee."""
    if any(type(n) is not int or n < 0 for n in
           (price, returned, provider_cost, producer_cost, fees_retained)) or fees_retained > FEES:
        raise ValueError("invalid test units")
    total = 3*price + 400
    return (returned - total - 4*(RESERVE+FEE),
            total - 4*FEE - provider_cost,
            fees_retained - returned - producer_cost)


def periodic_float(events, period, repeats=None):
    """Exact minimum on a repeated finite calendar. None means unbounded deficit."""
    if type(period) is not int or period <= 0 or not events:
        raise ValueError("nonempty calendar and positive period")
    if repeats is not None and (type(repeats) is not int or repeats < 1):
        raise ValueError("positive repeat count")
    end = max(h for h, _ in events)
    if repeats is None:
        if sum(n for _, n in events) < 0:
            return None
    else:
        end += (repeats-1)*period
    low = 0
    # Cash changes only at an event height. Each distinct phase starts at
    # its first event, and then repeats until the last possible change.
    phases = {h % period for h, _ in events}
    for phase in phases:
        for height in range(phase, end+1, period):
            total = 0
            for h, delta in events:
                count = max(0, 1 + (height-h)//period)
                if repeats is not None:
                    count = min(repeats, count)
                total += count * delta
            low = min(low, total)
    return -low


@lru_cache(None)
def service(width, batch=1, price=P, group=False):
    """The observation policy delays spendable credit. Fees are due at inclusion."""
    if width not in WIDTHS or batch not in BATCHES:
        raise ValueError("unknown schedule")
    sponsor, provider, producer = [], [], []
    for j in range(batch):
        start = PERIOD*j
        sponsor.append((start+1, -(3*price + 400 + 4*RESERVE)))
        producer.append((start+1+MATURITY, 4*RESERVE))
        for i, amount in enumerate((price, price, price, 400)):
            receipt = start + 16 + 2*i//width
            accept = start + 16 + (2*i+1)//width
            sponsor.append((accept, -FEE))
            provider.append((receipt, -FEE))
            usable = (start+last_observation(width)+1 if group else accept+7)
            provider.append((usable, amount))
            producer.extend(((receipt+MATURITY, FEE), (accept+MATURITY, FEE)))
    return tuple(sponsor), tuple(provider), tuple(producer)


def earliest_transfer(width, batch):
    return PERIOD*(batch-1) + last_observation(width)+1


def return_schedule(width, batch, offset):
    """One voluntary producer transfer per batch at or after the last observation."""
    if type(offset) is not int or offset < 0:
        raise ValueError("nonnegative delay")
    sponsor, provider, producer = service(width, batch)
    at = earliest_transfer(width, batch) + offset
    amount = batch*FEES
    return (sponsor+((at+7, amount),),
            provider,
            producer+((at, -(amount+TRANSFER)), (at+MATURITY, TRANSFER)))


def vector(width, batch, offset, terms=None):
    events = return_schedule(width, batch, offset)
    if terms is not None and (terms < batch or terms % batch):
        raise ValueError("complete batches only")
    n = None if terms is None else terms//batch
    return tuple(periodic_float(e, batch*PERIOD, n) for e in events)


def terminal(width, batch, offset, terms):
    """Independent producer shortfall at the last return, including its fee."""
    if terms < batch or terms % batch:
        raise ValueError("complete batches only")
    h = earliest_transfer(width, batch) + offset + PERIOD*(terms-batch)
    uncredited = 0
    for cycle in range(terms):
        base = cycle*PERIOD
        if base+1+MATURITY > h:
            uncredited += 4*RESERVE
        uncredited += FEE*sum(base+16+t//width+MATURITY > h for t in range(8))
    pending = min(terms//batch, (MATURITY-1)//(batch*PERIOD)+1)
    return uncredited + TRANSFER*pending


def choices(width, batch, terms=None):
    """Keep the earliest delay per nondominated opening-capital pair."""
    options = []
    # A later return cannot improve sponsor capital. At shutdown the last
    # transfers still require fees, even after all service rewards mature.
    lower = (0 if terms is None else
             TRANSFER*min(terms//batch, (MATURITY-1)//(batch*PERIOD)+1))
    for offset in range(100):
        sponsor, provider, producer = vector(width, batch, offset, terms)
        if terms is not None and producer != terminal(width, batch, offset, terms):
            raise ValueError("shutdown shortfall")
        if options and options[-1][1] == sponsor:
            if options[-1][3] <= producer:
                continue
            options.pop()
        if not options or producer < options[-1][3]:
            options.append((offset, sponsor, provider, producer))
        if producer == lower:
            return options
    raise ValueError("no finite stopping certificate")


def policy(width, batch, terms=None):
    options = choices(width, batch, terms)
    best = min(options, key=lambda x: (sum(x[1:]), x[0]))
    return dict(period=batch*PERIOD, service_transactions=12*batch, return_transactions=1,
                signed_bytes=2740*batch+199, earliest_transfer=earliest_transfer(width, batch),
                immediate_openings=vector(width, batch, 0, terms),
                efficient_delay_sponsor_provider_producer=options,
                min_sum=sum(best[1:]), earliest_optimal_delay=best[0])


def renewal(width):
    end = last_observation(width)
    # Each new reserve must precede the first read by six heights.
    return dict(prior_all_confirmed=end, first_possible_next_read_if_serial=end+7,
                uncovered_heights_if_serial=end+7-16,
                provider_individual=periodic_float(service(width)[1], PERIOD),
                provider_group=periodic_float(service(width, group=True)[1], PERIOD),
                continuous_batches={b: policy(width, b) for b in BATCHES},
                shutdown_after_24_terms={b: policy(width, b, 24) for b in BATCHES})


def finite_groups(price, width, repetitions=16):
    sponsor, provider, producer = service(width, price=price)
    cash = [periodic_float(e, PERIOD, repetitions) for e in (sponsor, provider, producer)]
    return dict(repeated_opening=cash, per_term=net(price),
                sponsor_full_terms_without_income=INITIAL//-net(price)[0])


def closing_candidates(partitions):
    """Require each provider to cover its own fees. Only the sponsor can receive a return."""
    rows = []
    for price in range(1, 401):
        required = 3*price + 400 + 4*(FEE+RESERVE)
        if required > FEES:
            continue
        for owners in partitions:
            costs = Counter()
            for j, owner in enumerate(owners):
                costs[owner] += (400 if j == 3 else price) - FEE
            if min(costs.values()) >= 0:
                rows.append(dict(owners=owners, price=price, return_units=required))
    return rows

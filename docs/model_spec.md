# CIRCULA-MAS model specification

## 1. Research question

How can decentralized multi-agent coordination improve organic waste recovery and
compost utilization under dynamic waste generation, contamination and
processing-capacity constraints?

## 2. Environment and time

- 20 x 20 grid town, one cell = 0.5 km, road distance = Manhattan distance x 1.3.
- One step = one day; a run is 150 days.
- Facilities are already operating on day 1 (warm start: batches of every age and
  some finished stock). Without this, no compost from the run would exist until
  day 90 and the compost market could not be studied.

## 3. Agents

| Agent (count) | Goal | Knows | Decides | Constraints |
|---|---|---|---|---|
| Generator (15 household, 5 restaurant, 3 market) | have waste removed before it must be dumped | own stock, age, habits | when to request, which offer to take, how well to segregate | waste older than `max_hold` days is dumped |
| Collector (3) | move as much waste as possible efficiently | own load, distance driven, requests, its past acceptance by each facility | which request to bid on, which facility to use, whether to book for tomorrow | vehicle capacity, 60 km/day, loads kept at most one night |
| Facility (2) | compost suitable feedstock and sell the output | own capacity, batches, stock | accept / counter / defer / reject, price, allocation | receiving, processing and storage capacity; contamination limit |
| Compost user (5) | obtain compost of adequate quality at an acceptable price | own need, posted offers | where to buy, how much, what to bid | minimum quality, willingness to pay, one week of unmet need |
| Local authority (1) | keep contamination below 9% | weekly community totals | awareness level 0-3, incentive on/off | no operational decisions |

Counts are the defaults. They can be changed (`AGENT_COUNTS` in `config.py`):
households 1-60, restaurants 0-20, markets 0-10, collectors 1-10, facilities 1-4,
compost users 1-15. Facility capacities and compost demand do not rescale with the
community, so a larger one puts more pressure on the same facilities. Added users
repeat the five default profiles. Reported results use the default counts.

The two default facilities differ so that choosing between them matters (C: 150 kg/day,
15% limit, no sorting, 100 days; D: 200 kg/day, 25% limit, sorts, 110 days):

| | Facility A (central) | Facility B (outer) |
|---|---|---|
| Receiving / day | 200 kg | 350 kg |
| Active composting capacity | 6 000 kg | 15 000 kg |
| Compost storage | 1 500 kg | 3 000 kg |
| Contamination limit | 12%, cannot sort | 30%, sorts above 10% |
| Maturity | 90 days | 120 days |

## 4. Daily cycle

1. Apply scheduled disruption.
2. Authority review (weekly).
3. Generators dump expired waste, adapt, generate new waste.
4. **Pickups** (strategy).
5. Booked deliveries from yesterday, then **deliveries** (strategy).
6. Trucks return; loads held more than one night are landfilled.
7. Facilities form one batch from the day's intake and age all batches.
8. Users accumulate demand; **compost distribution** (strategy).
9. Mass-balance check and data collection.

Only the bold steps differ between strategies.

## 5. Equations

- Waste: `W = base_kg x weekday_factor x LogNormal(0, sigma) x surge`
- Contamination: `c = 0.02 + (1 - s) x 0.33 + N(0, 0.015)`, clipped to [0, 0.6];
  `s` is segregation quality
- Declared contamination: `c x U(0.75, 1.05)` (generators tend to under-report)
- Segregation: `s += r(0.002 a + 0.003 i)(1 - s) + 0.01(s0 - s)` per day, where `a`
  is awareness level, `i` incentive, `r` responsiveness; `+0.05 r` after a refused load
- Sorting: 70% of contaminants removed and landfilled
- Batch stages: active for the first 35% of maturity time, then maturing, then finished
- Compost output: `feedstock x (1 - c) x 0.40`
- Quality index: `100 x (1 - 2c)`, a **simulation proxy, not a laboratory result**
- Posted price: `20 x (1 - 0.4 x max(0, fill - 0.5) / 0.5)` LKR/kg
- Demand: `base x season(t) x scenario x multiplier x U(0.8, 1.2)`

## 6. Negotiation protocol (decentralized)

Performatives: REQUEST, PROPOSE, COUNTER, ACCEPT, REJECT, CONFIRM, INFORM.

**Pickup (contract net).** A ready generator broadcasts REQUEST. In each round every
collector PROPOSEs to the request it scores highest
(`stock / (distance + 1) x (1 + urgency)`). A generator with several offers ACCEPTs
the one taking most (then nearest) and REJECTs the rest. Rounds repeat until no
collector can bid. Unserved generators wait.

**Delivery.** The collector sends REQUEST(kg, declared contamination) to each facility.

| Facility reply | When |
|---|---|
| ACCEPT | room for all of it |
| COUNTER (sort) | room, but the load needs sorting |
| COUNTER (partial) | room for part of it |
| COUNTER (tomorrow) | receiving bay full, processing area is not |
| REJECT | offline, too contaminated, or full |

The collector prefers a full acceptance, then the lowest
`distance - 8 x acceptance_memory`, CONFIRMs, and delivers. The facility inspects the
**true** contamination at the gate and may still refuse; the collector then tries the
other facility. Storage above 85% halves receiving capacity.

**Compost.** Facilities PROPOSE stock, quality and price. A user sends REQUEST with a
bid (higher when its need is pressing), or COUNTERs with its maximum if the price is
too high; a facility takes such an offer only if stock is building up and the offer is
at least 80% of the price. Facilities serve the highest bid first and may COUNTER with
a smaller quantity. A user that gets nothing raises its willingness to pay by 2%.

## 7. Comparison strategies

| | Fixed | Centralized | Decentralized |
|---|---|---|---|
| Pickups | daily rounds in balanced zones | coordinator: most urgent first, nearest truck | contract net |
| Facility choice | fixed per truck, planned in advance | coordinator: nearest that fits, else most room | negotiation |
| Refused load | landfilled | reassigned | renegotiated or booked |
| Compost | standing supply contracts, fixed price 20 | coordinator: largest need first, posted price | bids and counter-offers |

Fairness rules: identical community, waste quantities, demand and disruptions for a
given seed; identical physical limits; the coordinator sees only declared
contamination and facility status that is one day old; contamination feedback and the
authority work the same way in all three.

## 8. Scenarios

| | Disruption | Days |
|---|---|---|
| S1 normal | none | |
| S2 surge | restaurants and markets x 3 | 60-69 |
| S3 contamination | segregation of some generators (9 by default, same proportion otherwise) falls to 0.10 | 50-70 |
| S4 outage | Facility A offline | 40-55 |
| S5 demand drop | demand x 0.3 | 60-89 |
| S6 home composting | 40% of households compost 60% of their waste at home | from 30 |

## 9. Metrics

| Metric | Definition |
|---|---|
| Diversion rate | (accepted feedstock + home composted) / generated |
| Collection success | collected / (collected + dumped at source) |
| Weekly recovery | last 7 days: accepted / (accepted + landfilled) |
| Contamination | contaminants / accepted feedstock |
| Receiving, processing use | share of facility capacity in use |
| Backlog | waste waiting at sources and in trucks |
| Quality index | from the contamination of feedstock accepted during the run |
| Demand met | compost sold / compost demanded |
| Unsold compost, overflow | stock at facilities; output with no storage room |
| Operating cost | distance x 100 LKR + processing and sorting cost |
| Recovery time | S2-S4: days from disruption start until weekly recovery is back within 10% of its level in the 14 days before |

## 10. Hypotheses and first results

Mean of 20 seeds. Regenerate with the commands in the README.

| Scenario | Diversion % (fixed / central / decentral) | Demand met % |
|---|---|---|
| S1 normal | 92.6 / 97.8 / 98.2 | 88 / 91 / 97 |
| S2 surge | 84.3 / 88.9 / 89.8 | 88 / 91 / 97 |
| S3 contamination | 86.3 / 90.5 / 91.0 | 88 / 90 / 97 |
| S4 outage | 89.5 / 95.5 / 96.6 | 88 / 89 / 96 |
| S5 demand drop | 87.4 / 96.5 / 98.2 | 88 / 95 / 100 |
| S6 home composting | 92.8 / 97.9 / 98.3 | 88 / 91 / 97 |

- **H1: adaptive coordination beats fixed allocation under disruption.** Supported for
  diversion in S2-S5. The gap also exists in normal operations.
- **H2: decentralized matches centralized.** Diversion differs by about 2 points at
  most. The clearer differences are in compost demand met and cost per kg.
- **Recovery time** is nearly the same for all strategies in surge and contamination:
  the shortage there is physical capacity or unusable waste, which negotiation cannot fix.

## 11. Limitations

- The central coordinator is a greedy rule, not an optimiser. A stronger one could
  close or reverse the gap with the decentralized system.
- Part of the demand-met difference comes from price negotiation, which only the
  decentralized strategy has.
- Trucks have no time-of-day schedule; travel only affects the distance budget and cost.
- Parameters are not calibrated against a real community.
- Composting biology is reduced to age, contamination and a fixed yield.

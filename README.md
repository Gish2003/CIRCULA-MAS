# CIRCULA-MAS

Decentralized multi-agent coordination for community organic waste recovery and
compost utilization. A Python / Mesa agent-based simulation with a Solara dashboard.

All numbers are synthetic simulation parameters (see [docs/assumptions.md](docs/assumptions.md)).
The model does not represent any real municipality.

## Setup (Windows PowerShell)

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt

## Run

    solara run app.py                                 # dashboard in the browser
    python -m experiments.run_experiments             # 20 seeds (--quick for 3)
    python -m experiments.analyze                     # tables and figures in results/
    python -m pytest tests

## Dashboard

- **Reset / Play / Step** work like NetLogo's setup / go. One step is one day.
- Changing anything under *Setup* rebuilds the town at once and restarts from day 0.
- The number of households, restaurants, markets, collectors, facilities and compost
  users can be changed there too (there is always one local authority).
- Hover over any map icon to inspect that agent.
- Map: solid lines are today's truck routes; dotted lines are delivery and
  compost messages (green accepted, amber counter-offer, red rejected).
- The message log can be filtered by topic or agent name.

## Layout

| Path | Contents |
|---|---|
| `circula/config.py` | every parameter |
| `circula/model.py` | daily cycle and the physical actions all strategies share |
| `circula/agents/` | generator, collector, facility, compost user, authority |
| `circula/strategies/` | fixed, centralized, decentralized |
| `ui/`, `app.py` | dashboard (reads model state only) |
| `experiments/` | batch runs and analysis |
| `docs/` | model specification and assumptions |

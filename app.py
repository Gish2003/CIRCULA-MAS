"""CIRCULA-MAS dashboard.  Run with:  solara run app.py"""

import solara
from mesa.visualization import Slider
from mesa.visualization.solara_viz import ModelController, ModelCreator
from mesa.visualization.utils import update_counter

from circula import SCENARIOS, STRATEGIES, CirculaModel
from circula.config import AGENT_COUNTS, SCENARIO_LABELS
from circula.events import event_active
from circula.messages import TOPICS
from ui.map_view import community_map
from ui.panels import capacity_chart, kpi_cards, message_log, pipeline_chart, time_series

MODEL_PARAMS = {
    "strategy": {
        "type": "Select", "label": "Coordination strategy",
        "value": "decentralized", "values": list(STRATEGIES),
    },
    "scenario_name": {
        "type": "Select", "label": "Scenario",
        "value": "normal", "values": list(SCENARIOS),
    },
    "seed": {"type": "SliderInt", "label": "Random seed", "value": 42, "min": 1, "max": 100, "step": 1},
    "segregation_level": Slider("Segregation quality", 0.75, 0.2, 0.95, 0.05),
    "collector_capacity": Slider("Vehicle capacity (kg)", 300, 100, 600, 50),
    "capacity_multiplier": Slider("Facility capacity ×", 1.0, 0.5, 1.5, 0.1),
    "demand_multiplier": Slider("Compost demand ×", 1.0, 0.2, 2.0, 0.1),
    "home_compost_share": Slider("Households composting at home", 0.0, 0.0, 1.0, 0.1),
}

COUNT_LABELS = {
    "n_households": "Households",
    "n_restaurants": "Restaurants",
    "n_markets": "Markets",
    "n_collectors": "Collectors",
    "n_facilities": "Compost facilities",
    "n_users": "Compost users",
}
MODEL_PARAMS.update({
    name: Slider(COUNT_LABELS[name], default, low, high, 1)
    for name, (default, low, high) in AGENT_COUNTS.items()
})


@solara.component
def Dashboard(model):
    update_counter.get()   # redraw after every step
    show_messages = solara.use_reactive(True)
    topic = solara.use_reactive("all")
    search = solara.use_reactive("")

    config = model.config
    policy = model.authority
    status = (
        f"**{config.strategy.title()}** · {SCENARIO_LABELS[config.scenario]} · "
        f"Authority: awareness level {policy.awareness}, "
        f"incentive {'on' if policy.incentive else 'off'}"
    )
    solara.Markdown(status)
    # One banner that is always present: adding elements mid-run would remount
    # the charts below it.
    if not model.running:
        colour, note = "#16a34a", f"Run complete ({config.days} days). Press Reset to start again."
    elif event_active(config.scenario, model.day):
        colour, note = "#ea580c", f"Disruption active: {SCENARIO_LABELS[config.scenario]}"
    else:
        colour, note = "#6b7280", "No disruption today."
    solara.HTML(unsafe_innerHTML=(
        f'<div style="border-left:5px solid {colour};background:white;color:{colour};'
        f'padding:8px 12px;font-weight:600">{note}</div>'
    ))
    solara.HTML(unsafe_innerHTML=kpi_cards(model))

    with solara.Columns([7, 5]):
        with solara.Column():
            solara.Markdown("### Community map")
            solara.Checkbox(label="Show today's negotiation messages", value=show_messages)
            solara.FigurePlotly(community_map(model, show_messages.value))
        with solara.Column():
            solara.FigurePlotly(capacity_chart(model))
            solara.FigurePlotly(pipeline_chart(model))

    data = model.datacollector.get_model_vars_dataframe().iloc[1:]
    with solara.Columns([1, 1, 1]):
        solara.FigurePlotly(time_series(
            data, ["Diversion rate (%)", "Collection success (%)", "Weekly recovery (%)"],
            "Recovery performance", "%",
        ))
        solara.FigurePlotly(time_series(
            data, ["Unsold compost (kg)", "Backlog (kg)"], "Compost stock and waste backlog",
        ))
        solara.FigurePlotly(time_series(
            data, ["Contamination (%)", "Demand met (%)", "Segregation (%)"],
            "Quality and demand", "%",
        ))

    with solara.Card("Agent messages (newest first)"):
        with solara.Row():
            solara.Select("Topic", value=topic, values=["all", *TOPICS])
            solara.InputText("Filter by agent or text", value=search, continuous_update=True)
        solara.HTML(unsafe_innerHTML=message_log(model, topic.value, search.value))


@solara.component
def Page():
    first_model = solara.use_memo(CirculaModel, [])
    model = solara.use_reactive(first_model)
    parameters = solara.use_reactive({})
    play_interval = solara.use_reactive(300)
    render_interval = solara.use_reactive(1)
    use_threads = solara.use_reactive(False)
    applied = solara.use_reactive({})
    generation = solara.use_reactive(0)

    def apply_setup():
        """Rebuild the town as soon as any setup control changes."""
        values = parameters.value
        if applied.value and values != applied.value:
            model.value = CirculaModel(**values)
            generation.value += 1     # fresh controls: paused, at day 0
        applied.value = values

    solara.use_effect(apply_setup, [parameters.value])

    solara.Title("CIRCULA-MAS")
    with solara.AppBarTitle():
        solara.Text("CIRCULA-MAS · Community organic waste recovery")

    with solara.Sidebar():
        with solara.Card("Run"):
            # Switching wrapper type recreates the buttons after a setup change, so
            # a finished run does not leave Play and Step disabled. (.key() does
            # not do this here.)
            wrapper = solara.Column if generation.value % 2 else solara.Row
            with wrapper(gap="0px"):
                with solara.Column(gap="0px", style="width:100%"):
                    ModelController(
                        model,
                        model_parameters=parameters,
                        play_interval=play_interval,
                        render_interval=render_interval,
                        use_threads=use_threads,
                    )
            solara.SliderInt("Delay between steps (ms)", value=play_interval, min=50, max=1000, step=50)
            solara.SliderInt("Days per step", value=render_interval, min=1, max=15)
        with solara.Card("Setup (changes restart the run)"):
            ModelCreator(model, MODEL_PARAMS, model_parameters=parameters)
            selected = {**{k: v[0] for k, v in AGENT_COUNTS.items()}, **parameters.value}
            solara.Markdown("**Agents selected:** " + ", ".join(
                f"{selected[name]} {label.lower()}" for name, label in COUNT_LABELS.items()
            ))

    Dashboard(model.value)

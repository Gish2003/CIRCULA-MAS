"""Interactive community map (Plotly)."""

import plotly.graph_objects as go

from circula import config as cfg
from circula.messages import COMPOST, DELIVERY, Performative

ROUTE_COLOURS = (
    "#2563eb", "#9333ea", "#0891b2", "#db2777", "#65a30d",
    "#ea580c", "#4f46e5", "#0d9488", "#b45309", "#475569",
)
MESSAGE_STYLES = {
    # label: (performatives, colour)
    "Accepted": ((Performative.ACCEPT, Performative.CONFIRM), "#16a34a"),
    "Counter-offer": ((Performative.COUNTER,), "#f59e0b"),
    "Rejected": ((Performative.REJECT,), "#dc2626"),
}
ICONS = {"household": "🏠", "restaurant": "🍽️", "market": "🛒"}
SIZES = {"household": 22, "restaurant": 28, "market": 34}


def _street_path(points, offset):
    """Turn stops into right-angled street segments."""
    xs, ys = [], []
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        xs += [x1 + offset, x2 + offset, x2 + offset]
        ys += [y1 + offset, y1 + offset, y2 + offset]
    return xs, ys


def _markers(name, points, text, hover, colour, size, symbol="circle", line="white",
             showlegend=False, textposition="middle center", textsize=13, **marker):
    return go.Scatter(
        x=[p[0] for p in points],
        y=[p[1] for p in points],
        mode="markers+text",
        name=name,
        text=text,
        textposition=textposition,
        textfont=dict(size=textsize),
        hovertext=hover,
        hoverinfo="text",
        showlegend=showlegend,
        marker=dict(size=size, color=colour, symbol=symbol,
                    line=dict(width=2, color=line), **marker),
    )


def community_map(model, show_messages=True):
    figure = go.Figure()

    for index, collector in enumerate(model.collectors):
        count = len(model.collectors)
        offset = (index - (count - 1) / 2) * min(0.12, 0.5 / count)
        xs, ys = _street_path(collector.route, offset)
        figure.add_trace(go.Scatter(
            x=xs, y=ys, mode="lines", name=f"{collector.name} route",
            line=dict(color=ROUTE_COLOURS[index], width=2.5), opacity=0.55, hoverinfo="skip",
        ))

    if show_messages:
        for label, (performatives, colour) in MESSAGE_STYLES.items():
            pairs = {
                (m.sender_pos, m.receiver_pos)
                for m in model.bus.today
                if m.topic in (DELIVERY, COMPOST)
                and m.performative in performatives
                and m.sender_pos and m.receiver_pos
            }
            xs, ys = [], []
            for start, end in pairs:
                xs += [start[0], end[0], None]
                ys += [start[1], end[1], None]
            figure.add_trace(go.Scatter(
                x=xs or [None], y=ys or [None], mode="lines", name=label,
                line=dict(color=colour, width=1.5, dash="dot"), hoverinfo="skip",
            ))

    # Generators: colour = segregation quality
    generators = model.generators
    figure.add_trace(_markers(
        "Generators",
        [g.pos for g in generators],
        [ICONS[g.kind] for g in generators],
        [
            f"<b>{g.name}</b><br>Waste waiting: {g.stock_kg:.1f} kg"
            f"<br>Segregation: {g.effective_segregation:.0%}"
            f"<br>Today's contamination: {g.last_contamination:.0%}"
            f"<br>Home composting: {'yes' if g.home_composter else 'no'}"
            for g in generators
        ],
        colour=[g.effective_segregation for g in generators],
        size=[SIZES[g.kind] for g in generators],
        colorscale=[[0, "#fca5a5"], [0.5, "#fde68a"], [1, "#bbf7d0"]],
        cmin=0.2, cmax=1.0,
    ))

    collectors = model.collectors
    figure.add_trace(_markers(
        "Collectors",
        [c.depot for c in collectors],
        ["🚚"] * len(collectors),
        [
            f"<b>{c.name}</b><br>Load held: {c.load_kg:.0f} / {c.capacity_kg:.0f} kg"
            f"<br>Driven today: {c.km_today:.1f} km (budget {cfg.KM_BUDGET:.0f})<br>"
            + "<br>".join(f"Trust in {k}: {v:.0%}" for k, v in c.memory.items())
            for c in collectors
        ],
        colour="white", size=34, symbol="square", line=list(ROUTE_COLOURS[:len(collectors)]), textsize=18,
    ))

    users = model.users
    figure.add_trace(_markers(
        "Compost users",
        [u.pos for u in users],
        ["🌾"] * len(users),
        [
            f"<b>{u.name}</b><br>Unmet need: {u.need_kg:.0f} kg"
            f"<br>Bought so far: {u.bought_kg:.0f} kg"
            f"<br>Minimum quality: {u.min_quality:.0f}<br>Will pay: {u.wtp:.1f} LKR/kg"
            for u in users
        ],
        colour="#fef3c7", size=34, line="#d97706", textsize=18,
    ))

    facilities = model.facilities
    figure.add_trace(_markers(
        "Facilities",
        [f.pos for f in facilities],
        ["♻️" if f.online else "⛔" for f in facilities],
        [
            f"<b>{f.name}</b> ({'online' if f.online else 'OFFLINE'})"
            f"<br>Received today: {f.received_today:.0f} / {f.receive_cap:.0f} kg"
            f"<br>Active composting: {f.active_kg:.0f} / {f.process_cap:.0f} kg"
            f"<br>Maturing: {f.maturing_kg:.0f} kg"
            f"<br>Compost stock: {f.inventory_kg:.0f} / {f.storage_cap:.0f} kg"
            f"<br>Quality {f.inventory_quality:.0f}, price {f.price:.1f} LKR/kg"
            f"<br>Contamination limit: {f.contam_limit:.0%}"
            f"{' (sorts)' if f.can_sort else ''}"
            for f in facilities
        ],
        colour=["#a7f3d0" if f.online else "#9ca3af" for f in facilities],
        size=52, symbol="hexagon", line="#047857", textsize=22,
    ))
    for f in facilities:
        figure.add_annotation(
            x=f.pos[0], y=f.pos[1] - 1.25, text=f"<b>{f.name}</b>", showarrow=False,
            font=dict(size=12, color="#065f46"),
        )

    axis = dict(
        range=[-1.5, cfg.GRID_SIZE + 0.5], showticklabels=False, zeroline=False,
        gridcolor="#e5e7eb", dtick=2,
    )
    figure.update_layout(
        height=620,
        autosize=True,
        margin=dict(l=0, r=0, t=0, b=0),
        plot_bgcolor="#f8fafc",
        paper_bgcolor="white",
        xaxis=axis,
        yaxis=axis,
        legend=dict(orientation="h", y=-0.01, x=0, font=dict(size=11)),
        uirevision="map",
        hoverlabel=dict(bgcolor="white"),
    )
    return figure

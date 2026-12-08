"""KPI cards, facility panels, time series and the message log."""

import html

import plotly.graph_objects as go

from circula import metrics
from circula.messages import Performative

BADGES = {
    Performative.REQUEST: "#2563eb",
    Performative.PROPOSE: "#7c3aed",
    Performative.COUNTER: "#d97706",
    Performative.ACCEPT: "#16a34a",
    Performative.REJECT: "#dc2626",
    Performative.CONFIRM: "#047857",
    Performative.INFORM: "#6b7280",
}


def kpi_cards(model):
    items = [
        ("Day", f"{model.day} / {model.config.days}"),
        ("Waste diverted", f"{metrics.diversion_rate(model):.1f}%"),
        ("Collection success", f"{metrics.collection_success(model):.1f}%"),
        ("Contamination", f"{metrics.contamination(model):.1f}%"),
        ("Compost demand met", f"{metrics.demand_met(model):.1f}%"),
        ("Unsold compost", f"{metrics.unsold(model):,.0f} kg"),
        ("Landfilled", f"{model.ledger.total_landfill:,.0f} kg"),
        ("Cost per kg", f"{metrics.cost_per_kg(model):.1f} LKR"),
    ]
    cards = "".join(
        '<div style="flex:1 1 130px;background:white;border:1px solid #e5e7eb;'
        'border-radius:10px;padding:10px 14px">'
        f'<div style="font-size:12px;color:#6b7280">{label}</div>'
        f'<div style="font-size:22px;font-weight:600;color:#111827">{value}</div></div>'
        for label, value in items
    )
    return f'<div style="display:flex;flex-wrap:wrap;gap:8px">{cards}</div>'


def _compact(figure, height, title):
    figure.update_layout(
        height=height,
        autosize=True,
        title=dict(text=title, font=dict(size=14), x=0.01, y=0.97),
        margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", y=-0.15, font=dict(size=11)),
        plot_bgcolor="white",
        paper_bgcolor="white",
    )
    figure.update_xaxes(gridcolor="#f1f5f9")
    figure.update_yaxes(gridcolor="#f1f5f9")
    return figure


def capacity_chart(model):
    names = [f.name for f in model.facilities]
    series = [
        ("Receiving today", [f.received_today / f.receive_cap for f in model.facilities], "#2563eb"),
        ("Active composting", [f.active_kg / f.process_cap for f in model.facilities], "#ea580c"),
        ("Compost storage", [f.storage_fill for f in model.facilities], "#16a34a"),
    ]
    figure = go.Figure([
        go.Bar(
            name=label, y=names, x=[100 * v for v in values], orientation="h",
            marker_color=colour, text=[f"{v:.0%}" for v in values], textposition="auto",
        )
        for label, values, colour in series
    ])
    figure.update_layout(barmode="group", xaxis=dict(range=[0, 105], ticksuffix="%"))
    figure.update_yaxes(autorange="reversed")
    return _compact(figure, 300, "Facility capacity in use")


def pipeline_chart(model):
    names = [f.name for f in model.facilities]
    stages = [
        ("Active", [f.active_kg for f in model.facilities], "#ea580c"),
        ("Maturing", [f.maturing_kg for f in model.facilities], "#a16207"),
        ("Finished stock", [f.inventory_kg for f in model.facilities], "#16a34a"),
    ]
    figure = go.Figure([
        go.Bar(name=label, x=names, y=values, marker_color=colour)
        for label, values, colour in stages
    ])
    figure.update_layout(barmode="stack", yaxis=dict(ticksuffix=" kg"))
    return _compact(figure, 300, "Compost batch pipeline")


def time_series(data, columns, title, suffix=""):
    figure = go.Figure([
        go.Scatter(x=data["Day"], y=data[column], name=column, mode="lines")
        for column in columns
    ])
    figure.update_layout(yaxis=dict(ticksuffix=suffix), hovermode="x unified")
    return _compact(figure, 280, title)


def message_log(model, topic="all", search="", limit=80):
    search = search.strip().lower()
    rows = []
    for m in reversed(model.bus.log):
        if topic != "all" and m.topic != topic:
            continue
        if search and search not in f"{m.sender} {m.receiver} {m.text}".lower():
            continue
        rows.append(
            f'<tr><td style="color:#6b7280">{m.day}</td>'
            f'<td><span style="background:{BADGES[m.performative]};color:white;'
            f'border-radius:4px;padding:1px 6px;font-size:11px">{m.performative.value}</span></td>'
            f"<td>{html.escape(m.sender)} → {html.escape(m.receiver)}</td>"
            f"<td>{html.escape(m.text)}</td></tr>"
        )
        if len(rows) >= limit:
            break
    if not rows:
        return '<p style="color:#6b7280">No messages yet. Press Step or ▶.</p>'
    return (
        '<div style="max-height:360px;overflow-y:auto">'
        '<table style="width:100%;font-size:13px;border-collapse:collapse" cellpadding="4">'
        '<tr style="text-align:left;color:#6b7280"><th>Day</th><th>Type</th>'
        "<th>From → To</th><th>Content</th></tr>" + "".join(rows) + "</table></div>"
    )

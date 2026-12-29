"""Prepare a kernel-free Plotly version of the bar-map notebook for the book."""

import argparse
import html
import json
import os
import tempfile
from pathlib import Path

import nbformat
import numpy as np
import plotly.graph_objects as go
import shapely
from shapely.ops import triangulate


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "fwi_europe_bars.ipynb"
DESTINATION = ROOT / "book_europe_bars.ipynb"


def load_notebook_data(start, end):
    """Run only the existing notebook's setup and data-loading cells."""
    notebook = nbformat.read(SOURCE, as_version=4)
    prefixes = ("import os\n", "SYSTEM = ", "def get_token():",
                "dataset = open_store(", "PROJ = ", "def class_labels():")
    namespace = {}
    for prefix in prefixes:
        cells = [cell for cell in notebook.cells
                 if cell.cell_type == "code" and cell.source.startswith(prefix)]
        if len(cells) != 1:
            raise ValueError(f"Expected one notebook setup cell starting with {prefix!r}")
        exec(compile(cells[0].source, str(SOURCE), "exec"), namespace)
        if prefix == "SYSTEM = ":
            namespace.update(START_DATE=start, END_DATE=end)
    return namespace


def ground_trace(frame):
    """Create the water-coloured projected map outline."""
    polygon = shapely.Polygon(frame)
    triangles = [triangle for triangle in triangulate(polygon)
                 if polygon.covers(triangle.representative_point())]
    points = np.array([list(triangle.exterior.coords)[:3] for triangle in triangles]).reshape(-1, 2)
    ids = np.arange(len(points)).reshape(-1, 3)
    return go.Mesh3d(
        x=points[:, 0], y=points[:, 1], z=np.full(len(points), -0.002),
        i=ids[:, 0], j=ids[:, 1], k=ids[:, 2], color="#f1f4f7",
        lighting={"ambient": 1, "diffuse": 0}, hoverinfo="skip", showlegend=False,
    )


def line_trace(paths, centre, scale):
    """Draw coastlines and borders on the ground plane."""
    x, y, z = [], [], []
    for path in paths:
        xy = (path - centre) / scale
        x.extend(xy[:, 0])
        y.extend(xy[:, 1])
        z.extend([0] * len(xy))
        x.append(None)
        y.append(None)
        z.append(None)
    return go.Scatter3d(x=x, y=y, z=z, mode="lines", line={"color": "#777770", "width": 2},
                        hoverinfo="skip", showlegend=False)


def build_figure(ns):
    data = ns["data"]
    longitude, latitude, time = ns["longitude"], ns["latitude"], ns["time_coordinate"]
    values = data.transpose(time, latitude, longitude).values
    valid = np.isfinite(values).any(axis=0)
    if not valid.any():
        raise ValueError("No valid data in the selected date range")
    lon, lat = np.meshgrid(data[longitude].values, data[latitude].values)
    lon, lat = lon[valid], lat[valid]
    names = ns["countries"][valid]
    values = values[:, valid]
    frame = ns["frame"]
    centre = (frame.min(axis=0) + frame.max(axis=0)) / 2
    scale = np.ptp(frame[:, 0])
    corners = (ns["cell_corners"](lon, lat, ns["BAR_WIDTH"]) - centre) / scale
    xy = np.concatenate([corners, corners], axis=1).reshape(-1, 2)

    triangles = np.array([
        [4, 5, 6], [4, 6, 7],
        [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
        [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7],
    ])
    faces = (triangles[None, :, :] + 8 * np.arange(len(lon))[:, None, None]).reshape(-1, 3)
    levels, colours = ns["LEVELS"], ns["COLOURS"]
    colourscale = [[index / (len(colours) - 1), colour] for index, colour in enumerate(colours)]

    def day_values(day):
        present = np.isfinite(day)
        capped = np.minimum(np.maximum(day, 0), ns["HEIGHT_CAP"])
        top = np.round(capped / ns["HEIGHT_CAP"] * ns["BAR_HEIGHT"], 5)
        bottoms = np.where(present, 0.0, np.nan)
        z = np.column_stack([np.repeat(bottoms[:, None], 4, axis=1),
                             np.repeat(top[:, None], 4, axis=1)]).ravel().tolist()
        intensity = np.repeat(np.searchsorted(levels[1:-1], day, side="right"), 8).tolist()
        labels = [f"{value:.1f}" if np.isfinite(value) else "" for value in day]
        return z, intensity, np.repeat(labels, 8).tolist()

    first_z, first_intensity, first_text = day_values(values[0])
    bars = go.Mesh3d(
        x=xy[:, 0], y=xy[:, 1], z=first_z,
        i=faces[:, 0], j=faces[:, 1], k=faces[:, 2],
        intensity=first_intensity, intensitymode="vertex", cmin=0, cmax=len(colours) - 1,
        colorscale=colourscale, showscale=False, flatshading=True,
        lighting={"ambient": 0.7, "diffuse": 0.5, "specular": 0.05},
        customdata=np.repeat([html.escape(str(name)) for name in names], 8),
        text=first_text,
        hovertemplate=f"%{{customdata}}<br>{ns['VARIABLE'].upper()}: %{{text}}<extra></extra>",
        showlegend=False,
    )
    fig = go.Figure(bars)
    fig.add_trace(ground_trace((frame - centre) / scale))
    fig.add_trace(line_trace(ns["land"] + ns["borders"], centre, scale))
    for colour, label in zip(colours, ns["class_labels"]()):
        fig.add_trace(go.Scatter3d(x=[None], y=[None], z=[None], mode="markers",
                                   marker={"size": 6, "color": colour}, name=label))

    dates = ns["dates"]
    date_steps = []
    for date, day in zip(dates, values):
        z, intensity, text = day_values(day)
        date_steps.append({
            "label": date.strftime("%Y-%m-%d"), "method": "restyle",
            "args": [{"z": [z], "intensity": [intensity], "text": [text]}, [0]],
        })
    fig.update_layout(
        title=f"Fire Weather Index — Europe ({ns['RES']:g}° cell {ns['AGGREGATION']})",
        template="plotly_white", height=750, margin={"l": 10, "r": 10, "t": 70, "b": 120},
        legend={"orientation": "h", "x": 0, "y": 1.05, "itemclick": False, "itemdoubleclick": False},
        scene={
            "aspectmode": "data", "dragmode": "turntable",
            "xaxis": {"visible": False}, "yaxis": {"visible": False}, "zaxis": {"visible": False},
            "camera": {"eye": {"x": 0, "y": -1.6, "z": 2.1}},
        },
        sliders=[
            {"active": 0, "currentvalue": {"prefix": "Date: "}, "steps": date_steps, "x": 0.1, "len": 0.85, "y": -0.05},
        ],
    )
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2024-07-01", help="First date, inclusive")
    parser.add_argument("--end", default="2024-07-07", help="Last date, inclusive")
    args = parser.parse_args()
    ns = load_notebook_data(args.start, args.end)
    fig = build_figure(ns)
    start, end = ns["dates"][0], ns["dates"][-1]
    intro = (
        "# Interactive European 3D bar map\n\n"
        f"This browser-only map shows **{start:%d %B %Y} to {end:%d %B %Y}** "
        "from the CEMS Fire Historical ARCO dataset. Use the date slider to change the date, "
        "drag to rotate the map and use the mouse wheel to zoom.\n\n"
        f"Hover over a bar for its country and {ns['VARIABLE'].upper()} value. Values are "
        f"{ns['RES']:g}° cell {ns['AGGREGATION']}s, not country averages. "
        f"Bar height is capped at {ns['HEIGHT_CAP']:g}; colours and hover retain the actual value. "
        "Country names use the cell centre, so a coastal cell can fall outside a country.\n\n"
        "For other dates or settings, run the [original notebook](fwi_europe_bars.ipynb) "
        "with a Jupyter kernel, or regenerate this page as described in the README."
    )
    figure_data = json.loads(fig.to_json())
    figure_data["config"] = {"scrollZoom": True}
    output = nbformat.v4.new_output(
        "display_data", data={"application/vnd.plotly.v1+json": figure_data,
                               "text/plain": "Interactive European FWI bar map"},
    )
    notebook = nbformat.v4.new_notebook(cells=[
        nbformat.v4.new_markdown_cell(intro),
        nbformat.v4.new_code_cell("# Prepared interactive map", outputs=[output],
                                  metadata={"tags": ["remove-input"]}),
    ])
    nbformat.validate(notebook)
    with tempfile.NamedTemporaryFile(dir=ROOT, prefix=".book-bars-", suffix=".tmp", delete=False) as file:
        temporary = Path(file.name)
    try:
        with temporary.open("w", encoding="utf-8") as file:
            json.dump(notebook, file, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        os.replace(temporary, DESTINATION)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"Wrote {DESTINATION.name} ({DESTINATION.stat().st_size / 1_000_000:.1f} MB)")


if __name__ == "__main__":
    main()

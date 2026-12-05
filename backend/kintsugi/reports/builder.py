"""Run report rendering for JSON, Markdown, and HTML."""
import html
import json
from typing import Any, cast

from jinja2 import Template

_HTML = Template("""<!doctype html><html><head><title>Kintsugi run report</title></head>
<body><h1>Run {{ run.id }}</h1><p>Mode: {{ run.mode }}</p>
<pre>{{ summary }}</pre><p>SIM results use deterministic mock tools.</p></body></html>""")


def build_report(run: dict[str, Any], format: str = "json") -> str | dict[str, Any]:
    """Render a labeled report with before/after and held-out scores."""
    report = {
        "run": run,
        "mode": run.get("mode", "SIM"),
        "before": run.get("summary", {}).get("baseline"),
        "after": run.get("summary", {}).get("train"),
        "held_out": run.get("summary", {}).get("held_out"),
        "patches": run.get("summary", {}).get("patches", []),
        "limitations": run.get("summary", {}).get(
            "limitations", ["Scores depend on supplied scenarios."]
        ),
    }
    if format == "json":
        return report
    if format == "md":
        return (f"# Kintsugi run {run.get('id')}\n\nMode: {report['mode']}\n\n"
                f"Train: {report['after']}\n\nHeld-out: {report['held_out']}\n\n"
                f"Limitations: {', '.join(report['limitations'])}")
    if format == "html":
        return cast(str, _HTML.render(run=run, summary=html.escape(json.dumps(report, indent=2))))
    raise ValueError("format must be json, md, or html")

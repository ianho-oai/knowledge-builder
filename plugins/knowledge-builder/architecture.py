"""Portable architecture figure for a private discovery handoff."""
import re
from textwrap import wrap
from urllib.parse import urlsplit
from xml.sax.saxutils import escape


def source_locations(layer):
    labels = []
    for source in layer["sources"]:
        locator = source["locator"]
        try:
            host = urlsplit(locator).hostname or ""
        except ValueError:
            host = ""
        if host:
            label = host.removeprefix("www.")
        elif locator.startswith("Local Git"):
            label = "Local Git checkout"
        else:
            label = "Other cited material"
        if label not in labels:
            labels.append(label)
    if not labels:
        return "No cited originals in this draft"
    shown = labels[:3]
    if len(labels) > 3:
        shown.append(f"+{len(labels)-3} more")
    return ", ".join(shown)


def report_destination(report):
    match = re.search(r"^## Where this should live\n+\*\*([^\n*]+)\*\*", report, re.M)
    return match[1].rstrip(".") if match else "Team-selected destination"


def figure(layer, destination):
    """Static SVG works offline and requires no renderer or hosted assets."""
    ready = bool(layer["topics"])
    locations = source_locations(layer)
    destination = destination if ready else "Continue discovery"
    caption = (f"Knowledge Builder produces private reports and reusable files from cited originals. "
               f"Proposed next step: {destination}." if ready else
               "Discovery produced a process report and an empty reader bundle. Resolve the evidence gaps before choosing a destination.")
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="792" height="324" viewBox="0 0 792 324" role="img" aria-labelledby="title desc">',
             '<title id="title">How this knowledge handoff works</title>', '<desc id="desc">' + escape(caption) + '</desc>',
             '<rect width="792" height="324" rx="12" fill="#fafafa"/>',
             '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10Z" fill="#545454"/></marker></defs>',
             '<g font-family="Arial,Helvetica,sans-serif" fill="#181818">']

    def box(x, y, heading, label, proposed=False):
        dash = ' stroke-dasharray="5 4"' if proposed else ''
        parts.append(f'<rect x="{x}" y="{y}" width="226" height="120" rx="9" fill="#fff" stroke="#878787"{dash}/>')
        parts.append(f'<text x="{x+13}" y="{y+25}" font-size="16" font-weight="bold">{heading}</text>')
        lines = wrap(label, width=24)
        if len(lines) > 4:
            lines = lines[:4]
            lines[-1] = lines[-1].rstrip(",") + "…"
        for i, line in enumerate(lines):
            parts.append(f'<text x="{x+13}" y="{y+49+i*19}" font-size="14">{escape(line)}</text>')

    def arrow(path, proposed=False):
        dash = ' stroke-dasharray="5 4"' if proposed else ''
        parts.append(f'<path d="{path}" fill="none" stroke="#545454" stroke-width="2" marker-end="url(#arrow)"{dash}/>')

    box(16, 16, "Cited originals", locations)
    box(283, 16, "Knowledge Builder", "Existing access → source checks → private local ledger")
    box(550, 16, "For the reviewer", "Summary and detailed discovery report")
    box(283, 185, "Reusable files", "Reader guide, SQLite, JSON, search records and checksums" if ready else "Empty reader dataset and checksum manifest")
    box(550, 185, "If the team approves" if ready else "Next discovery step", destination, True)
    arrow("M242 76H279")
    arrow("M509 76H546")
    arrow("M396 136V180")
    if ready:
        arrow("M509 245H546", True)
    else:
        arrow("M663 136V180", True)
    parts.append('</g></svg>')
    return "\n".join(parts) + "\n", caption


def insert_figure(markdown, caption):
    section = "## Architecture"
    blocks = re.split(r"(?m)(?=^## )", markdown)
    blocks = [block for block in blocks if not block.startswith(section + "\n")]
    index = next((i for i, block in enumerate(blocks) if block.startswith(("## Files you can use\n", "## Connectors and coverage\n"))), len(blocks))
    blocks.insert(index, f"{section}\n\n![How the knowledge handoff works](architecture.svg)\n\n{caption}\n\n")
    return "".join(blocks).rstrip() + "\n"

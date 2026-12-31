#!/usr/bin/env python3
"""Draw docs/readme/install-*.svg, the animated README picture of the install and the first task.

  python scripts/install_svg.py

Writes four files: dark and light, for desktop (880 wide) and for phones (340 wide).
Left: the install command, what it prints and what is there afterwards. Right: a task typed
with /foreman:dispatch and the plan it prints. The plan is the real output of `plan.py check`
on examples/feature-plan.json; names, counts and models come from the manifests, agents/,
skills/ and routing.json, so the script stops when they no longer fit. The terminal lines are
what Claude Code 2.1.358 printed on 2026-12-31, the last one cut after "not yet set".
Standard library only, and the output is deterministic. SMIL only, so it animates inside a
README <img>.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
from html import escape
from itertools import groupby, pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "readme"
PLAN = ROOT / "examples" / "feature-plan.json"
DISPATCH = ROOT / "skills" / "dispatch"
sys.path.insert(0, str(DISPATCH / "scripts"))
import plan  # noqa: E402

THEMES = {
    "dark": {
        "canvas": "#0b1012",
        "paper": "#12191d",
        "edge": "rgba(255,255,255,.13)",
        "text": "#eef2f5",
        "dim": "#9ba8b2",
        "accent": "#60a5fa",
        "tint": "rgba(96,165,250,.14)",
        "done": "#4ade80",
    },
    "light": {
        "canvas": "#f4f6f8",
        "paper": "#ffffff",
        "edge": "rgba(11,16,18,.16)",
        "text": "#10181d",
        "dim": "#56636d",
        "accent": "#2563eb",
        "tint": "rgba(37,99,235,.09)",
        "done": "#15803d",
    },
}
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"

Box = tuple[float, float, float, float]


# what the repo says


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def printed_plan() -> tuple[str, str, list[str], list[list[str]], str]:
    """What `plan.py check` prints for the example: summary, model mix, head, rows, result."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = plan.cmd_check(ROOT, str(PLAN), False)
    lines = out.getvalue().splitlines()
    assert code == 0 and lines[-1] == "result: ok", lines
    summary, models = lines[0].split(" | models: ")
    head, _, *rows = [[c.strip() for c in line.strip("|").split("|")] for line in lines[1:-1]]
    return summary, f"models: {models}", head, rows, lines[-1]


MANIFEST = load(ROOT / ".claude-plugin" / "plugin.json")
MARKET = load(ROOT / ".claude-plugin" / "marketplace.json")["name"]
NAME = MANIFEST["name"]
COMMAND = f"claude plugin install {NAME} --marketplace " + MANIFEST["repository"].removeprefix(
    "https://github.com/"
)
assert COMMAND in (ROOT / "README.md").read_text(encoding="utf-8"), "README has another command"
assert len(MANIFEST["userConfig"]) == 1, "the last terminal line speaks of one option"
PRINTED = [
    ("ok", f"Successfully added marketplace: {MARKET} (declared in user settings)"),
    ("ok", f"Successfully installed plugin: {NAME}@{MARKET} (scope: user)"),
    ("out", "1 userConfig option not yet set"),
]

SKILLS = {"dispatch": "splits a task and runs it", "new-agent": "writes and checks agents"}
assert set(SKILLS) == {p.parent.name for p in ROOT.glob("skills/*/SKILL.md")}, "other skills"
ROUTING = load(DISPATCH / "routing.json")
TIERS = {
    model: [
        route["agent"].removeprefix(f"{NAME}:")
        for route in ROUTING["kinds"].values()
        if route["model"] == model
    ]
    for model in ROUTING["ladder"]
}
AGENTS = sorted(agent for agents in TIERS.values() for agent in agents)
assert AGENTS == sorted(p.stem for p in ROOT.glob("agents/*.md")), "agents differ from the routes"
LANDS = f"Now in all your projects: {len(SKILLS)} skills, {len(AGENTS)} agents"

REQUEST = f"/{NAME}:dispatch {load(PLAN)['task']}"
SUMMARY, MODELS, HEAD, ROWS, RESULT = printed_plan()


# one picture on one clock


def num(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".")


def wrap(text: str, width: int) -> list[str]:
    lines = [""]
    for word in text.split():
        if lines[-1] and len(lines[-1]) + 1 + len(word) > width:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return lines


def say(x: float, y: float, text: str, kind: str = "", anchor: str = "") -> str:
    """One text. kind: m mono, b bold, d dim, a accent, and the size classes of write()."""
    label = f' class="{kind}"' if kind else ""
    place = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text{label} x="{num(x)}" y="{num(y)}"{place}>{escape(text)}</text>'


class Picture:
    """Opens on its finished state, clears it, and builds it again on one clock."""

    def __init__(self, theme: str, phone: bool, clock: float, clear: float) -> None:
        self.color = THEMES[theme]
        self.file = f"install-{theme}{'-phone' if phone else ''}.svg"
        self.width = 340 if phone else 880
        self.clock = clock
        self.clear = clear
        self.parts: list[str] = []

    def add(self, *parts: str) -> None:
        self.parts.extend(parts)

    def track(self, name: str, points: list[tuple], jump: bool = False) -> str:
        """One attribute over the whole loop. It holds a value or eases to the next one."""
        points = [*points, (self.clock, points[-1][1])]
        times = ";".join(num(at / self.clock) for at, _ in points)
        values = ";".join(
            " ".join(map(num, value)) if isinstance(value, tuple) else num(value)
            for _, value in points
        )
        mode = 'calcMode="discrete"'
        if not jump:
            eases = ["0 0 1 1" if a[1] == b[1] else ".3 .7 .2 1" for a, b in pairwise(points)]
            mode = f'calcMode="spline" keySplines="{";".join(eases)}"'
        return (
            f'<animate attributeName="{name}" dur="{num(self.clock)}s" '
            f'repeatCount="indefinite" keyTimes="{times}" values="{values}" {mode}/>'
        )

    def enter(self, at: float, content: str) -> str:
        """There at rest, gone at the clear, in again at its beat."""
        points = [(0, 1), (self.clear, 1), (self.clear + 0.3, 0), (at, 0), (at + 0.3, 1)]
        return f'<g opacity="1">{self.track("opacity", points)}{content}</g>'

    def carry(self, leave: float, way: tuple[float, float], content: str) -> str:
        """Like enter, but it starts `way` off its own place and travels there."""
        gone = self.clear + 0.3
        shown = [(0, 1), (self.clear, 1), (gone, 0), (leave, 0), (leave + 0.3, 1)]
        moves = [(0, (0, 0)), (gone, (0, 0)), (gone + 0.01, way), (leave, way)]
        moves.append((leave + 0.6, (0, 0)))
        slide = self.track("transform", moves).replace(
            "<animate ", '<animateTransform type="translate" ', 1
        )
        return f'<g opacity="1">{self.track("opacity", shown)}{slide}{content}</g>'

    def typed(self, name: str, box: Box, start: float, end: float, text: str, line: str) -> str:
        """Uncovers a line character by character between start and end."""
        x, y, width, height = box
        count, back = len(text), self.clear + 0.35
        steps = [
            (start + (end - start) * i / count, width * i / count) for i in range(1, count + 1)
        ]
        size = self.track("width", [(0, width), (back, 0), *steps], jump=True)
        shown = [(0, 1), (self.clear, 1), (self.clear + 0.3, 0), (back, 0), (back + 0.02, 1)]
        return (
            f'<clipPath id="in-{name}"><rect x="{num(x)}" y="{num(y)}" width="{num(width)}" '
            f'height="{num(height)}">{size}</rect></clipPath><g clip-path="url(#in-{name})">'
            f'<g opacity="1">{self.track("opacity", shown)}{line}</g></g>'
        )

    def frame(self, stops: list[tuple[float, Box]]) -> str:
        """The one blue frame: it fades in at the first stop and moves to the others."""
        rest, gone, shown = stops[-1][1], self.clear + 0.3, stops[0][0]
        moves = self.track(
            "opacity", [(0, 1), (self.clear, 1), (gone, 0), (shown - 0.3, 0), (shown, 1)]
        )
        for i, name in enumerate(("x", "y", "width", "height")):
            points = [(0, rest[i]), (gone, rest[i]), (gone + 0.01, stops[0][1][i])]
            for (_, before), (at, box) in pairwise(stops):
                points += [(at - 0.6, before[i]), (at, box[i])]
            if len({value for _, value in points}) > 1:
                moves += self.track(name, points)
        return self.box(rest, 6, "tint", f'{self.color["accent"]}" stroke-width="1.5', moves)

    def box(self, box: Box, radius: float, fill: str, stroke: str = "", inside: str = "") -> str:
        x, y, width, height = map(num, box)
        return (
            f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
            f'rx="{num(radius)}" fill="{self.color[fill]}" '
            f'stroke="{stroke or self.color["edge"]}"'
            f"{f'>{inside}</rect>' if inside else '/>'}"
        )

    def line(self, path: str, color: str = "edge", width: float = 1) -> str:
        return (
            f'<path d="{path}" fill="none" stroke="{self.color[color]}" '
            f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'
        )

    def check(self, x: float, y: float) -> str:
        return self.line(f"M{num(x)} {num(y)}l3.6 3.8 7-8", "done", 2.2)

    def panel(self, box: Box, head: float, pad: float, title: str, where: str) -> str:
        """A paper card with a title on the left and its place on the right."""
        x, y, width, _ = box
        low = y + head / 2 + 5
        return (
            self.box(box, 10, "paper")
            + self.line(f"M{num(x)} {num(y + head + 0.5)}h{num(width)}")
            + say(x + pad, low, title, "t b")
            + say(x + width - pad, low, where, "s d", "end")
        )

    def write(self, height: float, title: str, about: str, sizes: dict[str, float]) -> None:
        """sizes: class name to font size in px. about: the whole story in words."""
        width, color = self.width, self.color
        size = "".join(f".{key}{{font-size:{value}px}}" for key, value in sizes.items())
        body = "\n".join(self.parts)
        text = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{num(height)}" '
            f'viewBox="0 0 {width} {num(height)}" role="img" aria-labelledby="in-t in-d">\n'
            f'<title id="in-t">{escape(title)}</title>\n<desc id="in-d">{escape(about)}</desc>\n'
            f"<style>text{{font-family:{SANS};fill:{color['text']}}}"
            f".m{{font-family:{MONO}}}.d{{fill:{color['dim']}}}"
            f".a{{fill:{color['accent']}}}.b{{font-weight:600}}{size}</style>\n"
            f"{self.box((0.5, 0.5, width - 1, height - 1), 14, 'canvas')}\n{body}\n</svg>\n"
        )
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / self.file
        path.write_bytes(text.encode("utf-8"))
        print(f"wrote {path.relative_to(ROOT).as_posix()} ({len(text.encode()) / 1024:.1f} KB)")


# the picture


def draw(theme: str, phone: bool) -> None:
    if phone:
        x, y, width, ax, awidth, pad = 10, 10, 320, 10, 320, 14
        head, mono, small, row, space, line, pitch = 36, 11, 11, 20, 12, 18, 21
        sizes = {"t": 14, "s": 11, "c": 11, "n": 11}
        columns = {"wave": 0, "id": 36, "agent": 104, "model": 220}
    else:
        x, y, width, ax, awidth, pad = 20, 20, 412, 446, 414, 16
        head, mono, small, row, space, line, pitch = 40, 13, 12, 23, 14, 20, 22
        sizes = {"t": 15, "s": 12.5, "c": 13, "n": 12}
        columns = {"wave": 0, "id": 46, "agent": 126, "model": 254, "effort": 316}
    char, thin = 0.6 * mono, 0.6 * small

    # the beats
    said = 1.3
    printed = said + 1.7
    listed = printed + 1.2
    picked = listed + 1.0
    ask = picked + 0.3
    sent = ask + 1.9
    chosen = sent + 0.8
    planned = chosen + 0.3
    waves = [planned + 0.9 + 0.75 * i for i in range(len({r[0] for r in ROWS}))]
    passed = waves[-1] + 0.8
    pic = Picture(theme, phone, round(passed + 3.4, 1), 0.9)

    # the terminal
    ink, low = x + pad, y + head + (24 if phone else 28)
    under = [say(ink, low, "$", "m c a")]
    parts = wrap(COMMAND, int((width - 2 * pad - 2 * char) / char))
    start = said
    for i, part in enumerate(parts):
        end = start + 1.5 * len(part) / len(COMMAND)
        place = (ink + 2 * char - 1, low - mono - 2, len(part) * char + 14, 20)
        under.append(
            pic.typed(f"c{i}", place, start, end, part, say(ink + 2 * char, low, part, "m c b"))
        )
        start = end
        low += row
    last = (0.0, 0.0, 0.0, 0.0)
    for i, (kind, text) in enumerate(PRINTED):
        rows = wrap(text, int((width - 2 * pad - 2 * char - 3) / char))
        mark = pic.check(ink, low - 0.34 * mono) if kind == "ok" else ""
        texts = "".join(
            say(ink + 2 * char + 3, low + j * (row - 4), part, "m c d")
            for j, part in enumerate(rows)
        )
        under.append(pic.enter(printed + 0.35 * i, mark + texts))
        high = (row - 4) * len(rows)
        if kind == "ok":
            last = (ink - 6, low - mono - 3, width - 2 * pad + 12, high + 6)
        low += high + 5
    top = low - 3

    # what is there now: the skills, then the agents by the model they run on
    tiers = [
        (model, wrap(", ".join(agents), 40 if phone else 60)) for model, agents in TIERS.items()
    ]
    more = sum(len(names) - 1 for _, names in tiers)  # second lines, set closer
    lines = len(SKILLS) + len(tiers) + more
    end = top + 38 + pitch * lines - 5 * more + 12

    # the plan
    ay = end + 10 if phone else y
    left, right = ax + pad - 2, ax + awidth - pad + 2
    prompt = wrap(REQUEST, int((right - left - 24 - 2 * thin) / thin))
    asked: Box = (left, ay + head + space, right - left, 20 + (row - 4) * len(prompt))
    chip: Box = (left, asked[1] + asked[3] + space, 0, 28)
    note_y = chip[1] + chip[3] + space
    fixed = 93 + 6 * len(waves)  # the plan's box without its lines
    note_h = fixed + line * (len(ROWS) + 1)
    done = note_y + note_h + 12
    if not phone:
        end = done = max(end, done)
        pitch = (end - 12 - top - 38) / lines
        note_h = done - 12 - note_y
        line = (note_h - fixed) / (len(ROWS) + 1)
    pic.add(
        pic.panel((x, y, width, end - y), head, pad, "Install once", "your terminal"),
        pic.panel((ax, ay, awidth, done - ay), head, pad, "Then give it a task", "Claude Code"),
    )

    shelf: Box = (ink - 6, top, width - 2 * pad + 12, end - 12 - top)
    words, at = say(ink + 8, top + 18, LANDS, "s d"), top + 28
    spot: Box = (ink - 1, at, width - 2 * pad + 2, pitch - 1)
    names = max(len(f"{NAME}:{skill}") for skill in SKILLS) * thin + 14
    for skill, text in SKILLS.items():
        base = at + pitch / 2 + 3.6
        words += say(ink + 8, base, f"{NAME}:{skill}", "m n b") + say(
            ink + 8 + names, base, text, "s d"
        )
        at += pitch
    words += pic.line(f"M{num(ink + 8)} {num(at + 2.5)}h{num(width - 2 * pad - 16)}")
    at += 5
    for model, agents in tiers:
        words += say(ink + 8, at + pitch / 2 + 3.6, model, "m n b")
        for part in agents:
            words += say(ink + 8 + 6 * thin + 12, at + pitch / 2 + 3.6, part, "s d")
            at += pitch - 5
        at += 5

    label = f"{NAME}:dispatch"
    chip = (*chip[:2], len(label) * thin + 0.52 * 12 * small + 42, chip[3])
    note: Box = (left, note_y, right - left, note_h)
    pic.add(
        pic.box(asked, 8, "canvas"),
        pic.enter(listed, pic.box(shelf, 8, "canvas")),
        pic.enter(chosen, pic.box(chip, 6, "canvas")),
        pic.enter(planned, pic.box(note, 8, "canvas")),
    )

    # the plan's text, one group for each wave
    inner, base = left + 13, note_y + 23
    text = say(inner, base, SUMMARY, "m n b") + say(inner, base + line, MODELS, "m n d")
    base += line + 25
    text += "".join(say(inner + off, base, name, "m n d") for name, off in columns.items())
    text += pic.line(f"M{num(inner)} {num(base + 7.5)}h{num(right - left - 26)}")
    groups, bands = [pic.enter(planned, text)], []
    base += 7
    for beat, (_, group) in zip(waves, groupby(ROWS, key=lambda r: r[0]), strict=True):
        rows = list(group)
        bands.append((left + 6, base + 3, right - left - 12, line * len(rows)))
        text = ""
        for cells in rows:
            for name, off in columns.items():
                kind = {"id": "m n b", "model": "m n"}.get(name, "m n d")
                text += say(inner + off, base + 3 + line / 2 + 4, cells[HEAD.index(name)], kind)
            base += line
        groups.append(pic.enter(beat - 0.3, text))
        base += 6
    result: Box = (left + 6, base + 4, right - left - 12, 26)
    mark = result[1] + 17.2
    text = pic.check(inner, mark - 4) + say(inner + 19, mark, RESULT, "m n b")
    text += say(right - 13, mark, "before any agent starts", "s d", "end")
    groups.append(pic.enter(passed - 0.3, text))

    # the one highlight, from the installed plugin to the checked plan
    stops = [(printed + 1.0, last), (picked, spot), (chosen, chip)]
    stops += list(zip(waves, bands, strict=True)) + [(passed, result)]
    pic.add(pic.frame(stops), *under, pic.enter(listed, words))

    low, start = asked[1] + 10 + small, ask
    pic.add(say(left + 12, low, ">", "m n a"))
    for i, part in enumerate(prompt):
        end = start + (sent - 0.2 - ask) * len(part) / len(REQUEST)
        place = (left + 11 + 2 * thin, low - small - 2, len(part) * thin + 12, 18)
        words = say(left + 12 + 2 * thin, low, part, "m n b")
        pic.add(pic.typed(f"r{i}", place, start, end, part, words))
        start = end
        low += row - 4

    icon_x, icon_y = chip[0] + 11, chip[1] + chip[3] / 2
    icon = f"M{num(icon_x)} {num(icon_y - 6.5)}h6l4 4v9h-10zm6 0v4h4"
    goal = (icon_x + 18, icon_y + 4.2)
    way = (ink + 8 - goal[0], spot[1] + pitch / 2 + 3.6 - goal[1])
    loaded = (
        f'<text class="s" x="{num(goal[0])}" y="{num(goal[1])}"><tspan class="m n b">{label}'
        '</tspan><tspan class="d" dx="7">skill loaded</tspan></text>'
    )
    pic.add(pic.carry(chosen - 0.6, way, pic.line(icon, "accent", 1.3) + loaded), *groups)

    steps = "; ".join(
        f"wave {wave}: "
        + ", ".join(
            f"{r[HEAD.index('id')]} to {r[HEAD.index('agent')]} on {r[HEAD.index('model')]}"
            for r in group
        )
        for wave, group in groupby(ROWS, key=lambda r: r[0])
    )
    pic.write(
        done + (10 if phone else 20),
        f"Install {NAME}, then give it a task",
        f"In a terminal, {COMMAND} adds the marketplace and installs the plugin. Now there are "
        f"{len(SKILLS)} skills, {' and '.join(SKILLS)}, and {len(AGENTS)} agents: "
        + "; ".join(f"{', '.join(agents)} on {model}" for model, agents in TIERS.items())
        + f". In Claude Code someone types {REQUEST}. The dispatch skill loads and prints its "
        f"plan. {SUMMARY}, {MODELS}. {steps}. {RESULT}, before any agent starts.",
        sizes,
    )


def main() -> int:
    for theme in THEMES:
        for phone in (False, True):
            draw(theme, phone)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

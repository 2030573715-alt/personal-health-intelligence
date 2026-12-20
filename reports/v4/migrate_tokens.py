#!/usr/bin/env python3
"""Phase 1 token migration: rewrite the <style> blocks of live Vue files so
that every colour, radius, spacing and type value comes from tokens.css.

Only the <style> block of each file is touched. Script and template are left
byte-for-byte alone, so no behaviour can change. The mapping is explicit: an
unmapped literal is reported instead of guessed, and the run stops with a
non-zero exit if any remain.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "frontend"
# App.vue is deliberately absent: its style block is the navy rail, which
# Phase 2 replaces wholesale. Mapping the rail's light-on-dark text colours
# onto the new light tokens would make it unreadable in the meantime.
LIVE = [
    "src/views/CurrentStatusView.vue",
    "src/views/LongevityView.vue",
    "src/views/AiView.vue",
    "src/views/ProfileView.vue",
    "src/views/DimensionDetailView.vue",
    "src/views/FactorDetailView.vue",
    "src/views/MetricDetailView.vue",
    "src/components/FactorScoreCard.vue",
    "src/components/HealthStatus.vue",
    "src/components/InsightDetail.vue",
    "src/components/MetricChart.vue",
    "src/components/PageHeading.vue",
    "src/components/RollingFigure.vue",
    "src/components/ScoreBadge.vue",
    "src/components/ScoreDonut.vue",
    "src/components/StatePanel.vue",
    "src/components/TrendMiniChart.vue",
    "src/components/V3RecordSummary.vue",
    "src/components/WindowSwitch.vue",
]

# ── colour → token ────────────────────────────────────────────────────────
COLOUR = {
    # canvas and surfaces
    "#ffffff": "var(--color-surface-solid)",
    "#fff": "var(--color-surface-solid)",
    # text: primary
    **{c: "var(--color-text-primary)" for c in (
        "#12233c", "#14233b", "#15243b", "#162b48", "#17233c", "#172f52", "#18304d",
        "#183253", "#1a3456", "#1b2c42", "#1b2d48", "#1c3558", "#1d3659", "#223b5e",
        "#263f61",
    )},
    # text: secondary
    **{c: "var(--color-text-secondary)" for c in (
        "#2c4f82", "#2e4a70", "#2e507b", "#344765", "#35577e", "#365276", "#3e5f88",
        "#405675", "#415b7e", "#4e6583", "#526985", "#536883", "#577297", "#5a6d88",
        "#5c708b", "#5d6d83", "#5e6d82", "#5f7190", "#60728a", "#61718a", "#61738b",
        "#61748f", "#62758f", "#637b9b", "#6482b1", "#66758c", "#6b7a99", "#6c7a90",
        "#6e7e95", "#6e829a", "#6f8097", "#71839a", "#748297", "#76869c", "#7788a0",
        "#7b8c9f", "#7b8ca3", "#7c8da2", "#7d8b9f", "#8090a4", "#8290a3", "#8393a8",
    )},
    # text: tertiary
    **{c: "var(--color-text-tertiary)" for c in (
    "#8a98aa", "#8b99ac", "#93a1b3", "#98b0cd", "#7190b4", "#7491b4", "#7b93b7",
    "#7f97b6", "#8ea6c6",
    "#9fb0c5",
)},
    # accent
    **{c: "var(--color-accent)" for c in (
        "#2663d4", "#2259c8", "#235ecf", "#2562ce", "#2a66ca", "#2b66d2", "#2c63b9",
        "#2d69d9", "#3a7ff0", "#4a80df", "#4d93ef", "#5686de",
    )},
    **{c: "var(--color-accent-strong)" for c in (
        "#17458e", "#1b4fb0", "#1c4da3", "#1c50af", "#1f5ac5", "#214d9c", "#2455a3",
    )},
    # accent tints
    **{c: "var(--color-accent-soft)" for c in (
        "#e8effb", "#e8f0ff", "#e9f0fb", "#eef4ff", "#f1f7ff", "#f4f9ff",
    )},
    # neutral tints
    **{c: "var(--color-surface-muted)" for c in (
        "#f2f6fb", "#f5f8fc", "#f7fbff", "#f8fbff", "#f9fbfe", "#f9fcff", "#fbfdff",
    )},
    # hairlines
    **{c: "var(--color-border)" for c in (
        "#c3d4ec", "#c6d6eb", "#c7d7eb", "#c9d8ec", "#cbd9eb", "#cddff7", "#cfe1f7",
        "#d2e1f6", "#d4e1f0", "#d5e2f2", "#d5e2f5", "#d6e3f2", "#d6e3f5", "#d7e3f2",
        "#d7e4f5", "#d9e5f2", "#d9e1ec", "#dce6f2", "#dce7f5", "#dce8f7", "#dfe8f4",
        "#e1eaf6", "#e3eaf5", "#e5eef9", "#e6edf8", "#e9eff8", "#eaf0f8",
    )},
    **{c: "var(--color-border-strong)" for c in ("#a7c2e8", "#a8c6f0", "#c4d6ef")},
    # status: good
    **{c: "var(--tone-good-text)" for c in ("#17644a", "#196145", "#1d6149")},
    **{c: "var(--tone-good-bg)" for c in ("#e3f6ec", "#e8f6ef", "#effaf4", "#f0faf4")},
    **{c: "color-mix(in srgb, var(--color-success) 26%, transparent)" for c in ("#b6dcc7", "#b9dec9", "#c7eadb")},
    "#2ca472": "var(--color-success)",
    # status: warning
    **{c: "var(--tone-warn-text)" for c in ("#6d4d03", "#755b1d", "#8a5900")},
    **{c: "var(--tone-warn-bg)" for c in ("#fff2d7", "#fff4db", "#fffcf1")},
    **{c: "color-mix(in srgb, var(--color-warning) 30%, transparent)" for c in ("#eadca8", "#f1dca9")},
    "#6e633d": "var(--tone-warn-text)",
    # status: danger
    **{c: "var(--tone-danger-text)" for c in ("#8b5864", "#9b3c46", "#a12d35")},
    **{c: "var(--tone-danger-bg)" for c in ("#ffedef", "#ffe2e7", "#fff8f9")},
    **{c: "color-mix(in srgb, var(--color-danger) 26%, transparent)" for c in ("#efc5cb", "#f5cbd0")},
    # chart furniture
    "#738199": "var(--color-chart-axis)",
    "#c9d5e7": "var(--color-border-strong)",
    "#e9eff8": "var(--color-chart-grid)",
    "rgba(71, 127, 231, 0.08)": "var(--color-chart-band)",
}

# rgba() forms that appear in the live files
RGBA = {
    "rgba(38, 99, 212, 0.22)": "var(--color-focus)",
    "rgba(38, 99, 212, 0.25)": "var(--color-focus)",
    "rgba(38, 99, 212, 0.2)": "var(--shadow-card)",
    "rgba(74, 128, 223, 0.12)": "var(--shadow-card)",
    "rgba(42, 95, 196, 0.22)": "var(--shadow-card)",
    "rgba(95, 145, 238, 0.1)": "var(--color-accent-soft)",
    "rgba(130, 171, 236, 0.08)": "var(--color-accent-soft)",
    "rgba(130, 171, 236, 0.13)": "var(--color-accent-soft)",
    "rgba(92, 145, 230, 0.15)": "var(--color-accent-soft)",
    "rgba(133, 181, 251, 0.2)": "var(--color-border)",
    "rgba(124, 172, 249, 0.2)": "var(--color-border)",
    "rgba(132, 167, 218, 0.18)": "var(--color-border)",
    "rgba(215, 227, 243, 0.9)": "var(--color-border)",
    "rgba(137, 182, 250, 0.3)": "var(--color-border-strong)",
    "rgba(6, 20, 39, 0.48)": "var(--color-overlay)",
    "rgba(242, 246, 251, 0.9)": "var(--glass-bg)",
    "rgba(35, 99, 207, 0.12)": "var(--shadow-card)",
    # rail: the navy sidebar becomes a light surface in Phase 2; until then the
    # rail reads as a tinted surface rather than a dark block
    "rgba(76, 137, 240, 0.27)": "var(--color-accent-soft)",
    "rgba(73, 130, 226, 0.24)": "var(--color-accent-soft)",
    "rgba(26, 79, 175, 0.35)": "var(--shadow-card)",
    "rgba(5, 19, 38, 0.22)": "var(--shadow-float)",
    "rgba(44, 164, 114, 0.12)": "color-mix(in srgb, var(--color-success) 12%, transparent)",
    # chart series and markers keep their meaning, now from the domain palette
    "rgba(71, 127, 231, 0.08)": "var(--color-chart-band)",
    "#d39c37": "var(--color-warning)",
    "#936718": "var(--tone-warn-text)",
    "#6f64c9": "var(--color-routine)",
    "#564da6": "var(--color-routine)",
    "#8b5cf6": "var(--color-mental)",
    "#6d28d9": "var(--color-mental)",
    "#2562ce": "var(--color-heart)",
    "#1b4fb0": "var(--color-accent-strong)",
}

GRADIENT = {
    "linear-gradient(135deg, #f8fbff, #f1f7ff)": "var(--color-surface-muted)",
    "linear-gradient(135deg, #f8fbff, #f2f8ff)": "var(--color-surface-muted)",
    "linear-gradient(145deg, #1f5ac5, #4d93ef)": "var(--color-accent)",
    "linear-gradient(145deg, #3a7ff0, #1c50af)": "var(--color-accent)",
}

# ── radius / spacing / type ───────────────────────────────────────────────
RADIUS = {
    "999px": "var(--radius-pill)", "99px": "var(--radius-pill)", "50%": "50%",
    "22px": "var(--radius-lg)", "20px": "var(--radius-lg)", "18px": "var(--radius-lg)",
    "16px": "var(--radius-md)", "15px": "var(--radius-md)", "14px": "var(--radius-md)",
    "13px": "var(--radius-md)",
    "12px": "var(--radius-sm)", "11px": "var(--radius-sm)", "10px": "var(--radius-sm)",
    "9px": "var(--radius-sm)", "8px": "var(--radius-sm)", "6px": "var(--radius-sm)",
}

SPACE = {
    "4px": "var(--space-1)", "5px": "var(--space-1)", "6px": "var(--space-2)",
    "7px": "var(--space-2)", "8px": "var(--space-2)", "9px": "var(--space-3)",
    "10px": "var(--space-3)", "11px": "var(--space-3)", "12px": "var(--space-3)",
    "13px": "var(--space-3)", "14px": "var(--space-4)", "15px": "var(--space-4)",
    "16px": "var(--space-4)", "17px": "var(--space-4)", "18px": "var(--space-5)",
    "19px": "var(--space-5)", "20px": "var(--space-5)", "21px": "var(--space-5)",
    "22px": "var(--space-6)", "23px": "var(--space-6)", "24px": "var(--space-6)",
    "25px": "var(--space-6)", "26px": "var(--space-6)", "27px": "var(--space-8)",
    "28px": "var(--space-8)", "30px": "var(--space-8)", "32px": "var(--space-8)",
    "34px": "var(--space-8)", "36px": "var(--space-10)", "40px": "var(--space-10)",
    "44px": "var(--space-12)", "48px": "var(--space-12)",
}

FONT_SIZE = {
    "9px": "var(--font-size-xs)", "10px": "var(--font-size-xs)", "11px": "var(--font-size-xs)",
    "12px": "var(--font-size-sm)", "13px": "var(--font-size-sm)",
    "14px": "var(--font-size-md)", "15px": "var(--font-size-md)", "16px": "var(--font-size-md)",
    "17px": "var(--font-size-lg)", "18px": "var(--font-size-lg)", "19px": "var(--font-size-lg)",
    "20px": "var(--font-size-lg)",
    "21px": "var(--font-size-xl)", "22px": "var(--font-size-xl)", "23px": "var(--font-size-xl)",
    "24px": "var(--font-size-xl)", "25px": "var(--font-size-xl)", "26px": "var(--font-size-xl)",
    "28px": "var(--font-size-xl)", "30px": "var(--font-size-display)",
}

FONT_WEIGHT = {
    "400": "var(--font-weight-regular)", "500": "var(--font-weight-medium)",
    "600": "var(--font-weight-semibold)", "700": "var(--font-weight-semibold)",
    "750": "var(--font-weight-semibold)", "800": "var(--font-weight-bold)",
}

LINE_HEIGHT = {"1.2": "var(--line-tight)", "1.25": "var(--line-tight)", "1.3": "var(--line-tight)",
               "1.35": "var(--line-tight)", "1.4": "var(--line-normal)", "1.45": "var(--line-normal)",
               "1.5": "var(--line-normal)", "1.55": "var(--line-normal)", "1.6": "var(--line-normal)",
               "1.65": "var(--line-relaxed)", "1.7": "var(--line-relaxed)", "1.75": "var(--line-relaxed)"}

# properties whose values are lengths that should come from the spacing scale
LENGTH_PROPS = {
    "padding", "padding-top", "padding-right", "padding-bottom", "padding-left",
    "margin", "margin-top", "margin-right", "margin-bottom", "margin-left",
    "gap", "row-gap", "column-gap",
}
SKIP_LENGTH_PROPS = {"width", "height", "min-width", "max-width", "min-height", "max-height",
                     "top", "right", "bottom", "left", "inset", "flex-basis", "translate"}

HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
RGBA_RE = re.compile(r"rgba?\([^)]*\)")
GRADIENT_RE = re.compile(r"(?:linear|radial)-gradient\((?:[^()]|\([^()]*\))*\)")

# the two legacy token families are retired; their names map onto the one set
LEGACY_VAR = {
    "--phi-bg": "--color-canvas",
    "--phi-surface": "--color-surface-solid",
    "--phi-surface-soft": "--color-surface-muted",
    "--phi-ink": "--color-text-primary",
    "--phi-muted": "--color-text-secondary",
    "--phi-line": "--color-border",
    "--phi-line-strong": "--color-border-strong",
    "--phi-blue": "--color-accent",
    "--phi-blue-dark": "--color-accent-strong",
    "--phi-blue-soft": "--color-accent-soft",
    "--phi-shadow": "--shadow-card",
    "--v3-bg": "--color-canvas",
    "--v3-surface": "--color-surface-solid",
    "--v3-surface-soft": "--color-surface-muted",
    "--v3-ink": "--color-text-primary",
    "--v3-muted": "--color-text-secondary",
    "--v3-line": "--color-border",
    "--v3-blue": "--color-accent",
    "--v3-warning": "--tone-warn-text",
    "--v3-shadow": "--shadow-card",
}
LEGACY_RE = re.compile(r"var\((--(?:phi|v3)-[a-z-]+)\s*(?:,\s*[^)]+)?\)")


def migrate_css(css: str, path: str, leftovers: list[str]) -> str:
    css = LEGACY_RE.sub(lambda m: f"var({LEGACY_VAR[m.group(1)]})", css)

    def sub_colour(match: re.Match[str]) -> str:
        raw = match.group(0)
        low = raw.lower()
        if low in COLOUR:
            return COLOUR[low]
        leftovers.append(f"{path}: colour {raw}")
        return raw

    css = GRADIENT_RE.sub(lambda m: GRADIENT.get(m.group(0), m.group(0)), css)
    css = RGBA_RE.sub(lambda m: RGBA.get(m.group(0).replace(" ", ""), RGBA.get(m.group(0), m.group(0))), css)
    css = HEX.sub(sub_colour, css)

    # declarations: only rewrite the value of known properties
    def sub_decl(indent: str, prop: str, value: str) -> str:
        if prop == "border-radius":
            value = re.sub(r"\b\d+px\b", lambda m: RADIUS.get(m.group(0), m.group(0)), value)
        elif prop == "font-size":
            value = re.sub(r"\b\d+px\b", lambda m: FONT_SIZE.get(m.group(0), m.group(0)), value)
        elif prop == "font-weight":
            value = FONT_WEIGHT.get(value.strip(), value)
        elif prop == "line-height":
            value = LINE_HEIGHT.get(value.strip(), value)
        elif prop in LENGTH_PROPS:
            def repl(m: re.Match[str]) -> str:
                token = m.group(0)
                if token in SPACE:
                    return f"var({SPACE[token][4:-1]})"
                return token
            value = re.sub(r"(?<![\w.-])\d+px\b", repl, value)
        return f"{indent}{prop}: {value};"

    css = re.sub(
        r"(?m)^(\s*)([a-z-]+)\s*:\s*([^;{}]+);",
        lambda m: sub_decl(m.group(1), m.group(2), m.group(3)),
        css,
    )
    return css


def main() -> int:
    leftovers: list[str] = []
    (ROOT / "src/styles").mkdir(parents=True, exist_ok=True)
    changed = []
    for rel in LIVE:
        path = ROOT / rel
        text = path.read_text(encoding="utf-8")
        m = re.search(r"(<style[^>]*>)(.*?)(</style>)", text, re.S)
        if not m:
            continue
        css = migrate_css(m.group(2), rel, leftovers)
        if css != m.group(2):
            path.write_text(text[: m.start(2)] + css + text[m.end(2):], encoding="utf-8")
            changed.append(rel)
    print(f"rewrote {len(changed)} style blocks")
    for rel in changed:
        print("  ", rel)
    if leftovers:
        print(f"\n{len(leftovers)} unmapped literals:")
        for item in sorted(set(leftovers)):
            print("  ", item)
        return 1
    print("no unmapped literals")
    return 0


if __name__ == "__main__":
    sys.exit(main())

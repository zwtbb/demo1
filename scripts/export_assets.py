from __future__ import annotations

from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
MART_DIR = ROOT / "data" / "mart"
ASSET_DIR = ROOT / "docs" / "assets"


def font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def draw_bar_chart(title: str, labels: list[str], values: list[float], output: Path, percent: bool = True) -> None:
    width, height = 1100, 680
    margin_left, margin_right = 210, 90
    margin_top, margin_bottom = 110, 90
    plot_width = width - margin_left - margin_right
    plot_height = height - margin_top - margin_bottom
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    title_font = font(34)
    label_font = font(20)
    value_font = font(18)

    draw.text((margin_left, 35), title, fill=(24, 38, 54), font=title_font)
    max_value = max(values) if values else 1
    if percent:
        max_value = max(max_value, 0.01)

    bar_gap = 18
    bar_height = max(28, int((plot_height - bar_gap * (len(values) - 1)) / max(len(values), 1)))
    for idx, (label, value) in enumerate(zip(labels, values, strict=True)):
        y = margin_top + idx * (bar_height + bar_gap)
        bar_width = int(plot_width * value / max_value)
        color = (48, 112, 182) if idx % 2 == 0 else (88, 150, 96)
        draw.text((30, y + 4), str(label), fill=(24, 38, 54), font=label_font)
        draw.rectangle((margin_left, y, margin_left + bar_width, y + bar_height), fill=color)
        text = f"{value:.1%}" if percent else f"{value:.0f}"
        draw.text((margin_left + bar_width + 10, y + 4), text, fill=(24, 38, 54), font=value_font)

    draw.line((margin_left, height - margin_bottom + 8, width - margin_right, height - margin_bottom + 8), fill=(180, 190, 200), width=2)
    image.save(output)


def main() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)

    intent = pd.read_csv(MART_DIR / "intent_metrics.csv").sort_values("solved_rate")
    draw_bar_chart(
        "Lowest solved_rate by intent",
        intent["intent"].head(8).tolist(),
        intent["solved_rate"].head(8).tolist(),
        ASSET_DIR / "intent_solved_rate.png",
    )

    ab = pd.read_csv(MART_DIR / "ab_query_metrics.csv")
    solved = ab.loc[ab["metric"] == "solved_rate"].iloc[0]
    draw_bar_chart(
        "A/B solved_rate comparison",
        ["A", "B"],
        [float(solved["group_a_value"]), float(solved["group_b_value"])],
        ASSET_DIR / "ab_solved_rate.png",
    )

    badcase = pd.read_csv(MART_DIR / "badcase_distribution.csv")
    badcase = badcase.loc[badcase["badcase_tag"] != "not_badcase"].sort_values("query_count", ascending=True)
    draw_bar_chart(
        "Bad case volume by class",
        badcase["badcase_tag"].tolist(),
        badcase["query_count"].astype(float).tolist(),
        ASSET_DIR / "badcase_distribution.png",
        percent=False,
    )
    print(f"Wrote assets to {ASSET_DIR}")


if __name__ == "__main__":
    main()

from __future__ import annotations

from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

from common import MART_DIR, V2_ROOT


ASSET_DIR = V2_ROOT / "docs" / "assets"
FONT_CANDIDATES = [
    Path("C:/Windows/Fonts/msyh.ttc"),
    Path("C:/Windows/Fonts/msyhbd.ttc"),
    Path("C:/Windows/Fonts/simhei.ttf"),
    Path("C:/Windows/Fonts/simsun.ttc"),
    Path("C:/Windows/Fonts/NotoSansSC-VF.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
]


def font(size: int) -> ImageFont.ImageFont:
    for font_path in FONT_CANDIDATES:
        if font_path.exists():
            try:
                return ImageFont.truetype(str(font_path), size)
            except OSError:
                continue
    return ImageFont.load_default()


def clean_text(value: object) -> str:
    return " ".join(str(value).replace("\r", " ").replace("\n", " ").split())


def ellipsize(draw: ImageDraw.ImageDraw, text: str, text_font: ImageFont.ImageFont, max_width: int) -> str:
    if draw.textlength(text, font=text_font) <= max_width:
        return text
    suffix = "..."
    while text and draw.textlength(text + suffix, font=text_font) > max_width:
        text = text[:-1]
    return text + suffix if text else suffix


def draw_bars(title: str, labels: list[str], values: list[float], output: Path, percent: bool = True) -> None:
    image = Image.new("RGB", (1100, 660), "white")
    draw = ImageDraw.Draw(image)
    draw.text((60, 35), title, fill=(25, 35, 50), font=font(34))
    max_value = max(values) if values else 1
    left, top = 260, 120
    for idx, (label, value) in enumerate(zip(labels, values, strict=True)):
        y = top + idx * 72
        width = int(720 * value / max_value) if max_value else 0
        label_font = font(18)
        draw.text((40, y + 7), ellipsize(draw, label, label_font, 195), fill=(25, 35, 50), font=label_font)
        draw.rectangle((left, y, left + width, y + 38), fill=(48, 112, 182))
        text = f"{value:.1%}" if percent else f"{value:.2f}"
        draw.text((left + width + 12, y + 7), text, fill=(25, 35, 50), font=font(18))
    image.save(output)


def draw_badcase_table(examples: pd.DataFrame, output: Path) -> None:
    image = Image.new("RGB", (1400, 760), "white")
    draw = ImageDraw.Draw(image)
    draw.text((50, 30), "Bad Case Explorer Sample View", fill=(25, 35, 50), font=font(32))
    columns = [
        ("dataset", 50, 120),
        ("group", 180, 120),
        ("tag", 260, 120),
        ("score", 500, 120),
        ("latency", 610, 120),
        ("query / output preview", 740, 120),
    ]
    for label, x, y in columns:
        draw.text((x, y), label, fill=(25, 35, 50), font=font(18))
    draw.line((50, 152, 1350, 152), fill=(190, 200, 215), width=2)
    display = examples.head(8).fillna("")
    for idx, row in display.iterrows():
        y = 175 + idx * 68
        row_font = font(15)
        preview_font = font(14)
        draw.text((50, y), clean_text(row["dataset_source"])[:12], fill=(25, 35, 50), font=row_font)
        draw.text((180, y), clean_text(row["experiment_group"])[:3], fill=(25, 35, 50), font=row_font)
        draw.text((260, y), clean_text(row["badcase_tag"])[:22], fill=(25, 35, 50), font=row_font)
        draw.text((500, y), f"{float(row['evaluator_score']):.2f}", fill=(25, 35, 50), font=row_font)
        draw.text((610, y), f"{int(float(row['latency_ms']))}ms", fill=(25, 35, 50), font=row_font)
        preview = f"Q: {clean_text(row['query'])} | A: {clean_text(row['output'])}"
        draw.text((740, y), ellipsize(draw, preview, preview_font, 580), fill=(25, 35, 50), font=preview_font)
        draw.line((50, y + 52, 1350, y + 52), fill=(230, 235, 242), width=1)
    image.save(output)


def main() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    retrieval = pd.read_csv(MART_DIR / "ab_retrieval_metrics.csv")
    evaluation = pd.read_csv(MART_DIR / "ab_eval_metrics.csv")
    badcase = pd.read_csv(MART_DIR / "badcase_distribution.csv")
    detailed_badcase = pd.read_csv(MART_DIR / "badcase_examples_detailed.csv")
    draw_bars(
        "Retrieval A/B uplift",
        retrieval["metric"].tolist(),
        retrieval["absolute_diff"].abs().astype(float).tolist(),
        ASSET_DIR / "v2_retrieval_ab.png",
        percent=False,
    )
    draw_bars(
        "Groundedness evaluation deltas",
        evaluation["metric"].tolist(),
        evaluation["absolute_diff"].abs().astype(float).tolist(),
        ASSET_DIR / "v2_groundedness_eval.png",
        percent=False,
    )
    top_badcase = badcase.groupby("badcase_tag", as_index=False)["sample_count"].sum().sort_values("sample_count", ascending=False)
    draw_bars(
        "Bad case distribution",
        top_badcase["badcase_tag"].head(7).tolist(),
        top_badcase["sample_count"].head(7).astype(float).tolist(),
        ASSET_DIR / "v2_badcase_distribution.png",
        percent=False,
    )
    draw_badcase_table(detailed_badcase, ASSET_DIR / "v2_badcase_explorer.png")
    print(f"Wrote v2 assets to {ASSET_DIR}")


if __name__ == "__main__":
    main()

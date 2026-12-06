#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2023-2026 Ron June Valdoz
# SPDX-License-Identifier: Apache-2.0
"""
Generic Awake Director trailer overlay & audio mastering compositor.

Reads raw fixed-step frames captured from `:awake:director` (`frame-0000.png` ..), composites a
declarative JSON overlay manifest (cinematic letterbox, opening/closing title lockups, class/hero
badges with emblems, synced lower-third ability callouts with icons, and an optional animated
branching progression-tree finale), normalizes the sample-locked `OfflineAudioMixer` WAV to
-14 LUFS / -1.5 dBTP via FFmpeg `loudnorm`, encodes an H.264 MP4, and optionally writes a 12-frame
key-frame QA contact sheet and compact preview GIF.

Usage:
  python3 compose_trailer.py --manifest trailer.overlays.json --frames frames/ --audio trailer.wav \\
      --assets-root . --out trailer.mp4 --qa-sheet trailer-qa.png --preview-gif preview.gif
  python3 compose_trailer.py --manifest trailer.overlays.json --assets-root . --validate-only
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

DEFAULT_FONT_CANDIDATES = {
    "display": [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ],
    "bold": [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ],
    "regular": [
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ],
}


def resolve_asset(raw: str | None, assets_root: Path, manifest_dir: Path) -> Path | None:
    if not raw:
        return None
    p = Path(raw)
    if p.is_absolute():
        return p
    for base in (assets_root, manifest_dir):
        candidate = base / p
        if candidate.is_file():
            return candidate
    return assets_root / p


def resolve_font_path(role: str, fonts_cfg: dict[str, str], assets_root: Path, manifest_dir: Path) -> str | None:
    configured = fonts_cfg.get(role)
    if configured:
        resolved = resolve_asset(configured, assets_root, manifest_dir)
        if resolved and resolved.is_file():
            return str(resolved)
    for fallback in DEFAULT_FONT_CANDIDATES[role]:
        if Path(fallback).is_file():
            return fallback
    return None


def load_font(path: str | None, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if path:
        return ImageFont.truetype(path, max(8, size))
    return ImageFont.load_default()


def rgb(values: list[int] | tuple[int, int, int], default: tuple[int, int, int] = (240, 190, 100)) -> tuple[int, int, int]:
    if not values or len(values) < 3:
        return default
    return (int(values[0]), int(values[1]), int(values[2]))


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def envelope(t: float, start: float, end: float, fade_in: float = 0.28, fade_out: float = 0.25) -> float:
    if t < start or t > end:
        return 0.0
    return max(0.0, min(1.0, smoothstep(start, start + fade_in, t) * (1.0 - smoothstep(end - fade_out, end, t))))


def load_rgba(path: Path, size: int) -> Image.Image:
    return Image.open(path).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)


def with_alpha_scale(img: Image.Image, scale: float) -> Image.Image:
    out = img.copy()
    out.putalpha(out.getchannel("A").point(lambda v: int(v * scale)))
    return out


def draw_rounded_card(
    overlay: Image.Image,
    box: tuple[int, int, int, int],
    radius: int,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int],
    accent_bar: tuple[int, int, int, int] | None = None,
) -> None:
    d = ImageDraw.Draw(overlay, "RGBA")
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=2)
    if accent_bar is not None:
        x0, y0, _, y1 = box
        d.rounded_rectangle((x0 + 2, y0 + 8, x0 + 7, y1 - 8), radius=3, fill=accent_bar)


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    cx: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    shadow: bool = True,
) -> None:
    bbox = draw.textbbox((0, 0), text, font=font)
    x = int(cx - (bbox[2] - bbox[0]) / 2)
    if shadow:
        draw.text((x + 2, y + 2), text, font=font, fill=(8, 6, 12, int(fill[3] * 0.85)))
    draw.text((x, y), text, font=font, fill=fill)


def build_letterbox_mask(w: int, h: int, bar_h: int, accent: tuple[int, int, int]) -> Image.Image:
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if bar_h <= 0:
        return ov
    d = ImageDraw.Draw(ov, "RGBA")
    r, g, b = accent
    d.rectangle((0, 0, w, bar_h), fill=(10, 9, 12, 235))
    d.rectangle((0, h - bar_h, w, h), fill=(10, 9, 12, 235))
    d.line((0, bar_h, w, bar_h), fill=(r, g, b, 72), width=1)
    d.line((0, h - bar_h, w, h - bar_h), fill=(r, g, b, 72), width=1)
    return ov


def make_outro_backdrop(w: int, h: int, accents: list[tuple[int, int, int]]) -> Image.Image:
    img = Image.new("RGBA", (w, h), (13, 12, 16, 255))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    left_c = accents[0] if len(accents) > 0 else (138, 60, 196)
    right_c = accents[1] if len(accents) > 1 else (224, 162, 58)
    top_c = accents[2] if len(accents) > 2 else (116, 78, 224)
    gd.ellipse((int(w * 0.05), int(h * 0.20), int(w * 0.62), int(h * 0.98)), fill=(*left_c, 52))
    gd.ellipse((int(w * 0.42), int(h * 0.16), int(w * 0.98), int(h * 0.96)), fill=(*right_c, 50))
    gd.ellipse((int(w * 0.28), int(-h * 0.12), int(w * 0.72), int(h * 0.48)), fill=(*top_c, 48))
    return Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(radius=max(24, int(68 * w / 1280)))))


def collect_referenced_assets(manifest: dict[str, Any]) -> list[tuple[str, str]]:
    refs: list[tuple[str, str]] = []
    for role, path in manifest.get("fonts", {}).items():
        if path:
            refs.append((f"fonts.{role}", path))
    for i, card in enumerate(manifest.get("titleCards", [])):
        if card.get("crest"):
            refs.append((f"titleCards[{i}].crest", card["crest"]))
    for i, badge in enumerate(manifest.get("subjectBadges", [])):
        if badge.get("emblem"):
            refs.append((f"subjectBadges[{i}].emblem", badge["emblem"]))
    for i, callout in enumerate(manifest.get("abilityCallouts", [])):
        if callout.get("icon"):
            refs.append((f"abilityCallouts[{i}].icon", callout["icon"]))
    outro = manifest.get("outro") or {}
    root = outro.get("root") or {}
    if root.get("emblem"):
        refs.append(("outro.root.emblem", root["emblem"]))
    for i, branch in enumerate(outro.get("branches", [])):
        if branch.get("emblem"):
            refs.append((f"outro.branches[{i}].emblem", branch["emblem"]))
        for j, ab in enumerate(branch.get("abilities", [])):
            if ab.get("icon"):
                refs.append((f"outro.branches[{i}].abilities[{j}].icon", ab["icon"]))
    end_lockup = outro.get("endLockup") or {}
    if end_lockup.get("crest"):
        refs.append(("outro.endLockup.crest", end_lockup["crest"]))
    return refs


def validate_manifest(manifest: dict[str, Any], assets_root: Path, manifest_dir: Path) -> list[str]:
    errors: list[str] = []
    fps = manifest.get("fps", 30)
    if not isinstance(fps, (int, float)) or fps <= 0:
        errors.append("fps must be a positive number")
    for field, raw in collect_referenced_assets(manifest):
        resolved = resolve_asset(raw, assets_root, manifest_dir)
        if resolved is None or not resolved.is_file():
            errors.append(f"{field}: missing file '{raw}' (checked {assets_root} and {manifest_dir})")
    for group in ("titleCards", "captions", "subjectBadges", "abilityCallouts"):
        for idx, item in enumerate(manifest.get(group, [])):
            if item.get("end", 0) <= item.get("start", 0):
                errors.append(f"{group}[{idx}]: end ({item.get('end')}) must be > start ({item.get('start')})")
    return errors


def render_outro_frame(
    local_idx: int,
    fps: float,
    w: int,
    h: int,
    outro: dict[str, Any],
    backdrop: Image.Image,
    images: dict[str, Image.Image],
    fonts: dict[str, Any],
) -> Image.Image:
    t = local_idx / fps
    total_dur = float(outro.get("durationSeconds", 7.0))
    tree_dur = float(outro.get("treeDurationSeconds", max(0.0, total_dur - 2.6)))
    s = w / 1280.0
    frame = backdrop.copy()

    root = outro.get("root")
    branches: list[dict[str, Any]] = outro.get("branches", [])
    if root and branches and tree_dur > 0.0:
        tree_alpha = envelope(t, 0.0, tree_dur + 0.15, fade_in=0.40, fade_out=0.45)
        if tree_alpha > 0.01:
            ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov, "RGBA")
            ai = int(255 * tree_alpha)
            accent_top = rgb(outro.get("accent", [240, 190, 100]))
            draw_centered_text(od, w // 2, int(46 * s), outro.get("eyebrow", ""), fonts["eyebrow"], (*accent_top, ai))
            draw_centered_text(od, w // 2, int(72 * s), outro.get("headline", ""), fonts["title_md"], (248, 245, 240, ai))

            count = min(len(branches), 3)
            margin = int(72 * s)
            gap = int(48 * s)
            card_w = (w - 2 * margin - gap * (count - 1)) // max(1, count)
            branch_centers = [margin + i * (card_w + gap) + card_w // 2 for i in range(count)]
            cx = w // 2
            root_y = int(234 * s)
            mid_y = int(286 * s)
            branch_y = int(330 * s)

            line_p = ease_out_cubic((t - 0.22) / 0.65)
            if line_p > 0.01:
                la = int(210 * tree_alpha * line_p)
                rc = rgb(root.get("accent", [186, 128, 255]))
                od.line((cx, root_y, cx, mid_y), fill=(*rc, la), width=max(2, int(3 * s)))
                for i in range(count):
                    bc = rgb(branches[i].get("accent", [240, 190, 100]))
                    target_x = int(cx + (branch_centers[i] - cx) * line_p)
                    od.line((cx, mid_y, target_x, mid_y), fill=(*bc, la), width=max(2, int(3 * s)))
                    if line_p > 0.72:
                        dy = int((branch_y - mid_y) * ease_out_cubic((line_p - 0.72) / 0.28))
                        od.line((branch_centers[i], mid_y, branch_centers[i], mid_y + dy), fill=(*bc, la), width=max(2, int(3 * s)))

            p_root = ease_out_cubic(t / 0.45)
            ry_off = int((1.0 - p_root) * 18 * s)
            rbox = (int(420 * s), int(138 * s) + ry_off, int(860 * s), root_y + ry_off)
            rc = rgb(root.get("accent", [186, 128, 255]))
            draw_rounded_card(
                ov, rbox, int(14 * s),
                fill=(24, 21, 32, int(235 * tree_alpha * p_root)),
                outline=(*rc, int(205 * tree_alpha * p_root)),
                accent_bar=(*rc, int(240 * tree_alpha * p_root)),
            )
            if root.get("emblem") in images:
                emb = with_alpha_scale(images[root["emblem"]].resize((int(64 * s), int(64 * s)), Image.Resampling.LANCZOS), tree_alpha * p_root)
                ov.alpha_composite(emb, (rbox[0] + int(20 * s), rbox[1] + int(16 * s)))
            od.text((rbox[0] + int(98 * s), rbox[1] + int(15 * s)), root.get("tier", ""), font=fonts["tiny"], fill=(*rc, ai))
            od.text((rbox[0] + int(98 * s), rbox[1] + int(34 * s)), root.get("title", ""), font=fonts["card_title"], fill=(250, 247, 242, ai))
            od.text((rbox[0] + int(98 * s), rbox[1] + int(64 * s)), root.get("subtitle", ""), font=fonts["sub"], fill=(184, 178, 194, ai))

            p_branch = ease_out_cubic((t - 0.55) / 0.55)
            if p_branch > 0.01:
                by_off = int((1.0 - p_branch) * 24 * s)
                ba = int(255 * tree_alpha * p_branch)
                for i in range(count):
                    br = branches[i]
                    bc = rgb(br.get("accent", [240, 190, 100]))
                    x0 = margin + i * (card_w + gap)
                    bbox = (x0, branch_y + by_off, x0 + card_w, int(622 * s) + by_off)
                    draw_rounded_card(
                        ov, bbox, int(16 * s),
                        fill=(24, 20, 28, int(236 * tree_alpha * p_branch)),
                        outline=(*bc, int(215 * tree_alpha * p_branch)),
                        accent_bar=(*bc, int(245 * tree_alpha * p_branch)),
                    )
                    if br.get("emblem") in images:
                        emb = with_alpha_scale(images[br["emblem"]].resize((int(76 * s), int(76 * s)), Image.Resampling.LANCZOS), tree_alpha * p_branch)
                        ov.alpha_composite(emb, (x0 + int(22 * s), bbox[1] + int(22 * s)))
                    od.text((x0 + int(114 * s), bbox[1] + int(22 * s)), br.get("tier", ""), font=fonts["tiny"], fill=(*bc, ba))
                    od.text((x0 + int(114 * s), bbox[1] + int(42 * s)), br.get("title", ""), font=fonts["card_lg"], fill=(252, 248, 246, ba))
                    if br.get("evolution"):
                        od.text((x0 + int(114 * s), bbox[1] + int(76 * s)), br["evolution"], font=fonts["card_sub_accent"], fill=(*bc, ba))
                    od.text((x0 + int(26 * s), bbox[1] + int(116 * s)), br.get("summary", ""), font=fonts["sub"], fill=(220, 214, 224, ba))
                    od.text((x0 + int(26 * s), bbox[1] + int(142 * s)), br.get("highlights", ""), font=fonts["sub_muted"], fill=(176, 170, 184, ba))
                    abilities = br.get("abilities", [])[:4]
                    if abilities:
                        step_x = max(int(96 * s), (card_w - int(52 * s)) // max(1, len(abilities)))
                        for j, ab in enumerate(abilities):
                            ix = x0 + int(26 * s) + j * step_x
                            iy = bbox[1] + int(184 * s)
                            od.rounded_rectangle(
                                (ix, iy, ix + int(52 * s), iy + int(52 * s)),
                                radius=int(8 * s), fill=(36, 30, 42, ba), outline=(*bc, int(155 * tree_alpha * p_branch)), width=2,
                            )
                            if ab.get("icon") in images:
                                ic = with_alpha_scale(images[ab["icon"]].resize((int(42 * s), int(42 * s)), Image.Resampling.LANCZOS), tree_alpha * p_branch)
                                ov.alpha_composite(ic, (ix + int(5 * s), iy + int(5 * s)))
                            od.text((ix, iy + int(58 * s)), ab.get("label", ""), font=fonts["tiny_w"], fill=(236, 230, 240, ba))
            frame = Image.alpha_composite(frame, ov)

    lockup = outro.get("endLockup")
    if lockup:
        lock_start = max(0.0, tree_dur - 0.15)
        end_a = envelope(t, lock_start, total_dur, fade_in=0.55, fade_out=0.60)
        if end_a > 0.01:
            ov2 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d2 = ImageDraw.Draw(ov2, "RGBA")
            a2 = int(255 * end_a)
            ac = rgb(lockup.get("accent", [245, 194, 88]))
            if lockup.get("crest") in images:
                cw = int(144 * s)
                cr = with_alpha_scale(images[lockup["crest"]].resize((cw, cw), Image.Resampling.LANCZOS), end_a)
                ov2.alpha_composite(cr, (w // 2 - cw // 2, int(136 * s)))
            draw_centered_text(d2, w // 2, int(302 * s), lockup.get("title", ""), fonts["title_xl"], (250, 246, 240, a2))
            draw_centered_text(d2, w // 2, int(384 * s), lockup.get("eyebrow", ""), fonts["eyebrow_lg"], (*ac, a2))
            draw_centered_text(d2, w // 2, int(432 * s), lockup.get("subtitle", ""), fonts["sub_lg"], (218, 210, 232, a2))
            draw_centered_text(d2, w // 2, int(516 * s), lockup.get("cta", ""), fonts["cta"], (*ac, a2))
            frame = Image.alpha_composite(frame, ov2)

    fade_start = max(0.0, total_dur - 0.55)
    if t > fade_start:
        black = Image.new("RGBA", (w, h), (0, 0, 0, int(255 * smoothstep(fade_start, total_dur, t))))
        frame = Image.alpha_composite(frame, black)
    return frame.convert("RGB")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Composite Awake Director frames with a declarative overlay manifest.")
    parser.add_argument("--manifest", required=True, type=Path, help="Path to JSON overlay manifest.")
    parser.add_argument("--frames", type=Path, help="Directory of raw Director frames.")
    parser.add_argument("--frame-pattern", default="frame-{:04d}.png", help="Python format string for frame filenames.")
    parser.add_argument("--audio", type=Path, help="Optional WAV from OfflineAudioMixer.")
    parser.add_argument("--assets-root", type=Path, default=Path("."), help="Base directory for relative asset paths.")
    parser.add_argument("--out", type=Path, help="Output MP4 file path.")
    parser.add_argument("--qa-sheet", type=Path, help="Optional 3x4 key-frame QA contact sheet PNG.")
    parser.add_argument("--preview-gif", type=Path, help="Optional compact highlight preview GIF.")
    parser.add_argument("--skip-loudnorm", action="store_true", help="Mux audio without FFmpeg loudnorm.")
    parser.add_argument("--crf", type=int, default=18, help="FFmpeg H.264 CRF quality (default 18).")
    parser.add_argument("--validate-only", action="store_true", help="Validate manifest and referenced files on CPU.")
    args = parser.parse_args(argv)

    manifest_path = args.manifest.resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assets_root = args.assets_root.resolve()
    manifest_dir = manifest_path.parent

    errors = validate_manifest(manifest, assets_root, manifest_dir)
    if errors:
        print("Manifest validation failed:", *errors, sep="\n  - ", file=sys.stderr)
        return 1
    if args.validate_only:
        print(f"OK: {manifest_path.name} validated ({len(collect_referenced_assets(manifest))} referenced assets).")
        return 0

    if not args.frames or not args.out:
        print("ERROR: --frames and --out are required unless --validate-only is set.", file=sys.stderr)
        return 2

    fps = float(manifest.get("fps", 30))
    frame_paths: list[Path] = []
    idx = 0
    while True:
        fp = args.frames / args.frame_pattern.format(idx)
        if not fp.is_file():
            break
        frame_paths.append(fp)
        idx += 1
    if not frame_paths:
        print(f"ERROR: no frames matching {args.frame_pattern} in {args.frames}", file=sys.stderr)
        return 1

    outro = manifest.get("outro")
    outro_frames = int(round(float(outro.get("durationSeconds", 0.0)) * fps)) if outro else 0
    total_frames = len(frame_paths) + outro_frames

    w, h = Image.open(frame_paths[0]).size
    s = w / 1280.0
    lb_cfg = manifest.get("letterbox", {})
    bar_h = int(lb_cfg.get("barHeightPx", 34) * s) if lb_cfg.get("enabled", True) else 0
    letterbox = build_letterbox_mask(w, h, bar_h, rgb(lb_cfg.get("accent", [240, 190, 100])))

    fonts_cfg = manifest.get("fonts", {})
    f_disp = resolve_font_path("display", fonts_cfg, assets_root, manifest_dir)
    f_bold = resolve_font_path("bold", fonts_cfg, assets_root, manifest_dir)
    f_reg = resolve_font_path("regular", fonts_cfg, assets_root, manifest_dir)
    fonts = {
        "title_xl": load_font(f_disp, int(68 * s)),
        "title_lg": load_font(f_disp, int(58 * s)),
        "title_md": load_font(f_disp, int(34 * s)),
        "eyebrow_lg": load_font(f_bold, int(22 * s)),
        "eyebrow": load_font(f_bold, int(15 * s)),
        "card_lg": load_font(f_disp, int(30 * s)),
        "card_title": load_font(f_disp, int(24 * s)),
        "card_sub_accent": load_font(f_bold, int(17 * s)),
        "badge_title": load_font(f_bold, int(19 * s)),
        "skill_title": load_font(f_bold, int(18 * s)),
        "sub_lg": load_font(f_bold, int(19 * s)),
        "sub": load_font(f_bold, int(14 * s)),
        "sub_muted": load_font(f_reg, int(13 * s)),
        "tiny": load_font(f_bold, int(11 * s)),
        "tiny_w": load_font(f_bold, int(12 * s)),
        "cta": load_font(f_bold, int(18 * s)),
    }

    images: dict[str, Image.Image] = {}
    for _, raw in collect_referenced_assets(manifest):
        if raw.lower().endswith((".png", ".webp", ".jpg", ".jpeg")) and raw not in images:
            p = resolve_asset(raw, assets_root, manifest_dir)
            if p and p.is_file():
                images[raw] = Image.open(p).convert("RGBA")

    outro_accents = [rgb(b.get("accent", [240, 190, 100])) for b in (outro or {}).get("branches", [])[:2]]
    if outro and outro.get("root"):
        outro_accents.append(rgb(outro["root"].get("accent", [186, 128, 255])))
    outro_backdrop = make_outro_backdrop(w, h, outro_accents)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    audio_input: Path | None = None
    if args.audio and args.audio.is_file():
        if args.skip_loudnorm:
            audio_input = args.audio
        else:
            audio_input = args.out.with_suffix(".mastered.wav")
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(args.audio),
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-ar", "48000", "-ac", "2",
                    str(audio_input),
                ],
                check=True,
            )

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(fps),
        "-i", "-",
    ]
    if audio_input is not None:
        cmd += ["-i", str(audio_input), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(args.out)]

    qa_indices = {int(round(i * (total_frames - 1) / 11)) for i in range(12)} if total_frames >= 12 else set(range(total_frames))
    qa_frames: list[tuple[int, Image.Image]] = []

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    title_cards = manifest.get("titleCards", [])
    captions = manifest.get("captions", [])
    badges = manifest.get("subjectBadges", [])
    callouts = manifest.get("abilityCallouts", [])

    for i in range(total_frames):
        t = i / fps
        if i < len(frame_paths):
            base = Image.open(frame_paths[i]).convert("RGBA")
            ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov, "RGBA")

            for tc in title_cards:
                a = envelope(t, float(tc["start"]), float(tc["end"]), fade_in=0.45, fade_out=0.45)
                if a <= 0.01:
                    continue
                od.rectangle((0, int(190 * s), w, int(515 * s)), fill=(10, 9, 14, int(tc.get("bandAlpha", 148) * a)))
                if tc.get("crest") in images:
                    cw = int(84 * s)
                    cr = with_alpha_scale(images[tc["crest"]].resize((cw, cw), Image.Resampling.LANCZOS), a)
                    ov.alpha_composite(cr, (w // 2 - cw // 2, int(206 * s)))
                ai = int(255 * a)
                ac = rgb(tc.get("accent", [245, 194, 88]))
                draw_centered_text(od, w // 2, int(300 * s), tc.get("eyebrow", ""), fonts["eyebrow_lg"], (*ac, ai))
                draw_centered_text(od, w // 2, int(336 * s), tc.get("title", ""), fonts["title_lg"], (252, 248, 242, ai))
                draw_centered_text(od, w // 2, int(414 * s), tc.get("subtitle", ""), fonts["sub_lg"], (220, 212, 234, ai))

            for cap in captions:
                a = envelope(t, float(cap["start"]), float(cap["end"]), fade_in=0.30, fade_out=0.30)
                if a > 0.01:
                    draw_centered_text(od, w // 2, h - bar_h - int(58 * s), cap.get("text", ""), fonts["sub_lg"], (248, 244, 236, int(255 * a)))

            for b in badges:
                ba = envelope(t, float(b["start"]), float(b["end"]), fade_in=0.32, fade_out=0.28)
                if ba <= 0.01:
                    continue
                slide = int((1.0 - ease_out_cubic(min(1.0, (t - float(b["start"])) / 0.35))) * -28 * s)
                x0, y0 = int(34 * s) + slide, bar_h + int(18 * s)
                x1, y1 = x0 + int(430 * s), y0 + int(76 * s)
                bc = rgb(b.get("accent", [240, 190, 100]))
                draw_rounded_card(ov, (x0, y0, x1, y1), int(12 * s), (14, 13, 18, int(218 * ba)), (*bc, int(195 * ba)), (*bc, int(245 * ba)))
                if b.get("emblem") in images:
                    emb = with_alpha_scale(images[b["emblem"]].resize((int(48 * s), int(48 * s)), Image.Resampling.LANCZOS), ba)
                    ov.alpha_composite(emb, (x0 + int(16 * s), y0 + int(14 * s)))
                ai = int(255 * ba)
                od.text((x0 + int(74 * s), y0 + int(10 * s)), b.get("tier", ""), font=fonts["tiny"], fill=(*bc, ai))
                od.text((x0 + int(74 * s), y0 + int(24 * s)), b.get("title", ""), font=fonts["badge_title"], fill=(252, 249, 244, ai))
                od.text((x0 + int(74 * s), y0 + int(49 * s)), b.get("subtitle", ""), font=fonts["sub_muted"], fill=(196, 190, 204, ai))

            for c in callouts:
                ca = envelope(t, float(c["start"]), float(c["end"]), fade_in=0.22, fade_out=0.22)
                if ca <= 0.01:
                    continue
                slide = int((1.0 - ease_out_cubic(min(1.0, (t - float(c["start"])) / 0.28))) * 22 * s)
                x0 = int(34 * s)
                y1 = h - bar_h - int(20 * s) + slide
                y0 = y1 - int(66 * s)
                emph = bool(c.get("emphasis", False))
                x1 = x0 + int((470 if emph else 410) * s)
                cc = rgb(c.get("accent", [240, 190, 100]))
                draw_rounded_card(ov, (x0, y0, x1, y1), int(11 * s), (16, 14, 22, int(226 * ca)), (*cc, int(220 * ca)), (*cc, int(250 * ca)))
                if c.get("icon") in images:
                    ix, iy = x0 + int(16 * s), y0 + int(11 * s)
                    od.rounded_rectangle((ix - 2, iy - 2, ix + int(46 * s), iy + int(46 * s)), radius=int(7 * s), fill=(28, 24, 36, int(230 * ca)), outline=(*cc, int(175 * ca)), width=1)
                    ic = with_alpha_scale(images[c["icon"]].resize((int(44 * s), int(44 * s)), Image.Resampling.LANCZOS), ca)
                    ov.alpha_composite(ic, (ix, iy))
                ai = int(255 * ca)
                od.text((x0 + int(74 * s), y0 + int(12 * s)), c.get("name", ""), font=fonts["skill_title"], fill=(*cc, ai) if emph else (252, 248, 242, ai))
                od.text((x0 + int(74 * s), y0 + int(37 * s)), c.get("tag", ""), font=fonts["sub_muted"], fill=(214, 208, 222, ai))

            comp = Image.alpha_composite(Image.alpha_composite(base, letterbox), ov).convert("RGB")
        else:
            comp = render_outro_frame(i - len(frame_paths), fps, w, h, outro, outro_backdrop, images, fonts)

        if i in qa_indices:
            qa_frames.append((i, comp.copy()))
        proc.stdin.write(comp.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        print(f"ERROR: ffmpeg exited with {rc}", file=sys.stderr)
        return rc

    if args.qa_sheet and qa_frames:
        tw, th, pad = 420, 236, 8
        cols, rows = 3, (len(qa_frames) + 2) // 3
        sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (14, 13, 16))
        sd = ImageDraw.Draw(sheet)
        lbl_font = load_font(f_bold, 13)
        for pos, (fidx, im) in enumerate(qa_frames):
            x, y = pad + (pos % cols) * (tw + pad), pad + (pos // cols) * (th + pad)
            sheet.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (x, y))
            sd.rectangle((x, y, x + 116, y + 22), fill=(12, 10, 16))
            sd.text((x + 6, y + 3), f"t={fidx / fps:4.1f}s (f{fidx})", font=lbl_font, fill=(245, 194, 88))
        args.qa_sheet.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(args.qa_sheet)

    if args.preview_gif:
        args.preview_gif.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(args.out),
                "-vf", "setpts=0.35*PTS,fps=8,scale=480:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=96:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle",
                str(args.preview_gif),
            ],
            check=True,
        )

    print(f"OK MP4: {args.out} ({args.out.stat().st_size / (1024 * 1024):.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

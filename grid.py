"""Minimal Excel-style grid: A1 notation, merges, render to image."""

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

A1 = re.compile(r"^([A-Z]+)(\d+)$", re.I)


def a1_to_rc(ref: str) -> tuple[int, int]:
    m = A1.match(ref.strip())
    if not m:
        raise ValueError(f"bad cell ref: {ref}")
    col = 0
    for ch in m.group(1).upper():
        col = col * 26 + ord(ch) - 64
    return int(m.group(2)) - 1, col - 1


def rc_to_a1(row: int, col: int) -> str:
    col += 1
    letters = ""
    while col:
        col, rem = divmod(col - 1, 26)
        letters = chr(65 + rem) + letters
    return f"{letters}{row + 1}"


def parse_range(ref: str) -> tuple[int, int, int, int]:
    if ":" not in ref:
        r, c = a1_to_rc(ref)
        return r, c, r, c
    a, b = ref.split(":", 1)
    r0, c0 = a1_to_rc(a)
    r1, c1 = a1_to_rc(b)
    return min(r0, r1), min(c0, c1), max(r0, r1), max(c0, c1)


class Grid:
    def __init__(
        self,
        rows: int,
        cols: int,
        *,
        col_widths: list[int] | None = None,
        row_heights: list[int] | None = None,
    ):
        self.rows, self.cols = rows, cols
        self.col_widths = col_widths or [10] * cols
        self.row_heights = row_heights or [20] * rows
        self._data: dict[tuple[int, int], dict] = {}
        self._merges: list[tuple[int, int, int, int]] = []

    def merge(self, ref: str) -> "Grid":
        self._merges.append(parse_range(ref))
        return self

    def set(self, ref: str, value: str = "", **style) -> "Grid":
        r0, c0, r1, c1 = parse_range(ref)
        for rr in range(r0, r1 + 1):
            for cc in range(c0, c1 + 1):
                if rr == r0 and cc == c0:
                    self._touch(rr, cc, value, **style)
                else:
                    self._touch(rr, cc, None, **style)
        return self

    def __setitem__(self, ref: str, value: str):
        self.set(ref, value)

    def style(self, ref: str, **style) -> "Grid":
        r0, c0, r1, c1 = parse_range(ref)
        for rr in range(r0, r1 + 1):
            for cc in range(c0, c1 + 1):
                self._touch(rr, cc, None, **style)
        return self

    def set_image(self, ref: str, image: Image.Image) -> "Grid":
        r, c, _, _ = parse_range(ref)
        self._touch(r, c, image=image)
        return self

    def set_qr(self, ref: str, payload: str, *, ec: int | None = None) -> "Grid":
        """Place a QR code scaled to fill the cell; uses high error correction by default."""
        r, c, _, _ = parse_range(ref)
        self._touch(r, c, qr_payload=payload, qr_ec=ec)
        return self

    def set_barcode_block(
        self,
        ref: str,
        label: str,
        qr_payload: str,
        number: str,
        *,
        label_size: int = 12,
        number_size: int = 28,
    ) -> "Grid":
        """Label + QR + points in one merged cell with no internal dividers."""
        self.merge(ref)
        r, c, _, _ = parse_range(ref)
        self._touch(
            r,
            c,
            barcode_block={
                "label": label,
                "qr_payload": qr_payload,
                "number": number,
                "label_size": label_size,
                "number_size": number_size,
            },
        )
        return self

    def _touch(self, r: int, c: int, value: str | None = None, **style):
        cell = self._data.setdefault((r, c), {})
        if value is not None:
            cell["value"] = value
        cell.update({k: v for k, v in style.items() if v is not None})

    def anchor(self, r: int, c: int) -> tuple[int, int]:
        for r0, c0, r1, c1 in self._merges:
            if r0 <= r <= r1 and c0 <= c <= c1:
                return r0, c0
        return r, c

    def _x(self, widths: list[int]) -> list[int]:
        out = [0]
        for w in widths:
            out.append(out[-1] + w)
        return out

    def _scaled_widths(self, total: int) -> list[int]:
        w = [max(1, int(x / sum(self.col_widths) * total)) for x in self.col_widths]
        w[-1] += total - sum(w)
        return w

    def rect(self, r: int, c: int, cw: list[int], rh: list[int]) -> tuple[int, int, int, int]:
        ar, ac = self.anchor(r, c)
        r1, c1 = ar, ac
        for mr0, mc0, mr1, mc1 in self._merges:
            if mr0 == ar and mc0 == ac:
                r1, c1 = mr1, mc1
                break
        xs, ys = self._x(cw), self._x(rh)
        return xs[ac], ys[ar], xs[c1 + 1], ys[r1 + 1]

    def _same_region(self, r1: int, c1: int, r2: int, c2: int) -> bool:
        if not (0 <= r2 < self.rows and 0 <= c2 < self.cols):
            return False
        return self.anchor(r1, c1) == self.anchor(r2, c2)

    def _draw_borders(self, draw, cw: list[int], rh: list[int], width: int, height: int, bw: int = 2):
        xs, ys = self._x(cw), self._x(rh)
        for r in range(self.rows):
            for c in range(self.cols):
                x0, y0, x1, y1 = xs[c], ys[r], xs[c + 1], ys[r + 1]
                if c == 0 or not self._same_region(r, c, r, c - 1):
                    draw.line([(x0, y0), (x0, y1)], fill="black", width=bw)
                if r == 0 or not self._same_region(r, c, r - 1, c):
                    draw.line([(x0, y0), (x1, y0)], fill="black", width=bw)
                if c + 1 == self.cols or not self._same_region(r, c, r, c + 1):
                    draw.line([(x1, y0), (x1, y1)], fill="black", width=bw)
                if r + 1 == self.rows or not self._same_region(r, c, r + 1, c):
                    draw.line([(x0, y1), (x1, y1)], fill="black", width=bw)

    def render(self, width: int = 1200, font_path: str | None = None, font_bold: str | None = None) -> Image.Image:
        cw = self._scaled_widths(width)
        rh = self.row_heights[:]
        height = sum(rh)
        img = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(img)
        fp = font_path or "/System/Library/Fonts/Supplemental/Arial.ttf"
        fpb = font_bold or "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

        def font(size, bold=False):
            path = fpb if bold else fp
            return ImageFont.truetype(path, size) if Path(path).exists() else ImageFont.load_default()

        seen: set[tuple[int, int]] = set()
        for r in range(self.rows):
            for c in range(self.cols):
                a = self.anchor(r, c)
                if a in seen:
                    continue
                seen.add(a)
                if self._data.get(a, {}).get("fill"):
                    draw.rectangle(self.rect(a[0], a[1], cw, rh), fill=self._data[a]["fill"])

        self._draw_borders(draw, cw, rh, width, height)

        seen.clear()
        for r in range(self.rows):
            for c in range(self.cols):
                a = self.anchor(r, c)
                if a in seen:
                    continue
                seen.add(a)
                cell = self._data.get(a, {})
                if cell.get("barcode_block"):
                    continue
                if cell.get("checkbox"):
                    x0, y0, x1, y1 = self.rect(a[0], a[1], cw, rh)
                    s = min(x1 - x0, y1 - y0, 16) - 4
                    cx = x0 + (x1 - x0 - s) // 2
                    cy = y0 + (y1 - y0 - s) // 2
                    draw.rectangle((cx, cy, cx + s, cy + s), outline="black", width=1)
                    continue
                text = cell.get("value", "")
                if not text:
                    continue
                x0, y0, x1, y1 = self.rect(a[0], a[1], cw, rh)
                size, bold, align = cell.get("size", 12), cell.get("bold", False), cell.get("align", "left")
                pad, fnt = 4, font(size, bold)
                lines, lh = str(text).split("\n"), size + 2
                y = y0 + pad + max(0, (y1 - y0 - 2 * pad - lh * len(lines)) // 2)
                for line in lines:
                    tw = draw.textbbox((0, 0), line, font=fnt)[2]
                    x = {"center": x0 + (x1 - x0 - tw) // 2, "right": x1 - pad - tw}.get(align, x0 + pad)
                    draw.text((x, y), line, fill="black", font=fnt)
                    y += lh

        for (r, c), cell in self._data.items():
            if cell.get("barcode_block"):
                self._draw_barcode_block(img, self.rect(r, c, cw, rh), cell["barcode_block"], font)
            elif "image" in cell:
                im = cell["image"]
                x0, y0, x1, y1 = self.rect(r, c, cw, rh)
                img.paste(im, (x0 + (x1 - x0 - im.width) // 2, y0 + (y1 - y0 - im.height) // 2))
            elif cell.get("qr_payload"):
                x0, y0, x1, y1 = self.rect(r, c, cw, rh)
                margin = 2
                side = min(x1 - x0, y1 - y0) - 2 * margin
                if side > 0:
                    qr_im = self._make_qr(cell["qr_payload"], side, cell.get("qr_ec"))
                    img.paste(qr_im, (x0 + (x1 - x0 - side) // 2, y0 + (y1 - y0 - side) // 2))

        return img

    @staticmethod
    def _make_qr(payload: str, side_px: int, ec: int | None = None) -> Image.Image:
        import qrcode
        from qrcode.constants import ERROR_CORRECT_H

        qr = qrcode.QRCode(
            version=None,
            error_correction=ec if ec is not None else ERROR_CORRECT_H,
            box_size=1,
            border=2,
        )
        qr.add_data(payload)
        qr.make(fit=True)
        im = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        return im.resize((side_px, side_px), Image.Resampling.NEAREST)

    def _draw_barcode_block(self, img, box, block, font_fn):
        draw = ImageDraw.Draw(img)
        x0, y0, x1, y1 = box
        pad = 6
        label_w, num_w = 118, 72
        lx1 = x0 + label_w
        nx0 = x1 - num_w

        self._draw_text_box(
            draw,
            block["label"],
            (x0 + pad, y0, lx1, y1),
            font_fn,
            block.get("label_size", 12),
            True,
            "left",
        )
        self._draw_text_box(
            draw,
            block["number"],
            (nx0, y0, x1 - pad, y1),
            font_fn,
            block.get("number_size", 28),
            True,
            "right",
        )

        mx0, mx1 = lx1 + 4, nx0 - 4
        side = min(mx1 - mx0, y1 - y0 - 4)
        if side > 0 and block.get("qr_payload"):
            qr_im = self._make_qr(block["qr_payload"], side)
            qx = mx0 + (mx1 - mx0 - side) // 2
            qy = y0 + (y1 - y0 - side) // 2
            img.paste(qr_im, (qx, qy))

    def _draw_text_box(self, draw, text, box, font_fn, size, bold, align):
        if not text:
            return
        x0, y0, x1, y1 = box
        pad, fnt = 4, font_fn(size, bold)
        lines, lh = str(text).split("\n"), size + 2
        y = y0 + pad + max(0, (y1 - y0 - 2 * pad - lh * len(lines)) // 2)
        for line in lines:
            tw = draw.textbbox((0, 0), line, font=fnt)[2]
            x = {"center": x0 + (x1 - x0 - tw) // 2, "right": x1 - pad - tw}.get(align, x0 + pad)
            draw.text((x, y), line, fill="black", font=fnt)
            y += lh

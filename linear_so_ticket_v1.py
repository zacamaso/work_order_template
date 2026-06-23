"""LINEAR SO ticket v1 — layout A1:L9. Run: python linear_so_ticket_v1.py"""

import io
from pathlib import Path

from grid import Grid

try:
    import qrcode
except ImportError:
    qrcode = None

# --- ticket data ---

product_code = "BT-PROD"
po_number = "26-0379-DR-001"
quantity = 2
model = "ALS37-T-1 24 2"
color = "WHITE"

frames_cut_mins = 13
frames_cut_subtitle = '0.75" 2-Slot DF 24" Long'
left_cuts = ["4x SL2 603.2mm", "4x SL2 111.9mm", "", ""]
right_cuts = ["2x MU2 547.9mm", "4x DE3 558.4mm", "", ""]

core_assembly_mins = 5
mullions_per_unit = 1
braces_per_unit = 2

final_assembly_mins = 17
deflectors_per_unit = 2
deflector_progress = "2 of 2"
final_assembly_note = "HOLES ON SIDE OF END FRAMES"

brace_with_holes = "0"
brace_without_holes = "4 + clips"
brace_type = "3/4 : 2 slot"
block_setup = "2 blocks: 17in"
foam_note = "ADD FOAM & U BRC"

cutting_barcode = "13"
assembly_barcode = "22"

GRAY = "#D9D9D9"
TICKET_WIDTH = 1200

SZ_TINY = 13
SZ_SMALL = 14
SZ_BODY = 14
SZ_PO = 18
SZ_MODEL = 20

COL_W = [5, 5, 5, 2, 2, 5, 5, 5, 5, 5, 5, 5]
ROW_H = [48, 24, 28, 28, 28, 28, 22, 22, 100]


def build_ticket() -> Grid:
    g = Grid(9, 12, col_widths=COL_W, row_heights=ROW_H)

    g.merge("A1:B1").set("A1", product_code, size=26, bold=True)
    g.merge("C1:E1").set("C1", f"PO# {po_number}", size=SZ_PO, bold=True)
    g.set("F1", f"{quantity}\npcs", size=SZ_BODY, bold=True, align="center")
    g.merge("G1:H1").set("G1", model, size=SZ_MODEL, bold=True, align="center")
    g.merge("I1:L1").set("I1", color, size=15, bold=True, align="center")

    g.merge("A2:D2").set("A2", f"FRAMES CUT LIST: {frames_cut_mins}mins", size=SZ_SMALL, bold=True, fill=GRAY)
    g.merge("E2:G2").set("E2", frames_cut_subtitle, size=SZ_TINY, bold=True, fill=GRAY)
    g.merge("H2:I2").set("H2", f"CORE ASSEMBLY: {core_assembly_mins}mins", size=SZ_SMALL, bold=True, fill=GRAY)
    g.merge("J2:L2").set("J2", f"FINAL ASSEMBLY: {final_assembly_mins}mins", size=SZ_SMALL, bold=True, fill=GRAY)

    for i, row in enumerate(range(3, 7)):
        g.merge(f"A{row}:C{row}").set(f"A{row}", left_cuts[i], size=SZ_BODY)
        g.set(f"D{row}", "", checkbox=True)
        g.set(f"E{row}", "", checkbox=True)
        g.merge(f"F{row}:G{row}").set(f"F{row}", right_cuts[i], size=SZ_BODY)

    g.merge("H3:I3").set("H3", f"{mullions_per_unit} Mullions/Unit", size=SZ_BODY)
    g.merge("H4:I4").set("H4", f"{braces_per_unit} Braces/Unit", size=SZ_BODY)
    g.merge("J3:K3").set("J3", f"{deflectors_per_unit} Deflector/Unit", size=SZ_BODY)
    g.set("L3", deflector_progress, size=SZ_BODY, align="right")
    g.merge("J4:L6").set("J4", final_assembly_note, size=SZ_BODY, bold=True, align="center")

    g.merge("A7:C7").set("A7", "BRACE WITH HOLES", size=SZ_TINY, bold=True)
    g.merge("A8:C8").set("A8", brace_with_holes, size=SZ_BODY)
    g.merge("D7:G7").set("D7", "BRACE WITHOUT HOLES", size=SZ_TINY, bold=True)
    g.merge("D8:G8").set("D8", brace_without_holes, size=SZ_BODY)
    g.set("H7", "BRACE TYPE", size=SZ_TINY, bold=True)
    g.set("H8", brace_type, size=SZ_BODY)
    g.set("I7", "BLOCK SETUP", size=SZ_TINY, bold=True)
    g.set("I8", block_setup, size=SZ_BODY)
    g.merge("J7:L8").set("J7", foam_note, size=SZ_BODY, bold=True, align="center")

    if qrcode:
        cut_payload = f"CUT|{cutting_barcode}|{po_number}|{model}"
        asm_payload = f"ASM|{assembly_barcode}|{po_number}|{model}"
        g.set_barcode_block("A9:G9", "CUTTING\nBAR CODE", cut_payload, cutting_barcode, label_size=SZ_SMALL)
        g.set_barcode_block("H9:L9", "ASSEMBLY\nBAR CODE", asm_payload, assembly_barcode, label_size=SZ_SMALL)

    return g


def save_jpeg(path="linear_so_ticket_v1.jpg"):
    build_ticket().render(width=TICKET_WIDTH).save(path, "JPEG", quality=95)
    return path


def save_pdf(path="linear_so_ticket_v1.pdf"):
    import img2pdf
    buf = io.BytesIO()
    build_ticket().render(width=TICKET_WIDTH).save(buf, "JPEG", quality=95)
    Path(path).write_bytes(img2pdf.convert(buf.getvalue()))
    return path


if __name__ == "__main__":
    print(f"Wrote {Path(save_jpeg()).resolve()}")
    print(f"Wrote {Path(save_pdf()).resolve()}")

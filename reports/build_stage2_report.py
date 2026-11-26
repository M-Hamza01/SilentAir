"""Build the EE353 Stage 2 milestone report."""

from pathlib import Path
from datetime import datetime

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


OUTPUT = Path(__file__).with_name("EE353_Stage2_Milestone_SilentAir.docx")
BLUE = "1F4E79"
LIGHT_BLUE = "D9EAF7"


def shade(cell, color):
    properties = cell._tc.get_or_add_tcPr()
    element = OxmlElement("w:shd")
    element.set(qn("w:fill"), color)
    properties.append(element)


def set_cell_text(cell, text, bold=False, color=None, size=7.7):
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(0)
    run = paragraph.add_run(str(text))
    run.bold = bold
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def add_table(document, headers, rows, widths=None):
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for index, header in enumerate(headers):
        set_cell_text(table.rows[0].cells[index], header, bold=True, color="FFFFFF")
        shade(table.rows[0].cells[index], BLUE)
    for row_index, values in enumerate(rows):
        cells = table.add_row().cells
        for index, value in enumerate(values):
            set_cell_text(cells[index], value)
            if row_index % 2:
                shade(cells[index], "F3F7FA")
    if widths:
        for row in table.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Inches(width)
    return table


def heading(document, text):
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(1)
    run = paragraph.add_run(text)
    run.bold = True
    run.font.size = Pt(10.5)
    run.font.color.rgb = RGBColor.from_string(BLUE)


def body(document, text):
    paragraph = document.add_paragraph(text)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.line_spacing = 1.03
    return paragraph


def bullet(document, label, text):
    paragraph = document.add_paragraph(style="List Bullet")
    paragraph.paragraph_format.space_after = Pt(1)
    label_run = paragraph.add_run(label)
    label_run.bold = True
    paragraph.add_run(text)


def configure(document):
    for section in document.sections:
        section.top_margin = Inches(0.48)
        section.bottom_margin = Inches(0.48)
        section.left_margin = Inches(0.55)
        section.right_margin = Inches(0.55)
    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(8.7)
    normal.paragraph_format.space_after = Pt(2)


def add_header(document):
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(2)
    first = title.add_run("NATIONAL UNIVERSITY OF SCIENCES AND TECHNOLOGY\n")
    first.bold = True
    first.font.size = Pt(11.5)
    first.font.color.rgb = RGBColor.from_string(BLUE)
    second = title.add_run("EE-353 Computer Networks — Stage 2 Milestone Report\n")
    second.bold = True
    second.font.size = Pt(10.5)
    third = title.add_run("SilentAir: Echo- and Gain-Resilient Ultrasonic Device-to-Device Communication")
    third.bold = True
    third.font.size = Pt(10)

    add_table(
        document,
        ["Name", "CMS ID", "Section"],
        [
            ["M Hamza", "553436", "BESE-16B"],
            ["M Talal Aqdas", "547601", "BESE-16B"],
            ["M Asfand Khan", "554959", "BESE-16B"],
        ],
        [2.8, 1.5, 1.7],
    )


def build_report():
    document = Document()
    properties = document.core_properties
    properties.title = "EE353 Stage 2 Milestone Report — SilentAir"
    properties.subject = "Computer Networks project milestone"
    properties.author = "SilentAir Project Team"
    properties.last_modified_by = "SilentAir Project Team"
    properties.comments = ""
    properties.created = datetime(2026, 11, 26, 18, 0)
    properties.modified = datetime(2026, 11, 26, 18, 0)
    configure(document)
    add_header(document)

    heading(document, "1. Progress overview and refined problem statement")
    body(
        document,
        "SilentAir has progressed from a proposal to two runnable Python modems: a conventional binary-FSK baseline and the proposed 4-ary chirp link. Both provide frame construction, synchronization, CRC checking, audio I/O, and reproducible tests. The current problem is reliable exchange of short data between nearby commodity laptops when radio or network connectivity is unavailable. Fixed ultrasonic tones are strongly affected by speaker roll-off, standing-wave nulls, room echoes, audio gain control, and independent sound-card clocks; high received signal strength therefore does not guarantee a valid frame.",
    )

    heading(document, "2. Defined system features")
    bullet(document, "Two operating bands: ", "13.5–16.2 kHz near-ultrasonic and 16.4–19.2 kHz ultrasonic modes at 48 kHz sampling.")
    bullet(document, "Frame integrity: ", "10-byte text payload, CRC-16, preamble/postamble detection, and explicit packet-delivery reporting.")
    bullet(document, "Proposed physical/link layer: ", "single-envelope 4-CSK, cosine-tapered symbols, periodic pilot blocks, interleaved (10,4) coding, and repeated-frame soft combining.")
    bullet(document, "Evaluation: ", "raw BER, CRC-verified packet delivery ratio (PDR), correlation SNR, clock drift, and FEC corrections.")

    heading(document, "3. Initial implementation and baseline")
    body(
        document,
        "The baseline maps each bit to one of two stationary tones (16.8 or 18.8 kHz in ultrasonic mode), uses an alternating synchronization preamble, and detects each bit with non-coherent I/Q energy. It is intentionally uncoded so it represents the existing FSK approach. Its deterministic 12 dB additive-noise test decodes all 96 payload/CRC bits and passes CRC, confirming that the implementation works under an idealized channel. On laptop loopback, earlier measurements recorded only 61.3–65.0% bit accuracy and 0% complete packet delivery, indicating that hardware/channel effects—not basic encoder correctness—are the limiting factor.",
    )

    heading(document, "4. Implemented SilentAir processing path")
    add_table(
        document,
        ["Stage", "Current implementation"],
        [
            ["Transmit", "CRC → (10,4) coding → bit interleaving → 4-CSK symbols → periodic pilots → repeated frame"],
            ["Synchronize", "Frequency-disjoint double-chirp preamble/postamble correlation and packet-span validation"],
            ["Track", "Pilot-based fine timing, mid-frame clock re-centering, and per-state EWMA gain estimates"],
            ["Recover", "Soft bit metrics → quality-weighted combining → block decoding → CRC verification"],
        ],
        [1.05, 5.95],
    )

    document.add_section(WD_SECTION.NEW_PAGE)
    configure(document)

    heading(document, "5. Initial experimental results")
    body(
        document,
        "The table below was recomputed from four stored 48 kHz loopback frames carrying “NUST-EE353.” All four frames passed CRC after FEC. Raw BER is measured before block decoding; PDR counts frames whose decoded payload passed CRC.",
    )
    add_table(
        document,
        ["Method / band", "Frames", "Mean raw BER", "Mean corr. SNR", "CRC PDR"],
        [
            ["Binary FSK / laptop loopback", "Prior trials", "35.0–38.7%", "48.6 dB", "0%"],
            ["SilentAir / 13.5–16.2 kHz", "2", "5.42%", "46.9 dB", "2/2 (100%)"],
            ["SilentAir / 16.4–19.2 kHz", "2", "4.17%", "40.4 dB", "2/2 (100%)"],
        ],
        [2.15, 0.65, 1.2, 1.2, 1.1],
    )
    body(
        document,
        "Preliminary comparison: the chirp design reduced pre-decoder errors by roughly 30 percentage points and recovered every stored loopback frame even at lower measured SNR. Separate two-laptop recordings in both bands also produced CRC-valid payloads, establishing that the implementation operates across distinct audio devices. These are milestone-scale trials; larger distance and orientation sweeps are still required before final conclusions.",
    )

    heading(document, "6. Proposed improvement and rationale")
    body(
        document,
        "The main improvement is to replace long stationary FSK tones with one tapered chirp selected from four orthogonal time-frequency patterns. A chirp spreads each symbol across a band, reducing sensitivity to a narrow spectral null while carrying two bits per symbol. Known pilot blocks every 15 data symbols update both timing and per-symbol gain, so the receiver can follow clock error and mid-frame gain changes. Interleaving separates burst errors, the distance-5 block code corrects damaged codewords using soft metrics, and quality-weighted combining uses the stronger evidence from repeated frames.",
    )

    heading(document, "7. Current limitations and next experiments")
    bullet(document, "Scale: ", "repeat at least 20 trials per band at 1 m, 3 m, and 5 m, including line-of-sight and obstructed placement.")
    bullet(document, "Ablation: ", "disable pilots, FEC, and combining separately to quantify the contribution of each component.")
    bullet(document, "Fair comparison: ", "record FSK and SilentAir in the same session, volume, devices, payload, and geometry; report confidence intervals and frame duration.")
    bullet(document, "Usability: ", "remove the fixed demonstration payload and add a command-line message argument before the final release.")

    heading(document, "8. Current source code")
    source = document.add_paragraph()
    source.paragraph_format.space_after = Pt(1)
    source.add_run("Repository: ").bold = True
    source.add_run("https://github.com/M-Hamza01/SilentAir")
    body(
        document,
        "Key files: silentair.py (proposed modem and simulation), baseline_fsk.py (existing approach), tests/test_modems.py (repeatable checks), README.md (setup and experiment commands). Report date: 26 November 2026.",
    )

    document.save(OUTPUT)
    print(f"wrote {OUTPUT}")


if __name__ == "__main__":
    build_report()

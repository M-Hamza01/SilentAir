"""Build the EE353 Stage 2 milestone report."""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


OUTPUT = Path(__file__).with_name("EE353_Stage2_Milestone_SilentAir.docx")
BLUE = "1F4E79"


def shade(cell, color):
    properties = cell._tc.get_or_add_tcPr()
    element = OxmlElement("w:shd")
    element.set(qn("w:fill"), color)
    properties.append(element)


def set_cell_text(cell, text, bold=False, color=None, size=9.5):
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
        table.autofit = False
        for column, width in zip(table.columns, widths):
            column.width = Inches(width)
        for row in table.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Inches(width)
    return table


def heading(document, text):
    paragraph = document.add_paragraph(style="Heading 1")
    paragraph.paragraph_format.space_before = Pt(8)
    paragraph.paragraph_format.space_after = Pt(3)
    run = paragraph.add_run(text)
    run.bold = True
    run.font.size = Pt(12)
    run.font.color.rgb = RGBColor.from_string(BLUE)


def body(document, text):
    paragraph = document.add_paragraph(text)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.line_spacing = 1.08
    return paragraph


def bullet(document, label, text):
    paragraph = document.add_paragraph(style="List Bullet")
    paragraph.paragraph_format.space_after = Pt(3)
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
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(2)


def add_header(document):
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(2)
    first = title.add_run("NATIONAL UNIVERSITY OF SCIENCES AND TECHNOLOGY\n")
    first.bold = True
    first.font.size = Pt(13)
    first.font.color.rgb = RGBColor.from_string(BLUE)
    second = title.add_run("EE-353 Computer Networks — Stage 2 Milestone Report\n")
    second.bold = True
    second.font.size = Pt(12)
    third = title.add_run("SilentAir | High-Frequency Acoustic Device-to-Device Link")
    third.bold = True
    third.font.size = Pt(12)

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
    properties.title = "EE353 Stage 2 Milestone Report | SilentAir"
    properties.subject = "Computer Networks project milestone"
    properties.author = "SilentAir Project Team"
    properties.last_modified_by = "SilentAir Project Team"
    properties.comments = ""
    configure(document)
    add_header(document)

    heading(document, "Progress and refined problem statement")
    body(
        document,
        "SilentAir implements a short-message link over laptop speakers and microphones "
        "for nearby devices without a usable network connection. The Stage 2 prototype "
        "includes an uncoded binary FSK baseline, a 4-ary chirp modem, live audio modes, "
        "and offline tests. The evaluation focuses on whether the receiver can recover "
        "a complete message when speaker roll-off, room echoes, gain changes, and "
        "independent audio clocks distort a frame.",
    )

    heading(document, "System features and initial implementation")
    bullet(document, "Audio and framing. ", "48 kHz mono audio in two data bands (13.5–16.2 and 16.4–19.2 kHz). Each frame carries 10 payload bytes and a two-byte integrity check formed from the low 16 bits of CRC-32.")
    bullet(document, "Baseline. ", "The reference modem maps bits to two stationary tones, locates a 16-symbol alternating preamble, and demodulates by non-coherent I/Q energy. Ultrasonic-mode tones are 16.8 and 18.8 kHz.")
    bullet(document, "Evaluation. ", "Tests record CRC-valid delivery, raw bit error rate (BER) when the payload is known, and correlation SNR. The chirp receiver also estimates clock drift and reports FEC corrections.")
    body(
        document,
        "In the baseline self-test, a frame with seeded 12 dB additive noise decoded "
        "with 0 errors in 96 payload and check bits and passed the integrity check.",
    )

    heading(document, "Proposed improvement")
    body(
        document,
        "SilentAir carries two coded bits per symbol using one of four tapered chirps. "
        "Each chirp sweeps a sub-band to reduce sensitivity to narrow frequency nulls. "
        "Start and end chirps occupy separate bands. The receiver validates their "
        "spacing and uses pilot blocks every 15 data symbols to adjust sampling time "
        "and update per-symbol gain estimates.",
    )
    body(
        document,
        "The transmitter interleaves a (10,4) block code across the frame to spread "
        "burst errors. The implemented code has minimum Hamming distance 4. The "
        "receiver scores all 16 codewords using soft bit metrics and can combine "
        "repeated copies using pilot-quality weights before checking payload integrity.",
    )

    document.add_page_break()

    heading(document, "Initial experiments and preliminary comparison")
    body(
        document,
        "Table 1. Single-transmission simulation using the same payload and channel "
        "model for both modems. Each band uses five seeds at 10 dB with multipath, "
        "speaker roll-off, and clock offsets from −400 to +400 ppm. Delivery requires "
        "a matching payload and a valid check.",
    )
    add_table(
        document,
        ["Data band", "Binary FSK", "SilentAir 4-CSK"],
        [
            ["13.5–16.2 kHz", "1/5", "1/5"],
            ["16.4–19.2 kHz", "1/5", "3/5"],
            ["Generated TX duration", "2.688 s", "8.176 s"],
        ],
        [2.7, 2.1, 2.6],
    )
    body(
        document,
        "SilentAir delivered more messages in the higher band and matched FSK in the "
        "lower band. With one copy per message, SilentAir's generated transmission "
        "lasted about three times as long, including coding, guards, pilots, and synchronization.",
    )

    body(
        document,
        "Table 2. Replay of archived high-frequency acoustic captures. Raw BER is "
        "measured before FEC. The last column counts detected copies that passed the "
        "integrity check.",
    )
    add_table(
        document,
        ["Capture", "Raw BER", "Mean corr. SNR", "CRC-valid / detected"],
        [
            ["Loopback / 13.5–16.2 kHz", "5.42%", "46.9 dB", "2/2"],
            ["Loopback / 16.4–19.2 kHz", "4.17%", "40.4 dB", "2/2"],
            ["Two laptops / 13.5–16.2 kHz", "—", "52.2 dB", "1/1"],
            ["Two laptops / 16.4–19.2 kHz", "—", "68.6 dB", "1/1"],
        ],
        [2.70, 0.95, 1.65, 2.1],
    )
    body(
        document,
        "The two-laptop captures lack reference payloads for BER calculation. The "
        "Stage 1 proposal recorded 35.0–38.7% BER and zero delivery in earlier FSK "
        "hardware trials. These measurements came from separate trials. Next experiments will measure delivery and "
        "goodput across distance and compare both modems on the same devices and placement.",
    )

    heading(document, "Current source code and evidence")
    body(
        document,
        "SilentAir_Stage2_Source.zip contains both modems, the test suite, the four "
        "recordings used in Table 2, and instructions for regenerating both tables "
        "with milestone_results.py.",
    )
    document.save(OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    build_report()

#!/usr/bin/env python3
"""
Master Academic Report Builder Orchestrator
Student: Mohit Raj Deo (12323329) | Roll No: 62
INT333: DevOps Advance Configuration Management
Lovely Professional University
"""

import os
import sys
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

REPORT_DIR = os.path.dirname(os.path.abspath(__file__))
MD_PATH = os.path.join(REPORT_DIR, "FINAL_PROJECT_REPORT.md")
DOCX_PATH = os.path.join(REPORT_DIR, "FINAL_PROJECT_REPORT.docx")
ARCH_IMG = os.path.join(REPORT_DIR, "diagram_mohit_architecture.png")

# Palette
COLOR_NAVY = RGBColor(15, 23, 42)        # #0F172A
COLOR_BLUE = RGBColor(37, 99, 235)       # #2563EB
COLOR_SLATE = RGBColor(71, 85, 105)      # #475569
COLOR_TEXT = RGBColor(30, 41, 59)        # #1E293B
COLOR_MUTED = RGBColor(100, 116, 139)    # #64748B
COLOR_GREEN = RGBColor(5, 150, 105)      # #059669
COLOR_AMBER = RGBColor(217, 119, 6)      # #D97706
COLOR_RED = RGBColor(220, 38, 38)        # #DC2626

def set_cell_background(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>'))

def set_cell_margins(cell, top=90, bottom=90, left=130, right=130):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(f'<w:tcMar {nsdecls("w")}><w:top w:w="{top}" w:type="dxa"/><w:bottom w:w="{bottom}" w:type="dxa"/><w:left w:w="{left}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/></w:tcMar>')
    tcPr.append(tcMar)

def set_table_borders(table, color="CBD5E1", sz="4"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="none"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)

def add_h1(doc, text):
    h = doc.add_paragraph()
    h.paragraph_format.space_before = Pt(16)
    h.paragraph_format.space_after = Pt(6)
    h.paragraph_format.keep_with_next = True
    r = h.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(16)
    r.font.bold = True
    r.font.color.rgb = COLOR_NAVY
    return h

def add_h2(doc, text):
    h = doc.add_paragraph()
    h.paragraph_format.space_before = Pt(13)
    h.paragraph_format.space_after = Pt(4)
    h.paragraph_format.keep_with_next = True
    r = h.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(12.5)
    r.font.bold = True
    r.font.color.rgb = COLOR_BLUE
    return h

def add_h3(doc, text):
    h = doc.add_paragraph()
    h.paragraph_format.space_before = Pt(9)
    h.paragraph_format.space_after = Pt(3)
    h.paragraph_format.keep_with_next = True
    r = h.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(11)
    r.font.bold = True
    r.font.color.rgb = COLOR_SLATE
    return h

def add_p(doc, text, bold=False, italic=False, space_after=5, align=WD_ALIGN_PARAGRAPH.LEFT):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(10)
    r.font.color.rgb = COLOR_TEXT
    r.bold = bold
    r.italic = italic
    return p

def add_bullet(doc, text, bold_prefix=""):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = "Calibri"
        r_pre.font.size = Pt(10)
        r_pre.font.bold = True
        r_pre.font.color.rgb = COLOR_NAVY
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(10)
    r.font.color.rgb = COLOR_TEXT
    return p

def add_code_block(doc, code_str, title=""):
    if title:
        tp = doc.add_paragraph()
        tp.paragraph_format.space_before = Pt(6)
        tp.paragraph_format.space_after = Pt(2)
        tp.paragraph_format.keep_with_next = True
        tr = tp.add_run(f"Listing: {title}")
        tr.font.name = "Calibri"
        tr.font.size = Pt(9)
        tr.font.bold = True
        tr.font.color.rgb = COLOR_SLATE

    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_background(cell, "F8FAFC")
    set_cell_margins(cell, top=100, bottom=100, left=140, right=140)

    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:color="E2E8F0"/>'
        f'<w:left w:val="single" w:sz="18" w:color="3B82F6"/>'
        f'<w:bottom w:val="single" w:sz="4" w:color="E2E8F0"/>'
        f'<w:right w:val="single" w:sz="4" w:color="E2E8F0"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(tcBorders)

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.05
    r = p.add_run(code_str.strip())
    r.font.name = "Consolas"
    r.font.size = Pt(8)
    r.font.color.rgb = RGBColor(15, 23, 42)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

def add_callout(doc, title, text, callout_type="NOTE"):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)

    color_map = {
        "NOTE": ("EFF6FF", "2563EB", COLOR_BLUE),
        "BEST PRACTICE": ("F0FDF4", "16A34A", COLOR_GREEN),
        "WARNING": ("FEF2F2", "DC2626", COLOR_RED),
        "ARCHITECTURE": ("FAF5FF", "7C3AED", RGBColor(124, 58, 237)),
    }
    bg_hex, border_hex, title_rgb = color_map.get(callout_type, ("F8FAFC", "64748B", COLOR_SLATE))

    set_cell_background(cell, bg_hex)
    set_cell_margins(cell, top=90, bottom=90, left=130, right=130)

    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/>'
        f'<w:left w:val="single" w:sz="20" w:color="{border_hex}"/>'
        f'<w:bottom w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(tcBorders)

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    r_tag = p.add_run(f"[{callout_type}] ")
    r_tag.font.name = "Calibri"
    r_tag.font.size = Pt(9)
    r_tag.font.bold = True
    r_tag.font.color.rgb = title_rgb

    r_title = p.add_run(f"{title}: ")
    r_title.font.name = "Calibri"
    r_title.font.size = Pt(9)
    r_title.font.bold = True
    r_title.font.color.rgb = COLOR_NAVY

    r_text = p.add_run(text)
    r_text.font.name = "Calibri"
    r_text.font.size = Pt(9)
    r_text.font.color.rgb = COLOR_TEXT

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

def add_table_data(doc, headers, rows, col_widths=None):
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, color="CBD5E1", sz="4")

    # Header Row
    for idx, heading in enumerate(headers):
        cell = tbl.cell(0, idx)
        set_cell_background(cell, "0F172A")
        set_cell_margins(cell, top=80, bottom=80, left=90, right=90)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(heading)
        r.font.name = "Calibri"
        r.font.size = Pt(8.5)
        r.font.bold = True
        r.font.color.rgb = RGBColor(255, 255, 255)

    # Data Rows
    for r_idx, row in enumerate(rows):
        bg = "FFFFFF" if r_idx % 2 == 0 else "F8FAFC"
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            set_cell_background(cell, bg)
            set_cell_margins(cell, top=60, bottom=60, left=90, right=90)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05
            r = p.add_run(str(val))
            r.font.name = "Calibri"
            r.font.size = Pt(8)
            r.font.color.rgb = COLOR_TEXT

    if col_widths and len(col_widths) == len(headers):
        for row in tbl.rows:
            for idx, width in enumerate(col_widths):
                row.cells[idx].width = Inches(width)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

def main():
    print("[1/4] Initializing Word Document...")
    doc = docx.Document()

    # 1-inch margins
    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

        # Header & Footer setup
        footer = section.footer
        p_ft = footer.paragraphs[0]
        p_ft.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r_ft = p_ft.add_run("INT333 Capstone Report | Mohit Raj Deo (12323329) | Lovely Professional University")
        r_ft.font.name = "Calibri"
        r_ft.font.size = Pt(8)
        r_ft.font.color.rgb = RGBColor(148, 163, 184)

    helpers = (add_h1, add_h2, add_h3, add_p, add_bullet, add_code_block, add_callout, add_table_data)
    md_content = []

    print("[2/4] Assembling Front Matter & Chapters...")
    from chapter_builder_part1 import build_front_matter
    from chapter_builder_part2 import build_chapters_1_to_4
    from chapter_builder_part3 import build_chapters_5_to_10

    build_front_matter(doc, md_content, helpers, ARCH_IMG)
    build_chapters_1_to_4(doc, md_content, helpers, ARCH_IMG)
    build_chapters_5_to_10(doc, md_content, helpers)

    print("[3/4] Writing Markdown file...")
    full_md = "\n".join(md_content)
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write(full_md)
    print(f"      Markdown saved to {MD_PATH} ({len(full_md)} characters, {len(full_md.split())} words)")

    print("[4/4] Writing Word docx file...")
    doc.save(DOCX_PATH)
    print(f"      Word docx saved to {DOCX_PATH}")

if __name__ == '__main__':
    main()

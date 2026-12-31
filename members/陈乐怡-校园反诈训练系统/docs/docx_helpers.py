"""python-docx 排版辅助函数：中文样式、封面、表格、代码块、图片。"""
from __future__ import annotations

import os

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

BODY_FONT = "宋体"
HEAD_FONT = "黑体"
CODE_FONT = "Consolas"


def set_run_font(run, name=BODY_FONT, size=10.5, bold=None, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), name)


def setup_document(title: str, author: str = "陈乐怡") -> Document:
    doc = Document()
    doc.core_properties.title = title
    doc.core_properties.author = author
    doc.core_properties.subject = "《软件工程实验》课程设计"

    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.54)
    section.bottom_margin = Cm(2.54)
    section.left_margin = Cm(2.8)
    section.right_margin = Cm(2.6)
    section.header_distance = Cm(1.5)
    section.footer_distance = Cm(1.5)

    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(10.5)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    normal.paragraph_format.space_after = Pt(0)

    for level, size in ((1, 16), (2, 14), (3, 12)):
        style = doc.styles[f"Heading {level}"]
        style.font.name = HEAD_FONT
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor(0, 0, 0)
        style._element.rPr.rFonts.set(qn("w:eastAsia"), HEAD_FONT)
        style.paragraph_format.space_before = Pt(12 if level == 1 else 8)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.line_spacing = 1.3

    add_page_number_footer(section)
    return doc


def add_page_number_footer(section):
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("第 ")
    set_run_font(run, BODY_FONT, 9)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run2 = paragraph.add_run()
    set_run_font(run2, BODY_FONT, 9)
    run2._r.append(fld_begin)
    run2._r.append(instr)
    run2._r.append(fld_end)
    run3 = paragraph.add_run(" 页")
    set_run_font(run3, BODY_FONT, 9)


def heading(doc, text: str, level: int = 1) -> None:
    paragraph = doc.add_paragraph(style=f"Heading {level}")
    if getattr(doc, "_pending_page_break", False):
        paragraph.paragraph_format.page_break_before = True
        doc._pending_page_break = False
    run = paragraph.add_run(text)
    set_run_font(run, HEAD_FONT, {1: 16, 2: 14, 3: 12}[level], bold=True)


def body(doc, text: str, indent: bool = True, bold: bool = False, size: float = 10.5):
    paragraph = doc.add_paragraph()
    if indent:
        paragraph.paragraph_format.first_line_indent = Pt(size * 2)
    run = paragraph.add_run(text)
    set_run_font(run, BODY_FONT, size, bold=bold)
    return paragraph


def bullet(doc, text: str, level: int = 0) -> None:
    paragraph = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    run = paragraph.add_run(text)
    set_run_font(run, BODY_FONT, 10.5)


def caption(doc, text: str, above: bool = False) -> None:
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(6 if above else 3)
    paragraph.paragraph_format.space_after = Pt(3 if above else 8)
    run = paragraph.add_run(text)
    set_run_font(run, BODY_FONT, 10, bold=above)


def add_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def add_table(doc, headers, rows, caption_text=None, widths=None, font_size=9,
              header_fill="DCE6F2", align_center=False, first_col_bold=False):
    if caption_text:
        caption(doc, caption_text, above=True)
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    header_cells = table.rows[0].cells
    for index, text in enumerate(headers):
        cell = header_cells[index]
        cell.text = ""
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(str(text))
        set_run_font(run, HEAD_FONT, font_size, bold=True)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        add_shading(cell, header_fill)

    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)

    for row_data in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row_data):
            cell = cells[index]
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if (align_center or index == 0) else WD_ALIGN_PARAGRAPH.LEFT
            run = paragraph.add_run("" if value is None else str(value))
            set_run_font(run, BODY_FONT, font_size, bold=(first_col_bold and index == 0))
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    if widths:
        total_width = sum(widths)
        if total_width > 15.5:
            widths = [width * 15.5 / total_width for width in widths]
        for row in table.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Cm(width)
    doc.add_paragraph()
    return table


def code_block(doc, code: str, caption_text=None) -> None:
    if caption_text:
        caption(doc, caption_text, above=True)
    lines = code.rstrip("\n").split("\n")
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.left_indent = Cm(0.4)
    paragraph.paragraph_format.right_indent = Cm(0.2)
    paragraph.paragraph_format.line_spacing = 1.0
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(8)

    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    for edge in ("top", "left", "bottom", "right"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:space"), "4")
        element.set(qn("w:color"), "D0D7E2")
        borders.append(element)
    p_pr.append(borders)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), "F5F7FA")
    p_pr.append(shd)

    for index, line in enumerate(lines):
        run = paragraph.add_run(line)
        set_run_font(run, CODE_FONT, 8.5)
        if index < len(lines) - 1:
            run.add_break()


def add_image(doc, path: str, caption_text: str, max_width_cm=15.5, max_height_cm=20.0):
    if not os.path.exists(path):
        body(doc, f"[缺少图片：{path}]")
        return
    with Image.open(path) as image:
        width_px, height_px = image.size
    width_cm = max_width_cm
    height_cm = width_cm * height_px / width_px
    if height_cm > max_height_cm:
        height_cm = max_height_cm
        width_cm = height_cm * width_px / height_px
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(4)
    run = paragraph.add_run()
    run.add_picture(path, width=Cm(width_cm))
    caption(doc, caption_text)


def note_box(doc, text: str) -> None:
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    cell = table.cell(0, 0)
    add_shading(cell, "FFF8E1")
    cell.text = ""
    paragraph = cell.paragraphs[0]
    run = paragraph.add_run(text)
    set_run_font(run, BODY_FONT, 9.5)
    doc.add_paragraph()


def cover_page(doc, project_name, project_number, project_title, experiment_time,
               location="N515", student="陈乐怡", student_id="2024102099",
               college="网络空间安全学院", major="网络空间安全", teacher="甘文生"):
    title = doc.add_paragraph()
    if getattr(doc, "_pending_page_break", False):
        title.paragraph_format.page_break_before = True
        doc._pending_page_break = False
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(6)
    title.paragraph_format.space_after = Pt(12)
    run = title.add_run("暨南大学本科实验报告专用纸")
    set_run_font(run, HEAD_FONT, 18, bold=True)

    table = doc.add_table(rows=6, cols=4)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    values = [
        ["课程名称", "《软件工程实验》", "成绩评定", ""],
        ["实验项目名称", f"《{project_name}》", "指导教师", teacher],
        ["实验项目编号", str(project_number), "实验项目类型", "综合实验"],
        ["实验地点", location, "学院", college],
        ["专业", major, "学生姓名", student],
        ["学号", student_id, "实验时间", experiment_time],
    ]
    widths = [2.9, 5.2, 3.1, 4.4]
    for row_index, row_values in enumerate(values):
        for col_index, value in enumerate(row_values):
            cell = table.cell(row_index, col_index)
            cell.width = Cm(widths[col_index])
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = paragraph.add_run(value)
            set_run_font(run, BODY_FONT, 10.5)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    for row in table.rows:
        row.height = Cm(0.9)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(10)

    heading_paragraph = doc.add_paragraph()
    heading_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    heading_paragraph.paragraph_format.space_before = Pt(12)
    heading_paragraph.paragraph_format.space_after = Pt(14)
    run = heading_paragraph.add_run(f"实验{project_number}：{project_title}")
    set_run_font(run, HEAD_FONT, 16, bold=True)


def page_break(doc) -> None:
    """在下一个标题或封面处设置分页，避免产生空白页。"""
    doc._pending_page_break = True

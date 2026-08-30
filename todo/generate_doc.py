"""
LLM Notebook 项目文档生成器 (Python 纯标准库版)
生成 PRD + SDD 合并文档 (.docx)
仅依赖 Python 标准库: zipfile, xml, struct
"""

import zipfile
import os
import struct
import datetime

# ==================== 常量定义 ====================
FONT_TITLE = "Microsoft YaHei"
FONT_BODY = "SimSun"
FONT_CODE = "Courier New"
COLOR_BLUE_HEADER = "2E75B6"
COLOR_P0 = "CC0000"
COLOR_P1 = "E67E22"
COLOR_P2 = "2E75B6"

MARGIN_TOP = 1440
MARGIN_BOTTOM = 1440
MARGIN_LEFT = 1800
MARGIN_RIGHT = 1800
PAGE_WIDTH = 11906
PAGE_HEIGHT = 16838
CONTENT_WIDTH = PAGE_WIDTH - MARGIN_LEFT - MARGIN_RIGHT  # 8306


# ==================== XML 辅助 ====================

def esc(text):
    """XML 转义"""
    if text is None:
        return ""
    s = str(text)
    s = s.replace("&", "&amp;")
    s = s.replace("<", "&lt;")
    s = s.replace(">", "&gt;")
    s = s.replace('"', "&quot;")
    return s


def xml_run(text, font=FONT_BODY, size=24, bold=False, italic=False, color=None):
    """生成 <w:r> 元素"""
    rpr_parts = []
    rpr_parts.append(f'<w:rFonts w:ascii="{esc(font)}" w:hAnsi="{esc(font)}" w:eastAsia="{esc(font)}"/>')
    rpr_parts.append(f'<w:sz w:val="{size}"/>')
    rpr_parts.append(f'<w:szCs w:val="{size}"/>')
    if bold:
        rpr_parts.append("<w:b/>")
    if italic:
        rpr_parts.append("<w:i/>")
    if color:
        rpr_parts.append(f'<w:color w:val="{esc(color)}"/>')
    rpr_inner = "".join(rpr_parts)
    return f'<w:r><w:rPr>{rpr_inner}</w:rPr><w:t xml:space="preserve">{esc(text)}</w:t></w:r>'


def xml_page_number_run(font=FONT_BODY, size=18, color="999999"):
    """生成页码 run"""
    rpr = f'<w:rPr><w:rFonts w:ascii="{esc(font)}" w:hAnsi="{esc(font)}" w:eastAsia="{esc(font)}"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/><w:color w:val="{esc(color)}"/></w:rPr>'
    return f'<w:r>{rpr}<w:fldChar w:fldCharType="begin"/></w:r><w:r>{rpr}<w:instrText xml:space="preserve"> PAGE </w:instrText></w:r><w:r>{rpr}<w:fldChar w:fldCharType="end"/></w:r>'


# ==================== 段落构建 ====================

class DocBuilder:
    def __init__(self):
        self.body_parts = []  # list of XML strings for <w:body> children
        self.rels = []  # (rId, type, target)
        self._rel_counter = 0

    def _next_rel_id(self):
        self._rel_counter += 1
        return f"rId{self._rel_counter}"

    def add_paragraph(self, runs_xml, ppr_xml=""):
        """添加段落, runs_xml 是 <w:r>... 的拼接字符串"""
        self.body_parts.append(f"<w:p>{ppr_xml}{runs_xml}</w:p>")

    def add_empty_paragraph(self, spacing_after=60):
        ppr = f'<w:pPr><w:spacing w:after="{spacing_after}"/></w:pPr>'
        self.body_parts.append(f"<w:p>{ppr}</w:p>")

    def add_page_break(self):
        run = '<w:r><w:br w:type="page"/></w:r>'
        self.body_parts.append(f"<w:p>{run}</w:p>")

    def body_p(self, text, font=FONT_BODY, size=24, bold=False, color=None,
               spacing_after=120, spacing_before=0, line=360, align=None, indent_left=None):
        """正文段落"""
        ppr_parts = []
        spacing = f'<w:spacing w:after="{spacing_after}" w:line="{line}" w:lineRule="auto"'
        if spacing_before > 0:
            spacing += f' w:before="{spacing_before}"'
        spacing += "/>"
        ppr_parts.append(spacing)
        if align:
            ppr_parts.append(f'<w:jc w:val="{align}"/>')
        if indent_left:
            ppr_parts.append(f'<w:ind w:left="{indent_left}"/>')
        ppr = f"<w:pPr>{''.join(ppr_parts)}</w:pPr>"

        if isinstance(text, list):
            runs = []
            for item in text:
                if isinstance(item, dict):
                    runs.append(xml_run(
                        item.get("text", ""),
                        font=item.get("font", font),
                        size=item.get("size", size),
                        bold=item.get("bold", bold),
                        color=item.get("color", color),
                    ))
                else:
                    runs.append(xml_run(str(item), font=font, size=size, bold=bold, color=color))
            runs_xml = "".join(runs)
        else:
            runs_xml = xml_run(text, font=font, size=size, bold=bold, color=color)

        self.body_parts.append(f"<w:p>{ppr}{runs_xml}</w:p>")

    def priority_text(self, text, priority):
        """带优先级标签的文本"""
        color_map = {"P0": COLOR_P0, "P1": COLOR_P1, "P2": COLOR_P2}
        return [
            {"text": text + " ", "font": FONT_BODY, "size": 24},
            {"text": f"[{priority}]", "font": FONT_BODY, "size": 22, "bold": True,
             "color": color_map.get(priority, "333333")},
        ]

    def code_p(self, text):
        """代码块段落"""
        ppr = '<w:pPr><w:spacing w:line="276" w:lineRule="auto"/><w:ind w:left="360"/></w:pPr>'
        run = xml_run(text, font=FONT_CODE, size=20, color="333333")
        self.body_parts.append(f"<w:p>{ppr}{run}</w:p>")

    def code_block(self, lines):
        for line in lines:
            self.code_p(line)

    def heading(self, text, level, color_override=None):
        """添加标题段落"""
        if level == 1:
            ppr = '<w:pPr><w:pStyle w:val="Heading1"/></w:pPr>'
            run = xml_run(text, font=FONT_TITLE, size=36, bold=True, color=color_override or "1F2937")
        elif level == 2:
            ppr = '<w:pPr><w:pStyle w:val="Heading2"/></w:pPr>'
            run = xml_run(text, font=FONT_TITLE, size=30, bold=True, color=color_override or "2E75B6")
        elif level == 3:
            ppr = '<w:pPr><w:pStyle w:val="Heading3"/></w:pPr>'
            run = xml_run(text, font=FONT_TITLE, size=26, bold=True, color=color_override or "374151")
        else:
            ppr = ""
            run = xml_run(text, font=FONT_TITLE, size=24, bold=True)
        self.body_parts.append(f"<w:p>{ppr}{run}</w:p>")

    def sub_title(self, text):
        """小节标题（加粗正文）"""
        ppr = '<w:pPr><w:spacing w:before="200" w:after="100" w:line="360" w:lineRule="auto"/></w:pPr>'
        run = xml_run(text, font=FONT_TITLE, size=24, bold=True)
        self.body_parts.append(f"<w:p>{ppr}{run}</w:p>")

    def add_table(self, headers, rows, col_widths):
        """添加表格"""
        table_parts = []
        total_width = sum(col_widths)

        # 表格属性
        tbl_pr = f'<w:tblPr><w:tblStyle w:val="TableGrid"/><w:tblW w:w="{total_width}" w:type="dxa"/>'
        tbl_pr += '<w:tblBorders>'
        tbl_pr += '<w:top w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        tbl_pr += '<w:left w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        tbl_pr += '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        tbl_pr += '<w:right w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        tbl_pr += '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        tbl_pr += '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        tbl_pr += '</w:tblBorders>'
        tbl_pr += '<w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="1" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
        tbl_pr += '</w:tblPr>'

        # 表格网格
        tbl_grid = "<w:tblGrid>"
        for w in col_widths:
            tbl_grid += f'<w:gridCol w:w="{w}"/>'
        tbl_grid += "</w:tblGrid>"

        table_parts.append(tbl_pr)
        table_parts.append(tbl_grid)

        # 表头行
        tr = "<w:tr>"
        tr += '<w:trPr><w:tblHeader/></w:trPr>'
        for i, h in enumerate(headers):
            w = col_widths[i]
            tc = f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>'
            tc += f'<w:shd w:val="clear" w:color="auto" w:fill="{COLOR_BLUE_HEADER}"/>'
            tc += '<w:vAlign w:val="center"/>'
            tc += '</w:tcPr>'
            ppr = '<w:pPr><w:jc w:val="center"/><w:spacing w:before="0" w:after="0"/></w:pPr>'
            run = xml_run(h, font=FONT_BODY, size=22, bold=True, color="FFFFFF")
            tc += f"<w:p>{ppr}{run}</w:p>"
            tc += "</w:tc>"
            tr += tc
        tr += "</w:tr>"
        table_parts.append(tr)

        # 数据行
        for row in rows:
            tr = "<w:tr>"
            for i, cell in enumerate(row):
                w = col_widths[i]
                tc = f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>'
                tc += '<w:vAlign w:val="center"/>'
                tc += '</w:tcPr>'

                if isinstance(cell, list):
                    # 多个段落
                    for para_items in cell:
                        if isinstance(para_items, list):
                            runs = []
                            for item in para_items:
                                if isinstance(item, dict):
                                    runs.append(xml_run(
                                        item.get("text", ""),
                                        font=item.get("font", FONT_BODY),
                                        size=item.get("size", 22),
                                        bold=item.get("bold", False),
                                        color=item.get("color"),
                                    ))
                                else:
                                    runs.append(xml_run(str(item), font=FONT_BODY, size=22))
                            ppr = '<w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>'
                            tc += f"<w:p>{ppr}{''.join(runs)}</w:p>"
                        else:
                            ppr = '<w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>'
                            run = xml_run(str(para_items), font=FONT_BODY, size=22)
                            tc += f"<w:p>{ppr}{run}</w:p>"
                else:
                    ppr = '<w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>'
                    run = xml_run(str(cell), font=FONT_BODY, size=22)
                    tc += f"<w:p>{ppr}{run}</w:p>"

                tc += "</w:tc>"
                tr += tc
            tr += "</w:tr>"
            table_parts.append(tr)

        tbl = "<w:tbl>" + "".join(table_parts) + "</w:tbl>"
        self.body_parts.append(tbl)

    def build_document_xml(self):
        """构建完整的 document.xml"""
        # Cover section + Content section (both in one body for simplicity)
        # We use sectPr to set page size/margins and headers/footers

        body_children = "\n".join(self.body_parts)

        # Header reference
        header_ref = '<w:headerReference w:type="default" r:id="rIdHeader"/>'
        footer_ref = '<w:footerReference w:type="default" r:id="rIdFooter"/>'

        sect_pr = "<w:sectPr>"
        sect_pr += header_ref
        sect_pr += footer_ref
        sect_pr += f'<w:pgSz w:w="{PAGE_WIDTH}" w:h="{PAGE_HEIGHT}"/>'
        sect_pr += f'<w:pgMar w:top="{MARGIN_TOP}" w:right="{MARGIN_RIGHT}" w:bottom="{MARGIN_BOTTOM}" w:left="{MARGIN_LEFT}" w:header="720" w:footer="720" w:gutter="0"/>'
        sect_pr += '<w:cols w:space="720"/>'
        sect_pr += '<w:docGrid w:type="linesAndChars" w:linePitch="360"/>'
        sect_pr += "</w:sectPr>"

        xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        xml += '<w:document xmlns:wpc="http://schemas.microsoft.com/office/word/2010/wordprocessingCanvas" '
        xml += 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        xml += 'xmlns:o="urn:schemas-microsoft-com:office:office" '
        xml += 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        xml += 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        xml += 'xmlns:v="urn:schemas-microsoft-com:vml" '
        xml += 'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        xml += 'xmlns:w10="urn:schemas-microsoft-com:office:word" '
        xml += 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        xml += 'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        xml += 'xmlns:wpg="http://schemas.microsoft.com/office/word/2010/wordprocessingGroup" '
        xml += 'xmlns:wpi="http://schemas.microsoft.com/office/word/2010/wordprocessingInk" '
        xml += 'xmlns:wne="http://schemas.microsoft.com/office/word/2006/wordml" '
        xml += 'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
        xml += 'mc:Ignorable="w14 wp14">'
        xml += f"<w:body>{body_children}{sect_pr}</w:body>"
        xml += "</w:document>"
        return xml

    def build_styles_xml(self):
        """构建 styles.xml"""
        xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        xml += '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        xml += 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        xml += 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        xml += 'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        xml += 'mc:Ignorable="w14">'

        # Default style
        xml += '<w:docDefaults>'
        xml += '<w:rPrDefault><w:rPr>'
        xml += f'<w:rFonts w:ascii="{FONT_BODY}" w:eastAsia="{FONT_BODY}" w:hAnsi="{FONT_BODY}" w:cs="{FONT_BODY}"/>'
        xml += '<w:sz w:val="24"/><w:szCs w:val="24"/>'
        xml += '<w:lang w:val="zh-CN" w:eastAsia="zh-CN" w:bidi="ar-SA"/>'
        xml += '</w:rPr></w:rPrDefault>'
        xml += '<w:pPrDefault><w:pPr><w:spacing w:after="160" w:line="259" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
        xml += '</w:docDefaults>'

        # Heading1
        xml += '<w:style w:type="paragraph" w:styleId="Heading1">'
        xml += '<w:name w:val="heading 1"/>'
        xml += '<w:basedOn w:val="Normal"/>'
        xml += '<w:next w:val="Normal"/>'
        xml += '<w:qFormat/>'
        xml += '<w:pPr><w:spacing w:before="360" w:after="200" w:line="360" w:lineRule="auto"/>'
        xml += '<w:outlineLvl w:val="0"/></w:pPr>'
        xml += '<w:rPr>'
        xml += f'<w:rFonts w:ascii="{FONT_TITLE}" w:eastAsia="{FONT_TITLE}" w:hAnsi="{FONT_TITLE}" w:cs="{FONT_TITLE}"/>'
        xml += '<w:b/><w:bCs/>'
        xml += '<w:sz w:val="36"/><w:szCs w:val="36"/>'
        xml += '<w:color w:val="1F2937"/>'
        xml += '</w:rPr>'
        xml += '</w:style>'

        # Heading2
        xml += '<w:style w:type="paragraph" w:styleId="Heading2">'
        xml += '<w:name w:val="heading 2"/>'
        xml += '<w:basedOn w:val="Normal"/>'
        xml += '<w:next w:val="Normal"/>'
        xml += '<w:qFormat/>'
        xml += '<w:pPr><w:spacing w:before="280" w:after="160" w:line="360" w:lineRule="auto"/>'
        xml += '<w:outlineLvl w:val="1"/></w:pPr>'
        xml += '<w:rPr>'
        xml += f'<w:rFonts w:ascii="{FONT_TITLE}" w:eastAsia="{FONT_TITLE}" w:hAnsi="{FONT_TITLE}" w:cs="{FONT_TITLE}"/>'
        xml += '<w:b/><w:bCs/>'
        xml += '<w:sz w:val="30"/><w:szCs w:val="30"/>'
        xml += '<w:color w:val="2E75B6"/>'
        xml += '</w:rPr>'
        xml += '</w:style>'

        # Heading3
        xml += '<w:style w:type="paragraph" w:styleId="Heading3">'
        xml += '<w:name w:val="heading 3"/>'
        xml += '<w:basedOn w:val="Normal"/>'
        xml += '<w:next w:val="Normal"/>'
        xml += '<w:qFormat/>'
        xml += '<w:pPr><w:spacing w:before="200" w:after="120" w:line="360" w:lineRule="auto"/>'
        xml += '<w:outlineLvl w:val="2"/></w:pPr>'
        xml += '<w:rPr>'
        xml += f'<w:rFonts w:ascii="{FONT_TITLE}" w:eastAsia="{FONT_TITLE}" w:hAnsi="{FONT_TITLE}" w:cs="{FONT_TITLE}"/>'
        xml += '<w:b/><w:bCs/>'
        xml += '<w:sz w:val="26"/><w:szCs w:val="26"/>'
        xml += '<w:color w:val="374151"/>'
        xml += '</w:rPr>'
        xml += '</w:style>'

        # Normal style
        xml += '<w:style w:type="paragraph" w:styleId="Normal">'
        xml += '<w:name w:val="Normal"/>'
        xml += '<w:qFormat/>'
        xml += '<w:pPr><w:spacing w:after="160" w:line="259" w:lineRule="auto"/></w:pPr>'
        xml += '<w:rPr>'
        xml += f'<w:rFonts w:ascii="{FONT_BODY}" w:eastAsia="{FONT_BODY}" w:hAnsi="{FONT_BODY}" w:cs="{FONT_BODY}"/>'
        xml += '<w:sz w:val="24"/><w:szCs w:val="24"/>'
        xml += '</w:rPr>'
        xml += '</w:style>'

        # TableGrid style
        xml += '<w:style w:type="table" w:styleId="TableGrid">'
        xml += '<w:name w:val="Table Grid"/>'
        xml += '<w:basedOn w:val="NormalTable"/>'
        xml += '<w:uiPriority w:val="39"/>'
        xml += '<w:tblPr>'
        xml += '<w:tblBorders>'
        xml += '<w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        xml += '<w:left w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        xml += '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        xml += '<w:right w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        xml += '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        xml += '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
        xml += '</w:tblBorders>'
        xml += '</w:tblPr>'
        xml += '</w:style>'

        # NormalTable style
        xml += '<w:style w:type="table" w:styleId="NormalTable">'
        xml += '<w:name w:val="Normal Table"/>'
        xml += '<w:uiPriority w:val="99"/>'
        xml += '<w:semiHidden/>'
        xml += '<w:unhideWhenUsed/>'
        xml += '<w:tblPr><w:tblInd w:w="0" w:type="auto"/>'
        xml += '<w:tblCellMar>'
        xml += '<w:top w:w="0" w:type="dxa"/>'
        xml += '<w:left w:w="108" w:type="dxa"/>'
        xml += '<w:bottom w:w="0" w:type="dxa"/>'
        xml += '<w:right w:w="108" w:type="dxa"/>'
        xml += '</w:tblCellMar>'
        xml += '</w:tblPr>'
        xml += '</w:style>'

        # TOC style
        xml += '<w:style w:type="paragraph" w:styleId="TOC1">'
        xml += '<w:name w:val="toc 1"/>'
        xml += '<w:basedOn w:val="Normal"/>'
        xml += '<w:next w:val="Normal"/>'
        xml += '<w:uiPriority w:val="39"/>'
        xml += '<w:unhideWhenUsed/>'
        xml += '<w:pPr><w:spacing w:before="120" w:after="40"/><w:ind w:left="0"/></w:pPr>'
        xml += '<w:rPr><w:b/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr>'
        xml += '</w:style>'

        xml += '<w:style w:type="paragraph" w:styleId="TOC2">'
        xml += '<w:name w:val="toc 2"/>'
        xml += '<w:basedOn w:val="Normal"/>'
        xml += '<w:next w:val="Normal"/>'
        xml += '<w:uiPriority w:val="39"/>'
        xml += '<w:unhideWhenUsed/>'
        xml += '<w:pPr><w:spacing w:before="40" w:after="40"/><w:ind w:left="360"/></w:pPr>'
        xml += '</w:style>'

        xml += '<w:style w:type="paragraph" w:styleId="TOC3">'
        xml += '<w:name w:val="toc 3"/>'
        xml += '<w:basedOn w:val="Normal"/>'
        xml += '<w:next w:val="Normal"/>'
        xml += '<w:uiPriority w:val="39"/>'
        xml += '<w:unhideWhenUsed/>'
        xml += '<w:pPr><w:spacing w:before="20" w:after="20"/><w:ind w:left="720"/></w:pPr>'
        xml += '<w:rPr><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
        xml += '</w:style>'

        xml += "</w:styles>"
        return xml

    def build_header_xml(self):
        """构建页眉 XML (header1.xml)"""
        xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        xml += '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        xml += 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        xml += 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        xml += 'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        xml += 'mc:Ignorable="w14">'

        ppr = '<w:pPr><w:jc w:val="right"/>'
        ppr += '<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="4" w:color="CCCCCC"/></w:pBdr>'
        ppr += '</w:pPr>'
        run = xml_run("LLM Notebook — 产品需求文档 & 系统设计文档", font=FONT_BODY, size=18, color="999999")

        xml += f"<w:p>{ppr}{run}</w:p>"
        xml += "</w:hdr>"
        return xml

    def build_footer_xml(self):
        """构建页脚 XML (footer1.xml)"""
        xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        xml += '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        xml += 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        xml += 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
        xml += 'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
        xml += 'mc:Ignorable="w14">'

        ppr = '<w:pPr><w:jc w:val="center"/></w:pPr>'
        run1 = xml_run("第 ", font=FONT_BODY, size=18, color="999999")
        run2 = xml_page_number_run(font=FONT_BODY, size=18, color="999999")
        run3 = xml_run(" 页", font=FONT_BODY, size=18, color="999999")

        xml += f"<w:p>{ppr}{run1}{run2}{run3}</w:p>"
        xml += "</w:ftr>"
        return xml


# ==================== 内容构建 ====================

def build_content(doc):
    """填充所有文档内容"""

    # ==================== 封面 ====================
    for _ in range(8):
        doc.add_empty_paragraph(spacing_after=0)

    # 项目名称
    doc.body_p("LLM Notebook", font=FONT_TITLE, size=56, bold=True, color=COLOR_BLUE_HEADER,
               spacing_after=200, align="center")

    # 副标题
    doc.body_p("AI驱动在线编程沙箱平台", font=FONT_TITLE, size=36, color="555555",
               spacing_after=400, align="center")

    # 分隔线 - 用一个带底部边框的空段落
    ppr = '<w:pPr><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="2E75B6"/></w:pBdr><w:spacing w:after="400"/></w:pPr>'
    doc.body_parts.append(f"<w:p>{ppr}</w:p>")

    # 文档信息
    doc_info = [
        ("文档类型", "产品需求文档(PRD) + 系统设计文档(SDD)"),
        ("版本", "v2.0"),
        ("日期", "2026-08-30"),
        ("状态", "评审中"),
        ("密级", "内部"),
    ]
    for label, value in doc_info:
        runs = [
            xml_run(label + "：", font=FONT_BODY, size=24, bold=True),
            xml_run(value, font=FONT_BODY, size=24),
        ]
        ppr = '<w:pPr><w:jc w:val="center"/><w:spacing w:after="100" w:line="360" w:lineRule="auto"/></w:pPr>'
        doc.body_parts.append(f"<w:p>{ppr}{''.join(runs)}</w:p>")

    # 分页
    doc.add_page_break()

    # ==================== 目录 ====================
    doc.heading("目录", 1)

    # 插入一个 TOC 域
    toc_ppr = '<w:pPr><w:spacing w:after="120"/></w:pPr>'
    toc_begin = '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
    toc_instr = '<w:r><w:instrText xml:space="preserve"> TOC \\o "1-3" \\h \\z \\u </w:instrText></w:r>'
    toc_separate = '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
    toc_end = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
    doc.body_parts.append(f"<w:p>{toc_ppr}{toc_begin}{toc_instr}{toc_separate}{toc_end}</w:p>")

    doc.add_page_break()

    # ================================================================
    # 第一部分：产品需求文档（PRD）
    # ================================================================
    doc.heading("第一部分：产品需求文档（PRD）", 1)

    # ---- 1. 项目概述 ----
    doc.heading("1. 项目概述", 2)

    doc.heading("1.1 项目背景", 3)
    doc.body_p("技术博客领域长期存在三大痛点：")
    doc.body_p(doc.priority_text("痛点一：起笔成本高。技术博主在写作时常常面临"白纸综合征"，从零开始组织文章结构、选择技术深度、编排代码示例，写作门槛高居不下。", "P0"))
    doc.body_p(doc.priority_text("痛点二：代码与文章割裂。传统博客平台仅支持静态代码块展示，读者无法在线运行、修改、验证代码，导致技术文章的可交互性和可信度大打折扣。", "P0"))
    doc.body_p(doc.priority_text("痛点三：平台同质化。现有平台（CSDN/Jianshu/Dev.to）功能雷同，缺乏差异化竞争力，且平台绑定形成数据孤岛，迁移成本高。", "P1"))

    doc.heading("1.2 产品定位", 3)
    doc.body_p("LLM Notebook = 个人博客 + AI写作助手 + 在线Jupyter执行环境")
    doc.body_p("以下简称"三位一体"模型：内容发布域 + 智能写作域 + 计算执行域三者融合，打造一站式技术内容创作与分享平台。")

    doc.heading("1.3 目标用户", 3)
    doc.body_p("主要目标用户：技术博主/开发者，偏好自托管场景，具备基本Docker部署能力。次要用户：读者/访客，浏览已发布文章并可选执行内嵌代码。")

    doc.heading("1.4 核心价值主张", 3)
    doc.body_p("① Idea→结构化草稿：用户输入灵感关键词，AI生成结构化草稿，大幅降低起笔门槛。")
    doc.body_p("② 文章内嵌可执行Notebook：文章中的代码不再是静态展示，读者可在线运行、查看结果，真正实现"可交互技术文章"。")
    doc.body_p("③ AI流式改写：支持8种改写动作（润色/扩写/精简/续写/重标题/摘要/标签/翻译），实现二次创作闭环。")

    # ---- 2. 产品架构（最小设计理念） ----
    doc.heading("2. 产品架构（最小设计理念）", 2)

    doc.heading("2.1 核心三域", 3)
    doc.body_p("产品架构围绕三个核心域构建：")
    doc.add_table(
        ["域", "核心实体", "职责"],
        [
            ["内容域", "Post / Tag / Category", "文章发布、分类、标签、搜索、归档"],
            ["计算域", "Notebook / Kernel", "Jupyter Notebook管理、内核生命周期、代码执行、流式输出"],
            ["智能域", "LLM / Idea", "AI生成、改写、灵感输入、参数控制、Mock模式"],
        ],
        [1500, 2500, 4306],
    )

    doc.heading("2.2 域间关系", 3)
    doc.body_p("Post ↔ Notebook：通过 :::notebook{id} 占位符将Notebook嵌入文章，实现内容与计算的融合。")
    doc.body_p("Idea → Post：用户输入灵感，AI生成草稿后落库为Post。")
    doc.body_p("Notebook → Post：Notebook可导出为Markdown文章，实现计算成果向内容的转化。")

    doc.heading("2.3 最小设计原则", 3)
    principles = [
        ["单用户自托管", "不做多租户，简化认证与权限模型，减少运维复杂度"],
        ["进程内Jupyter内核", "不依赖外部Jupyter Server，使用jupyter_client直接管理内核生命周期"],
        ["OpenAI兼容协议", "不做SDK全家桶，仅对接OpenAI API兼容的/v1/chat/completions端点"],
        ["SSE单向推送", "不做WebSocket，流式生成和代码执行输出均采用Server-Sent Events"],
        ["nbformat JSON单列", "不做Cell级关系表，Notebook整体以nbformat JSON存储在单个数据列"],
        ["Zustand+useAsync", "不做Redux/TanStack Query，采用轻量状态管理方案，减少样板代码"],
    ]
    doc.add_table(["原则", "理由"], principles, [2500, 5806])

    # ---- 3. 用户角色与核心场景 ----
    doc.heading("3. 用户角色与核心场景", 2)

    doc.heading("3.1 读者（Visitor）", 3)
    doc.body_p("浏览已发布文章、执行开放代码、搜索/标签/归档。无需登录，仅拥有读操作权限。")

    doc.heading("3.2 博主/管理员（Admin）", 3)
    doc.body_p("全权限，含AI生成、Notebook编辑、系统设置。唯一的写操作角色，负责内容创建、编辑、发布与管理。")

    doc.heading("3.3 核心场景", 3)
    doc.sub_title("S1 灵感成文")
    doc.body_p("Idea输入 → 参数选择（文风/篇幅/语言/含代码） → SSE流式生成 → 二次改写 → 保存为文章。用户从灵感关键词出发，AI生成完整草稿后可选择8种改写动作精调，最终保存为正式文章。")
    doc.sub_title("S2 在线执行")
    doc.body_p("Code Cell → 内核提交 → 流式输出 → 富媒体渲染。用户在Notebook编辑器中编写代码，后端提交至Jupyter内核执行，结果通过SSE流式返回前端，支持text/image/html/error等多种输出类型。")
    doc.sub_title("S3 读者阅读")
    doc.body_p("文章卡片 → 详情+TOC → 内嵌Notebook → 标签/搜索发现。读者在前台浏览文章时，可看到带有目录的文章详情页，其中嵌入的Notebook可直接执行代码。")
    doc.sub_title("S4 内容迁移")
    doc.body_p("Markdown/.ipynb导入导出、全站静态导出。支持从现有博客平台迁移内容，也可将全站内容导出为静态站点或zip包。")

    # ---- 4. 功能需求清单 ----
    doc.heading("4. 功能需求清单（精简核心集）", 2)

    doc.sub_title("FR-1 认证鉴权")
    doc.body_p(doc.priority_text("FR-1.1 管理员用户名+密码登录，bcrypt哈希", "P0"))
    doc.body_p(doc.priority_text("FR-1.2 JWT签发（HS256, 12h有效期）", "P0"))
    doc.body_p(doc.priority_text("FR-1.3 写操作鉴权，读操作公开", "P0"))
    doc.body_p(doc.priority_text("FR-1.4 访客代码执行开关", "P1"))

    doc.sub_title("FR-2 文章管理")
    doc.body_p(doc.priority_text("FR-2.1 文章CRUD+状态机(draft→published→archived)", "P0"))
    doc.body_p(doc.priority_text("FR-2.2 Markdown编辑+实时预览+自动保存", "P0"))
    doc.body_p(doc.priority_text("FR-2.3 文章关联Notebook(:::notebook{id}占位)", "P0"))
    doc.body_p(doc.priority_text("FR-2.4 标签多对多+分类一对多", "P0"))
    doc.body_p(doc.priority_text("FR-2.5 列表筛选+分页+搜索+批量操作", "P0"))
    doc.body_p(doc.priority_text("FR-2.6 导入Markdown/.ipynb，导出Markdown/.ipynb/全站zip", "P1"))

    doc.sub_title("FR-3 AI写作")
    doc.body_p(doc.priority_text("FR-3.1 Idea输入+参数(文风/篇幅/语言/含代码)", "P0"))
    doc.body_p(doc.priority_text("FR-3.2 SSE流式生成，前端增量渲染", "P0"))
    doc.body_p(doc.priority_text("FR-3.3 8种改写动作(润色/扩写/精简/续写/重标题/摘要/标签/翻译)", "P1"))
    doc.body_p(doc.priority_text("FR-3.4 生成历史持久化", "P1"))
    doc.body_p(doc.priority_text("FR-3.5 Mock模式(无Key可演示)", "P0"))

    doc.sub_title("FR-4 在线Jupyter")
    doc.body_p(doc.priority_text("FR-4.1 Notebook CRUD + Cell增删改移", "P0"))
    doc.body_p(doc.priority_text("FR-4.2 内核生命周期(按需启动/复用/空闲回收/重启/中断)", "P0"))
    doc.body_p(doc.priority_text("FR-4.3 流式代码执行(SSE)", "P0"))
    doc.body_p(doc.priority_text("FR-4.4 富媒体输出(stream/execute_result/display_data/error)", "P0"))
    doc.body_p(doc.priority_text("FR-4.5 执行超时保护(120s)", "P0"))
    doc.body_p(doc.priority_text("FR-4.6 变量快照", "P2"))
    doc.body_p(doc.priority_text("FR-4.7 安全模式(可选禁用危险API)", "P1"))

    doc.sub_title("FR-5 前台阅读")
    doc.body_p(doc.priority_text("FR-5.1 首页(Hero+卡片流+侧栏)", "P0"))
    doc.body_p(doc.priority_text("FR-5.2 文章详情(TOC+代码高亮+Notebook内嵌+阅读进度)", "P0"))
    doc.body_p(doc.priority_text("FR-5.3 亮/暗/跟随系统主题", "P0"))
    doc.body_p(doc.priority_text("FR-5.4 归档/标签/搜索/关于页", "P1"))
    doc.body_p(doc.priority_text("FR-5.5 响应式(桌面/平板/移动)", "P0"))

    doc.sub_title("FR-6 后台管理")
    doc.body_p(doc.priority_text("FR-6.1 仪表盘(统计+趋势+最近编辑)", "P1"))
    doc.body_p(doc.priority_text("FR-6.2 文章管理+灵感工坊+Notebook工作台+设置", "P0"))

    doc.sub_title("FR-7 系统")
    doc.body_p(doc.priority_text("FR-7.1 统一JSON响应+错误码", "P0"))
    doc.body_p(doc.priority_text("FR-7.2 健康检查", "P0"))
    doc.body_p(doc.priority_text("FR-7.3 Docker一键部署", "P0"))

    # ---- 5. 非功能需求 ----
    doc.heading("5. 非功能需求", 2)
    doc.add_table(
        ["类别", "要求"],
        [
            ["性能", "列表P95<200ms; 详情<300ms; 内核冷启动<8s; SSE首字节<2s"],
            ["容量", "1000+文章; 单篇5万字不卡顿"],
            ["可靠性", "内核崩溃自动重启; LLM失败降级; DB写失败不影响读"],
            ["安全性", "密码哈希; JWT鉴权; 内核隔离; 输出限制; 可选危险API拦截; 密钥不落前端"],
            ["可维护性", "前后端分层; 类型标注; 核心服务测试覆盖≥60%"],
            ["可移植性", "Docker一键; 依赖锁定"],
        ],
        [1800, 6506],
    )

    # ---- 6. 数据模型 ----
    doc.heading("6. 数据模型（概念层）", 2)
    doc.body_p("核心实体关系如下：")
    doc.code_block([
        "User 1--N Post N--M Tag",
        "            |",
        "            N--1 Category",
        "            |",
        "            N--1 Notebook (content: JSON nbformat)",
        "",
        "User 1--N IdeaRun 0..1--Post",
        "Setting (KV)",
    ])

    # ---- 7. API概要 ----
    doc.heading("7. API概要", 2)
    doc.add_table(
        ["方法", "路径", "说明"],
        [
            ["POST", "/api/auth/login", "管理员登录，返回JWT"],
            ["GET", "/api/posts", "文章列表（支持筛选/分页）"],
            ["GET", "/api/posts/{id}", "文章详情"],
            ["POST", "/api/posts", "创建文章"],
            ["PUT", "/api/posts/{id}", "更新文章"],
            ["DELETE", "/api/posts/{id}", "删除文章"],
            ["POST", "/api/llm/generate", "SSE流式生成"],
            ["POST", "/api/llm/rewrite", "SSE流式改写"],
            ["GET", "/api/notebooks", "Notebook列表"],
            ["GET", "/api/notebooks/{id}", "Notebook详情"],
            ["POST", "/api/notebooks", "创建Notebook"],
            ["PUT", "/api/notebooks/{id}", "更新Notebook"],
            ["POST", "/api/kernels/start", "启动内核"],
            ["POST", "/api/kernels/{id}/execute", "SSE流式执行代码"],
            ["POST", "/api/kernels/{id}/interrupt", "中断执行"],
            ["GET", "/api/tags", "标签列表"],
            ["GET", "/api/categories", "分类列表"],
            ["GET", "/api/settings", "系统设置"],
            ["PUT", "/api/settings", "更新设置"],
            ["GET", "/api/health", "健康检查"],
        ],
        [1200, 2800, 4306],
    )

    # ---- 8. 验收标准 ----
    doc.heading("8. 验收标准", 2)
    acceptance_criteria = [
        ["AC-1", "登录成功返回JWT，未授权写操作返回401"],
        ["AC-2", "文章状态机正确转换，已发布文章在前台可见"],
        ["AC-3", "Markdown编辑器实时预览与保存正常工作"],
        ["AC-4", "AI生成SSE流式返回，前端增量渲染无闪屏"],
        ["AC-5", "Mock模式在无LLM Key时可正常演示"],
        ["AC-6", "Notebook Cell执行返回正确结果，富媒体渲染正常"],
        ["AC-7", "内核空闲回收、崩溃重启、超时中断均正常工作"],
        ["AC-8", "文章内嵌Notebook正确渲染，代码可执行"],
        ["AC-9", "亮/暗主题切换正常，响应式布局在三端可用"],
        ["AC-10", "Docker一键部署成功，所有服务正常启动"],
        ["AC-11", "导入Markdown/.ipynb正确解析，导出格式正确"],
        ["AC-12", "8种改写动作均返回有效结果"],
        ["AC-13", "健康检查端点返回正确状态"],
        ["AC-14", "列表P95<200ms，详情<300ms"],
    ]
    doc.add_table(["编号", "验收条件"], acceptance_criteria, [1200, 7106])

    # ---- 9. 里程碑 ----
    doc.heading("9. 里程碑", 2)
    doc.add_table(
        ["里程碑", "范围", "目标"],
        [
            ["M1", "认证+文章CRUD+基础前台", "可发布文章并在前台浏览"],
            ["M2", "Markdown编辑+预览+自动保存", "编辑体验达标"],
            ["M3", "AI生成(SSE)+Mock模式", "灵感成文闭环可用"],
            ["M4", "Notebook+内核执行", "在线执行闭环可用"],
            ["M5", "文章嵌入Notebook+前台详情页", "三域融合达标"],
            ["M6", "主题+响应式+搜索/标签/归档", "前台体验完整"],
            ["M7", "改写+导入导出+仪表盘", "功能完备"],
            ["M8", "Docker部署+测试+文档", "生产可发布"],
        ],
        [1500, 3300, 3506],
    )

    # ================================================================
    # 第二部分：系统设计文档（SDD）
    # ================================================================
    doc.add_page_break()
    doc.heading("第二部分：系统设计文档（SDD）", 1)

    # ---- 10. 架构总览 ----
    doc.heading("10. 架构总览", 2)

    doc.heading("10.1 分层架构图", 3)
    doc.body_p("系统采用三层架构：")
    doc.code_block([
        "+---------------------------------------------------+",
        "|              Browser SPA (React 18)               |",
        "|  +-----------+ +-----------+ +-----------------+  |",
        "|  | PostView  | | Notebook  | | Idea Workshop   |  |",
        "|  | Markdown  | | Editor    | | (SSE Consumer)  |  |",
        "|  +-----------+ +-----------+ +-----------------+  |",
        "+-----------------------|---------------------------+",
        "                        | HTTP/SSE",
        "+-----------------------|---------------------------+",
        "|              FastAPI (Python 3.11+)              |",
        "|  +----------+ +----------+ +------------------+  |",
        "|  | Post Svc | | Notebook | | LLM Svc          |  |",
        "|  | Tag Svc  | | Kernel   | | (OpenAI Compat)  |  |",
        "|  | Auth Svc | | Pool Mgr | | Mock Mode        |  |",
        "|  +----------+ +----------+ +------------------+  |",
        "+-------|---------------|---------------|----------+",
        "        |               |               |",
        "+-------|---+   +-------|---+   +-------|----------+",
        "| SQLite/PG |   | Jupyter   |   | LLM Provider    |",
        "| (ORM)     |   | Kernel    |   | (OpenAI/DeepSeek)|",
        "+-----------+   | Pool      |   +------------------+",
        "                 +----------+",
    ])

    doc.heading("10.2 7大关键设计决策及理由", 3)
    doc.add_table(
        ["序号", "决策", "理由"],
        [
            ["1", "内核直管（jupyter_client）", "避免外部Jupyter Server的部署复杂度和网络开销，进程内管理更可控"],
            ["2", "OpenAI兼容协议", "覆盖最大兼容性（OpenAI/DeepSeek/本地模型等），最小接入成本"],
            ["3", "SSE而非WebSocket", "流式场景本质单向，SSE平台兼容性更好、实现更简单"],
            ["4", "SQLite主库", "单用户自托管场景不需要PG的并发能力，零运维成本"],
            ["5", "Zustand而非Redux", "轻量、API简洁、无样板代码，适合中小型应用"],
            ["6", "textarea+CodeMirror按需加载", "纯文本编辑用textarea轻量化，代码编辑才加载CodeMirror，减小包体积"],
            ["7", "nbformat JSON单列存储", "Notebook整体存储避免Cell级关系表的复杂度，与nbformat原生兼容"],
        ],
        [800, 2500, 5006],
    )

    # ---- 11. 技术选型 ----
    doc.heading("11. 技术选型", 2)

    doc.heading("11.1 后端", 3)
    doc.add_table(
        ["组件", "技术", "版本", "用途"],
        [
            ["Web框架", "FastAPI", "0.110+", "异步高性能，自动OpenAPI文档"],
            ["ORM", "SQLAlchemy", "2.0+", "声明式模型，异步支持"],
            ["数据校验", "Pydantic", "v2", "请求/响应模型校验"],
            ["HTTP客户端", "httpx", "最新", "异步调用LLM API"],
            ["Jupyter客户端", "jupyter_client", "最新", "进程内内核管理"],
            ["数据库", "SQLite/PostgreSQL", "-", "开发用SQLite，生产可切PG"],
        ],
        [1500, 2000, 1000, 3806],
    )

    doc.heading("11.2 前端", 3)
    doc.add_table(
        ["组件", "技术", "版本", "用途"],
        [
            ["UI框架", "React", "18", "组件化开发"],
            ["类型系统", "TypeScript", "5.x", "类型安全"],
            ["构建工具", "Vite", "5", "极速HMR与构建"],
            ["样式", "TailwindCSS", "3", "原子化CSS，暗主题支持"],
            ["状态管理", "Zustand", "4", "轻量状态管理"],
        ],
        [1500, 2000, 1000, 3806],
    )

    doc.heading("11.3 部署", 3)
    doc.body_p("Docker + docker-compose，一键启动前后端+Nginx反向代理。")

    # ---- 12. 数据模型设计 ----
    doc.heading("12. 数据模型设计", 2)

    doc.heading("12.1 ER关系", 3)
    doc.code_block([
        "User 1--N Post      Post N--M Tag",
        "User 1--N IdeaRun   Post N--1 Category",
        "Post 1--N Notebook  IdeaRun 0..1--Post",
        "Setting (KV表)",
    ])

    doc.heading("12.2 表结构", 3)
    doc.sub_title("User表")
    doc.add_table(
        ["字段", "类型", "约束", "说明"],
        [
            ["id", "Integer", "PK, AUTO", "主键"],
            ["username", "String(50)", "UNIQUE, NOT NULL", "用户名"],
            ["password_hash", "String(128)", "NOT NULL", "bcrypt哈希"],
            ["created_at", "DateTime", "NOT NULL", "创建时间"],
        ],
        [2000, 1800, 2200, 2306],
    )

    doc.sub_title("Post表")
    doc.add_table(
        ["字段", "类型", "约束", "说明"],
        [
            ["id", "Integer", "PK, AUTO", "主键"],
            ["title", "String(200)", "NOT NULL", "标题"],
            ["content", "Text", "NOT NULL", "Markdown正文"],
            ["summary", "String(500)", "-", "摘要"],
            ["status", "Enum", "NOT NULL", "draft/published/archived"],
            ["author_id", "Integer", "FK->User", "作者"],
            ["category_id", "Integer", "FK->Category", "分类"],
            ["notebook_id", "Integer", "FK->Notebook, NULL", "关联Notebook"],
            ["created_at", "DateTime", "NOT NULL", "创建时间"],
            ["updated_at", "DateTime", "NOT NULL", "更新时间"],
            ["published_at", "DateTime", "NULL", "发布时间"],
        ],
        [2000, 1800, 2200, 2306],
    )

    doc.sub_title("Notebook表")
    doc.add_table(
        ["字段", "类型", "约束", "说明"],
        [
            ["id", "Integer", "PK, AUTO", "主键"],
            ["name", "String(200)", "NOT NULL", "Notebook名称"],
            ["content", "JSON", "NOT NULL", "nbformat 4.5 JSON"],
            ["post_id", "Integer", "FK->Post, NULL", "关联文章"],
            ["created_at", "DateTime", "NOT NULL", "创建时间"],
            ["updated_at", "DateTime", "NOT NULL", "更新时间"],
        ],
        [2000, 1800, 2200, 2306],
    )

    doc.sub_title("IdeaRun表")
    doc.add_table(
        ["字段", "类型", "约束", "说明"],
        [
            ["id", "Integer", "PK, AUTO", "主键"],
            ["idea", "Text", "NOT NULL", "灵感输入"],
            ["params", "JSON", "-", "生成参数"],
            ["result", "Text", "-", "生成结果"],
            ["post_id", "Integer", "FK->Post, NULL", "生成的文章"],
            ["user_id", "Integer", "FK->User", "发起用户"],
            ["created_at", "DateTime", "NOT NULL", "创建时间"],
        ],
        [2000, 1800, 2200, 2306],
    )

    doc.heading("12.3 Notebook JSON结构（nbformat 4.5）", 3)
    doc.code_block([
        "{",
        '  "nbformat": 4,',
        '  "nbformat_minor": 5,',
        '  "metadata": { "kernelspec": { "display_name": "Python 3", "language": "python" } },',
        '  "cells": [',
        "    {",
        '      "cell_type": "code",',
        '      "source": ["print(\'hello\')"],',
        '      "outputs": [{ "output_type": "stream", "text": ["hello\\n"] }],',
        '      "execution_count": 1',
        "    }",
        "  ]",
        "}",
    ])

    # ---- 13. API设计 ----
    doc.heading("13. API设计", 2)

    doc.heading("13.1 统一响应格式 + 错误码分段", 3)
    doc.body_p("成功响应：")
    doc.code_block([
        '{ "code": 0, "data": { ... }, "message": "ok" }',
    ])
    doc.body_p("错误响应：")
    doc.code_block([
        '{ "code": 40100, "data": null, "message": "Unauthorized" }',
    ])
    doc.body_p("错误码分段：40000-40999客户端错误，41000-41999认证错误，42000-42999业务错误，50000-50999服务端错误。")

    doc.heading("13.2 认证端点", 3)
    doc.add_table(
        ["方法", "路径", "说明"],
        [
            ["POST", "/api/auth/login", "登录，返回JWT"],
            ["POST", "/api/auth/refresh", "刷新Token"],
            ["GET", "/api/auth/me", "获取当前用户信息"],
        ],
        [1200, 2800, 4306],
    )

    doc.heading("13.3 文章端点", 3)
    doc.add_table(
        ["方法", "路径", "说明"],
        [
            ["GET", "/api/posts", "列表（status/tag/category/page/size筛选）"],
            ["GET", "/api/posts/{id}", "详情"],
            ["POST", "/api/posts", "创建"],
            ["PUT", "/api/posts/{id}", "更新"],
            ["DELETE", "/api/posts/{id}", "删除"],
            ["POST", "/api/posts/import", "导入（Markdown/.ipynb）"],
            ["GET", "/api/posts/{id}/export", "导出（format参数）"],
        ],
        [1200, 2800, 4306],
    )

    doc.heading("13.4 LLM生成端点(SSE)", 3)
    doc.add_table(
        ["方法", "路径", "说明"],
        [
            ["POST", "/api/llm/generate", "SSE流式生成（Idea+参数）"],
            ["POST", "/api/llm/rewrite", "SSE流式改写（内容+动作类型）"],
            ["GET", "/api/llm/history", "生成历史"],
        ],
        [1200, 2800, 4306],
    )

    doc.heading("13.5 Notebook与内核端点", 3)
    doc.add_table(
        ["方法", "路径", "说明"],
        [
            ["GET", "/api/notebooks", "Notebook列表"],
            ["GET", "/api/notebooks/{id}", "Notebook详情"],
            ["POST", "/api/notebooks", "创建Notebook"],
            ["PUT", "/api/notebooks/{id}", "更新Notebook"],
            ["DELETE", "/api/notebooks/{id}", "删除Notebook"],
            ["POST", "/api/kernels/start", "启动内核"],
            ["GET", "/api/kernels/{id}/status", "内核状态"],
            ["POST", "/api/kernels/{id}/execute", "SSE执行代码"],
            ["POST", "/api/kernels/{id}/interrupt", "中断执行"],
            ["POST", "/api/kernels/{id}/restart", "重启内核"],
        ],
        [1200, 2800, 4306],
    )

    doc.heading("13.6 其他端点", 3)
    doc.add_table(
        ["方法", "路径", "说明"],
        [
            ["GET", "/api/tags", "标签列表"],
            ["POST", "/api/tags", "创建标签"],
            ["GET", "/api/categories", "分类列表"],
            ["POST", "/api/categories", "创建分类"],
            ["GET", "/api/settings", "获取设置"],
            ["PUT", "/api/settings", "更新设置"],
            ["GET", "/api/health", "健康检查"],
            ["GET", "/api/stats", "统计数据"],
        ],
        [1200, 2800, 4306],
    )

    # ---- 14. 关键流程设计 ----
    doc.heading("14. 关键流程设计", 2)

    doc.heading("14.1 LLM流式生成时序图", 3)
    doc.code_block([
        "Frontend              FastAPI              LLM/Mock",
        "   |                     |                    |",
        "   |--POST /llm/generate-->|                  |",
        "   |  (idea, params)     |                    |",
        "   |                     |--stream request-->|",
        "   |                     |  (prompt+stream)  |",
        "   |<--SSE: chunk 1------|<-token 1----------|",
        "   |<--SSE: chunk 2------|<-token 2----------|",
        "   |  ...                |  ...               |",
        "   |<--SSE: [DONE]-------|<-[DONE]-----------|",
        "   |                     |                    |",
        "   |  (save to IdeaRun)  |                    |",
    ])

    doc.heading("14.2 Jupyter内核管理", 3)
    doc.sub_title("KernelPool架构")
    doc.body_p("KernelPool维护一个内核实例池，按需启动、复用、空闲回收（默认30min）、崩溃自动重启。每个Notebook最多关联1个活跃内核。")
    doc.sub_title("执行流程")
    doc.code_block([
        "1. 客户端发送代码到 /kernels/{id}/execute",
        "2. 后端将代码提交至内核 execute()",
        "3. 通过 on_iopub 回调流式获取输出",
        "4. 将输出通过SSE推送到前端",
        "5. 执行完成或超时后发送[DONE]",
    ])
    doc.sub_title("超时/中断机制")
    doc.body_p("执行超时120s，超时后自动中断内核并返回超时错误。用户可手动点击中断按钮，触发内核interrupt()。")
    doc.sub_title("安全策略")
    doc.body_p("可选开启安全模式，禁止执行os.system/subprocess/eval等危险API。访客执行代码需管理员开启访客执行开关。")

    doc.heading("14.3 文章与Notebook融合", 3)
    doc.body_p("文章中使用 :::notebook{id} 占位符嵌入Notebook。前台渲染时Markdown解析器识别占位符并替换为NotebookView组件。NotebookView内可直接执行代码、查看输出结果。")

    doc.heading("14.4 前台渲染流程", 3)
    doc.body_p("PostPage → 解析Markdown内容 → 识别:::notebook{}占位符 → 替换为NotebookView组件 → 最终渲染=MarkdownView+NotebookView。两种视图组件共存于同一页面，无缝融合。")

    # ---- 15. 前端设计 ----
    doc.heading("15. 前端设计", 2)

    doc.heading("15.1 路由表", 3)
    doc.add_table(
        ["路径", "组件", "权限"],
        [
            ["/", "HomePage", "公开"],
            ["/posts/:slug", "PostDetailPage", "公开"],
            ["/tags", "TagsPage", "公开"],
            ["/archives", "ArchivesPage", "公开"],
            ["/search", "SearchPage", "公开"],
            ["/about", "AboutPage", "公开"],
            ["/admin", "DashboardPage", "管理员"],
            ["/admin/posts", "PostManagePage", "管理员"],
            ["/admin/posts/new", "PostEditPage", "管理员"],
            ["/admin/posts/:id/edit", "PostEditPage", "管理员"],
            ["/admin/idea", "IdeaWorkshopPage", "管理员"],
            ["/admin/notebooks", "NotebookListPage", "管理员"],
            ["/admin/notebooks/:id", "NotebookEditPage", "管理员"],
            ["/admin/settings", "SettingsPage", "管理员"],
            ["/login", "LoginPage", "公开"],
        ],
        [2800, 2500, 3006],
    )

    doc.heading("15.2 视觉规范", 3)
    doc.sub_title("色板")
    doc.add_table(
        ["用途", "亮色", "暗色"],
        [
            ["主色", "#2E75B6", "#5BA3D9"],
            ["背景", "#FFFFFF", "#1A1B1E"],
            ["文字", "#1F2937", "#E5E7EB"],
            ["代码块背景", "#F3F4F6", "#2D2D2D"],
            ["边框", "#E5E7EB", "#374151"],
            ["强调/链接", "#2563EB", "#60A5FA"],
        ],
        [2000, 2500, 3806],
    )
    doc.sub_title("字体")
    doc.body_p("标题：微软雅黑，正文：宋体 12pt，代码：Courier New 10pt。行距1.5倍。")
    doc.sub_title("布局")
    doc.body_p("前台最大宽度1200px居中，侧栏300px，文章详情正文800px。后台固定左侧栏+右内容区。")

    doc.heading("15.3 状态管理", 3)
    doc.body_p("采用Zustand 4作为全局状态管理，主要store包括：")
    doc.add_table(
        ["Store", "职责"],
        [
            ["authStore", "用户登录状态、JWT、登出"],
            ["postStore", "文章列表/当前文章/筛选条件"],
            ["notebookStore", "Notebook列表/当前Notebook/内核状态"],
            ["themeStore", "主题模式(light/dark/system)"],
            ["llmStore", "AI生成状态/流式数据/参数"],
        ],
        [2500, 5806],
    )

    # ---- 16. 安全设计 ----
    doc.heading("16. 安全设计", 2)
    doc.heading("16.1 威胁模型与对策表", 3)
    doc.add_table(
        ["威胁", "风险级别", "对策"],
        [
            ["密码泄露", "高", "bcrypt哈希，不明文存储"],
            ["JWT伪造/窃取", "高", "HS256+12h过期，密钥环境变量"],
            ["内核代码注入", "高", "可选危险API拦截，访客执行开关"],
            ["LLM API Key泄露", "高", "Key仅存后端环境变量，不落前端"],
            ["XSS", "中", "Markdown渲染内容消毒，禁止v-html"],
            ["CSRF", "中", "JWT在Header中传输，非Cookie，天然免疫"],
            ["内核资源耗尽", "中", "执行超时120s，空闲回收，最大内核数限制"],
            ["SQL注入", "低", "SQLAlchemy ORM参数化查询"],
        ],
        [2000, 1500, 4806],
    )

    # ---- 17. 测试策略 ----
    doc.heading("17. 测试策略", 2)

    doc.heading("17.1 后端pytest", 3)
    doc.body_p("使用pytest + httpx异步测试客户端。核心服务测试覆盖率≥60%。主要测试范围：")
    doc.body_p("- 认证流程：登录/JWT签发/刷新/鉴权")
    doc.body_p("- 文章CRUD：创建/读取/更新/删除/状态转换")
    doc.body_p("- Notebook管理：CRUD/Cell操作")
    doc.body_p("- 内核生命周期：启动/执行/中断/重启/回收")
    doc.body_p("- LLM服务：Mock模式测试、SSE流式测试")

    doc.heading("17.2 前端Playwright", 3)
    doc.body_p("使用Playwright进行E2E测试。主要场景：登录流程、文章编辑保存、AI生成流程、Notebook执行流程、主题切换。")

    doc.heading("17.3 HTTP冒烟测试", 3)
    doc.body_p("使用curl/httpie对所有API端点进行冒烟测试，确保端点可达、响应格式正确、错误码匹配。")

    # ---- 18. 部署与运行 ----
    doc.heading("18. 部署与运行", 2)

    doc.heading("18.1 环境变量", 3)
    doc.add_table(
        ["变量", "说明", "默认值"],
        [
            ["DATABASE_URL", "数据库连接串", "sqlite:///./data.db"],
            ["LLM_API_BASE", "LLM API基址URL", "https://api.openai.com/v1"],
            ["LLM_API_KEY", "LLM API密钥", "-"],
            ["LLM_MODEL", "模型名称", "gpt-3.5-turbo"],
            ["JWT_SECRET", "JWT签名密钥", "-"],
            ["JWT_EXPIRES_HOURS", "JWT有效期(小时)", "12"],
            ["ALLOW_VISITOR_EXEC", "访客代码执行开关", "false"],
            ["KERNEL_IDLE_TIMEOUT", "内核空闲回收时间(秒)", "1800"],
            ["KERNEL_EXEC_TIMEOUT", "执行超时(秒)", "120"],
        ],
        [2500, 3500, 2306],
    )

    doc.heading("18.2 启动方式", 3)
    doc.sub_title("开发模式")
    doc.code_block([
        "# 后端",
        "uvicorn app.main:app --reload --port 8000",
        "# 前端",
        "npm run dev  # Vite dev server on :5173",
    ])
    doc.sub_title("生产模式")
    doc.code_block([
        "# 后端",
        "uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2",
        "# 前端",
        "npm run build  # 构建到dist/",
        "# Nginx反向代理前端静态资源+后端API",
    ])
    doc.sub_title("Docker模式")
    doc.code_block([
        "docker-compose up -d",
        "# 包含：",
        "#   - backend (FastAPI)",
        "#   - frontend (Nginx + 构建产物)",
        "#   - db (PostgreSQL, 可选)",
    ])

    # ================================================================
    # 第三部分：差距评估与待办
    # ================================================================
    doc.add_page_break()
    doc.heading("第三部分：差距评估与待办", 1)

    # ---- 19. 差距评估 ----
    doc.heading("19. 差距评估", 2)

    doc.heading("19.1 六维度打分", 3)
    doc.add_table(
        ["维度", "得分(1-10)", "说明"],
        [
            ["安全", "4", "密码哈希已有，但CORS/限流/安全头缺失"],
            ["数据", "5", "SQLite可用但无迁移工具、无备份策略"],
            ["可观测", "2", "无日志、无指标、无告警"],
            ["容器", "5", "Dockerfile存在但未优化、无健康检查"],
            ["前端", "6", "功能基本完备，但无测试、无性能优化"],
            ["运维", "3", "无CI/CD、无自动化部署、无文档"],
        ],
        [1500, 1500, 5306],
    )

    doc.heading("19.2 对标飞书安全红线", 3)
    doc.add_table(
        ["红线项", "当前状态", "差距"],
        [
            ["CORS配置", "未配置", "需添加白名单+CORS中间件"],
            ["请求限流", "未配置", "需添加slowapi限流中间件"],
            ["安全响应头", "未配置", "需添加Helmet等安全头中间件"],
            ["密钥管理", "环境变量明文", "已满足，但需文档化"],
            ["输入校验", "Pydantic已有", "已满足"],
        ],
        [2000, 2500, 3806],
    )

    doc.heading("19.3 对标云雀部署规范", 3)
    doc.add_table(
        ["规范项", "当前状态", "差距"],
        [
            ["Docker镜像优化", "未优化", "需multi-stage构建+最小基础镜像"],
            ["健康检查端点", "已有但不完善", "需补充组件状态检查"],
            ["环境变量文档", "部分缺失", "需完善.env.example"],
            ["优雅关闭", "未实现", "需graceful shutdown处理"],
        ],
        [2000, 2500, 3806],
    )

    doc.heading("19.4 对标阿里云可观测性", 3)
    doc.add_table(
        ["规范项", "当前状态", "差距"],
        [
            ["结构化日志", "无", "需接入structlog/json日志"],
            ["指标采集", "无", "需接入Prometheus metrics"],
            ["告警规则", "无", "需接入AlertManager"],
            ["链路追踪", "无", "需添加request_id中间件"],
        ],
        [2000, 2500, 3806],
    )

    doc.heading("19.5 最小修复路径", 3)
    doc.body_p("优先修复安全基线（P0），其次生产可用性（P1），再补充可观测性（P2）。前端质量与体验打磨放在后续迭代中完成。")

    # ---- 20. 待办清单 ----
    doc.heading("20. 待办清单", 2)

    doc.heading("20.1 P0安全基线（4项）", 3, color_override=COLOR_P0)
    doc.add_table(
        ["序号", "待办项", "工时估算"],
        [
            ["1", "添加CORS白名单中间件", "2h"],
            ["2", "添加slowapi请求限流", "2h"],
            ["3", "添加安全响应头中间件", "2h"],
            ["4", "内核危险API拦截实现", "4h"],
        ],
        [800, 5500, 2006],
    )

    doc.heading("20.2 P1生产可用性（6项）", 3, color_override=COLOR_P1)
    doc.add_table(
        ["序号", "待办项", "工时估算"],
        [
            ["1", "Docker multi-stage构建优化", "4h"],
            ["2", "健康检查端点补充组件状态", "2h"],
            ["3", "环境变量文档完善(.env.example)", "2h"],
            ["4", "优雅关闭(graceful shutdown)", "3h"],
            ["5", "数据库迁移工具实现", "4h"],
            ["6", "日志结构化(structlog+JSON)", "4h"],
        ],
        [800, 5500, 2006],
    )

    doc.heading("20.3 P2可观测性（3项）", 3, color_override=COLOR_P2)
    doc.add_table(
        ["序号", "待办项", "工时估算"],
        [
            ["1", "Prometheus指标接入", "6h"],
            ["2", "链路追踪(request_id中间件)", "3h"],
            ["3", "告警规则配置", "4h"],
        ],
        [800, 5500, 2006],
    )

    doc.heading("20.4 P3前端质量（5项）", 3)
    doc.add_table(
        ["序号", "待办项", "工时估算"],
        [
            ["1", "Playwright E2E测试用例编写", "8h"],
            ["2", "性能优化(懒加载/代码分割/图片压缩)", "6h"],
            ["3", "无障碍可访问性审查", "4h"],
            ["4", "错误边界处理统一", "4h"],
            ["5", "响应式布局细节打磨", "6h"],
        ],
        [800, 5500, 2006],
    )

    doc.heading("20.5 P4体验打磨（5项）", 3)
    doc.add_table(
        ["序号", "待办项", "工时估算"],
        [
            ["1", "编辑器快捷键体系", "4h"],
            ["2", "文章自动保存提示优化", "2h"],
            ["3", "Notebook拖拽排序", "3h"],
            ["4", "搜索结果高亮", "2h"],
            ["5", "深色模式视觉细节调优", "4h"],
        ],
        [800, 5500, 2006],
    )

    doc.heading("20.6 工时估算汇总", 3)
    doc.add_table(
        ["优先级", "项数", "总工时"],
        [
            ["P0", "4", "10h"],
            ["P1", "6", "19h"],
            ["P2", "3", "13h"],
            ["P3", "5", "28h"],
            ["P4", "5", "15h"],
            ["合计", "23", "85h≈11个工作日"],
        ],
        [2000, 2000, 4306],
    )

    # ---- 21. 风险与对策 ----
    doc.heading("21. 风险与对策", 2)
    doc.add_table(
        ["风险", "概率", "影响", "对策"],
        [
            ["LLM API不稳定/超时", "高", "高", "Mock模式降级+重试+超时提示"],
            ["内核崩溃影响服务", "中", "高", "自动重启+状态监控+异步执行"],
            ["SQLite性能瓶颈", "低", "中", "可平滑迁移至PG，读操作不受影响"],
            ["前端包体积过大", "中", "中", "按需加载CodeMirror+代码分割+懒加载"],
            ["密钥泄露", "低", "高", "环境变量管理+不落前端+定期审计"],
            ["单用户单点故障", "低", "中", "Docker重启策略+数据备份+健康检查"],
        ],
        [2000, 1000, 1000, 4306],
    )


# ==================== OOXML 包构建 ====================

def build_content_types_xml():
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' \
           '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' \
           '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' \
           '<Default Extension="xml" ContentType="application/xml"/>' \
           '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>' \
           '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>' \
           '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>' \
           '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>' \
           '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>' \
           '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>' \
           '</Types>'


def build_rels_xml():
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' \
           '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' \
           '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>' \
           '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>' \
           '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>' \
           '</Relationships>'


def build_word_rels_xml():
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' \
           '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' \
           '<Relationship Id="rIdHeader" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>' \
           '<Relationship Id="rIdFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>' \
           '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>' \
           '</Relationships>'


def build_core_xml():
    now = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' \
           '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" ' \
           'xmlns:dc="http://purl.org/dc/elements/1.1/" ' \
           'xmlns:dcterms="http://purl.org/dc/terms/" ' \
           'xmlns:dcmitype="http://purl.org/dc/dcmitype/" ' \
           'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">' \
           f'<dc:title>LLM Notebook PRD &amp; SDD</dc:title>' \
           f'<dc:creator>LLM Notebook Team</dc:creator>' \
           f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>' \
           f'<dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified>' \
           '<cp:revision>1</cp:revision>' \
           '</cp:coreProperties>'


def build_app_xml():
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' \
           '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" ' \
           'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">' \
           '<Application>Python Standard Library OOXML Generator</Application>' \
           '<AppVersion>1.0</AppVersion>' \
           '<DocSecurity>0</DocSecurity>' \
           '<ScaleCrop>false</ScaleCrop>' \
           '<Manager></Manager>' \
           '<Company></Company>' \
           '<LinksUpToDate>false</LinksUpToDate>' \
           '<SharedDoc>false</SharedDoc>' \
           '<HyperlinksChanged>false</HyperlinksChanged>' \
           '</Properties>'


def generate_docx(output_path):
    """生成 .docx 文件"""
    doc = DocBuilder()
    build_content(doc)

    # Collect all XML parts
    document_xml = doc.build_document_xml()
    styles_xml = doc.build_styles_xml()
    header_xml = doc.build_header_xml()
    footer_xml = doc.build_footer_xml()
    content_types_xml = build_content_types_xml()
    rels_xml = build_rels_xml()
    word_rels_xml = build_word_rels_xml()
    core_xml = build_core_xml()
    app_xml = build_app_xml()

    # Write the ZIP archive (.docx)
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("word/_rels/document.xml.rels", word_rels_xml)
        zf.writestr("word/document.xml", document_xml)
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/header1.xml", header_xml)
        zf.writestr("word/footer1.xml", footer_xml)
        zf.writestr("docProps/core.xml", core_xml)
        zf.writestr("docProps/app.xml", app_xml)

    file_size = os.path.getsize(output_path)
    print(f"Document generated: {output_path}")
    print(f"Size: {file_size / 1024:.1f} KB")


# ==================== 主函数 ====================

if __name__ == "__main__":
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(script_dir, "project-document.docx")
    generate_docx(output_file)

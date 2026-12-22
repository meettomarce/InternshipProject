"""
Zero-dependency CSV and native XLSX export utilities for BEL QMS (Offline Edition).
Uses only Python standard library (csv, io, zipfile, xml.sax.saxutils).
"""

import csv
import io
import zipfile
from xml.sax.saxutils import escape as xml_escape

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _safe_csv_value(value) -> str:
    if value is None:
        return ""
    s = str(value)
    if s and s[0] in FORMULA_PREFIXES:
        # Neutralize spreadsheet formula injection
        return "'" + s
    return s


def build_csv_bytes(headers: list[str], rows: list[list]) -> bytes:
    """Return UTF-8 with BOM CSV bytes suitable for Excel & LibreOffice."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_safe_csv_value(v) for v in row])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def _col_letter(idx_zero_based: int) -> str:
    letters = []
    n = idx_zero_based + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def _xml_clean(value: str) -> str:
    """Remove control characters illegal in XML 1.0."""
    return "".join(
        ch for ch in value
        if ch in ("\t", "\n", "\r") or (0x20 <= ord(ch) <= 0xD7FF) or (0xE000 <= ord(ch) <= 0xFFFD)
    )


def _sheet_name_safe(name: str) -> str:
    invalid = set('[]:*?/\\')
    cleaned = "".join("_" if c in invalid else c for c in name).strip()
    return (cleaned or "Sheet")[:31]


def build_xlsx_bytes(sheets: list[tuple[str, list[str], list[list]]]) -> bytes:
    """
    Build a valid Office Open XML (.xlsx) workbook with zero external dependencies.
    `sheets`: list of (sheet_name, headers, rows) tuples.
    """
    mem = io.BytesIO()
    with zipfile.ZipFile(mem, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        # Content Types
        sheet_overrides = "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            f'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, len(sheets) + 1)
        )
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            f"{sheet_overrides}"
            "</Types>"
        )
        zf.writestr("[Content_Types].xml", content_types)

        # Root relationships
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/>'
            "</Relationships>",
        )

        # Workbook XML
        sheet_entries = "".join(
            f'<sheet name="{xml_escape(_sheet_name_safe(name))}" sheetId="{i}" r:id="rId{i}"/>'
            for i, (name, _, _) in enumerate(sheets, start=1)
        )
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{sheet_entries}</sheets>"
            "</workbook>",
        )

        # Workbook relationships
        wb_rels = "".join(
            f'<Relationship Id="rId{i}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(sheets) + 1)
        )
        styles_rid = len(sheets) + 1
        wb_rels += (
            f'<Relationship Id="rId{styles_rid}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
            'Target="styles.xml"/>'
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{wb_rels}</Relationships>",
        )

        # Minimal clean corporate styles (style 0: normal, style 1: navy bold header, style 2: zebra row)
        styles_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2">'
            '<font><sz val="10"/><color rgb="FF0F172A"/><name val="Calibri"/></font>'
            '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
            '</fonts>'
            '<fills count="4">'
            '<fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF0F2A4A"/></patternFill></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FFF1F5F9"/></patternFill></fill>'
            '</fills>'
            '<borders count="2">'
            '<border><left/><right/><top/><bottom/><diagonal/></border>'
            '<border>'
            '<left style="thin"><color rgb="FFCBD5E1"/></left>'
            '<right style="thin"><color rgb="FFCBD5E1"/></right>'
            '<top style="thin"><color rgb="FFCBD5E1"/></top>'
            '<bottom style="thin"><color rgb="FFCBD5E1"/></bottom>'
            '<diagonal/>'
            '</border>'
            '</borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="3">'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1"/>'
            '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
            '<alignment horizontal="left" vertical="center" wrapText="1"/>'
            '</xf>'
            '<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1"/>'
            '</cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
            '</styleSheet>'
        )
        zf.writestr("xl/styles.xml", styles_xml)

        # Worksheets
        for sheet_idx, (_, headers, rows) in enumerate(sheets, start=1):
            col_widths = [max(10, min(48, len(str(h)) + 4)) for h in headers]
            for r in rows[:250]:
                for ci, val in enumerate(r):
                    if ci < len(col_widths) and val is not None:
                        col_widths[ci] = max(col_widths[ci], min(48, len(str(val)) + 3))

            cols_xml = "".join(
                f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
                for i, w in enumerate(col_widths, start=1)
            )

            row_parts = []
            # Header row
            hdr_cells = []
            for ci, h in enumerate(headers):
                ref = f"{_col_letter(ci)}1"
                txt = xml_escape(_xml_clean(str(h)))
                hdr_cells.append(f'<c r="{ref}" s="1" t="inlineStr"><is><t>{txt}</t></is></c>')
            row_parts.append(f'<row r="1" ht="22" customHeight="1">{"".join(hdr_cells)}</row>')

            # Data rows
            for ri, r in enumerate(rows, start=2):
                style_id = "2" if ri % 2 == 1 else "0"
                cells = []
                for ci, val in enumerate(r):
                    ref = f"{_col_letter(ci)}{ri}"
                    if val is None or val == "":
                        cells.append(f'<c r="{ref}" s="{style_id}"/>')
                    elif isinstance(val, (int, float)) and not isinstance(val, bool):
                        cells.append(f'<c r="{ref}" s="{style_id}"><v>{val}</v></c>')
                    else:
                        safe_txt = _safe_csv_value(val)
                        txt = xml_escape(_xml_clean(safe_txt))
                        cells.append(
                            f'<c r="{ref}" s="{style_id}" t="inlineStr"><is><t xml:space="preserve">{txt}</t></is></c>'
                        )
                row_parts.append(f'<row r="{ri}">{"".join(cells)}</row>')

            last_col = _col_letter(max(0, len(headers) - 1))
            last_row = max(1, len(rows) + 1)
            ws_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f'<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
                f"<cols>{cols_xml}</cols>"
                f"<sheetData>{''.join(row_parts)}</sheetData>"
                f'<autoFilter ref="A1:{last_col}{last_row}"/>'
                "</worksheet>"
            )
            zf.writestr(f"xl/worksheets/sheet{sheet_idx}.xml", ws_xml)

    return mem.getvalue()

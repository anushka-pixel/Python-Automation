# report.py
# Generates a formatted Excel report with 4 sheets:
#   Sheet 1 - Domestic Summary
#   Sheet 2 - International Summary
#   Sheet 3 - Fleet Consistency
#   Sheet 4 - Test Results (PASS / FAIL / MISSING / OUT OF SCOPE)

import pandas as pd
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.utils import get_column_letter


def _format_sheet(ws, total_rows):
    """Apply header formatting, alternating row colours, and auto column widths."""
    BLUE_HEADER  = PatternFill("solid", fgColor="1F3864")
    YELLOW_TOTAL = PatternFill("solid", fgColor="FFD966")
    WHITE_ROW    = PatternFill("solid", fgColor="FFFFFF")
    LIGHT_ROW    = PatternFill("solid", fgColor="F2F2F2")
    GREEN_PASS   = PatternFill("solid", fgColor="C6EFCE")
    RED_FAIL     = PatternFill("solid", fgColor="FFC7CE")
    GREY_SCOPE   = PatternFill("solid", fgColor="DDDDDD")

    # Header row
    for cell in ws[1]:
        cell.fill = BLUE_HEADER
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center")

    # Data rows
    for i, row in enumerate(ws.iter_rows(min_row=2, max_row=ws.max_row), start=1):
        is_total = i == total_rows
        for cell in row:
            if is_total:
                cell.fill = YELLOW_TOTAL
                cell.font = Font(bold=True)
            else:
                # Colour-code Test Result column if present
                if cell.column == ws.max_column and cell.value in ("PASS", "FAIL", "OUT OF SCOPE", "MISSING"):
                    if cell.value == "PASS":
                        cell.fill = GREEN_PASS
                    elif cell.value == "FAIL":
                        cell.fill = RED_FAIL
                    elif cell.value == "OUT OF SCOPE":
                        cell.fill = GREY_SCOPE
                else:
                    cell.fill = WHITE_ROW if i % 2 == 0 else LIGHT_ROW
            cell.alignment = Alignment(horizontal="center")

    # Auto column widths
    for col in ws.columns:
        max_len = max((len(str(cell.value)) if cell.value else 0) for cell in col)
        ws.column_dimensions[get_column_letter(col[0].column)].width = max_len + 6


def export_report(domestic_summary, international_summary, consistency_issues, test_results, from_date, to_date):
    """Export all validation results to a formatted Excel file."""
    filename = f"FSC_Validation_{from_date}_to_{to_date}.xlsx"

    with pd.ExcelWriter(filename, engine="openpyxl") as writer:

        # Sheet 1: Domestic Summary
        domestic_summary.to_excel(writer, sheet_name="Domestic", index=False)

        # Sheet 2: International Summary
        international_summary.to_excel(writer, sheet_name="International", index=False)

        # Sheet 3: Fleet Consistency
        if consistency_issues.empty:
            pd.DataFrame({"Result": ["All flights have consistent fleet types ✅"]}) \
                .to_excel(writer, sheet_name="Fleet Consistency", index=False)
        else:
            consistency_issues.to_excel(writer, sheet_name="Fleet Consistency", index=False)

        # Sheet 4: Test Results
        test_results.to_excel(writer, sheet_name="Test Results", index=False)

        # Format all sheets
        _format_sheet(writer.sheets["Domestic"],          len(domestic_summary))
        _format_sheet(writer.sheets["International"],     len(international_summary))
        _format_sheet(writer.sheets["Fleet Consistency"],
                      len(consistency_issues) if not consistency_issues.empty else 1)
        _format_sheet(writer.sheets["Test Results"],      len(test_results))

    print(f"\nReport saved → {filename}")
"""Excel dashboard: the spike rules and the drill-down are live formulas."""
from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Font, PatternFill

BOLD = Font(bold=True)
RED = PatternFill("solid", fgColor="F4CCCC")


def header(ws, titles, widths):
    ws.append(titles)
    for i, width in enumerate(widths):
        ws.column_dimensions[chr(65 + i)].width = width
        ws.cell(ws.max_row, i + 1).font = BOLD


def build_dashboard(weekly, lines, spikes, path, rules):
    wb = Workbook()
    settings = wb.active
    settings.title = "Rules"
    header(settings, ["Rule (edit the values)", "Value"], [34, 12])
    for name, value in zip(["Minimum lines in week", "Minimum earlier lines",
                            "Minimum rise in rate", "Minimum z-score"], rules):
        settings.append([name, value])
    settings["B4"].number_format = "0%"

    w = wb.create_sheet("Weekly")
    header(w, ["Country", "Week start", "Lines", "Cancelled", "Earlier lines",
               "Earlier cancelled", "Rate", "Baseline", "z", "Spike?"], [22, 13] + [16] * 8)
    for n, r in enumerate(weekly.itertuples(), start=2):
        history = r.prior_lines == r.prior_lines  # False for a country's first week
        w.append([r.country, r.week_start, r.order_lines, r.cancelled_lines,
                  r.prior_lines if history else 0, r.prior_cancelled if history else 0,
                  f"=D{n}/C{n}",
                  f'=IF(E{n}>0,F{n}/E{n},"")',
                  f'=IFERROR((G{n}-H{n})/SQRT((D{n}+F{n})/(C{n}+E{n})*(1-(D{n}+F{n})/(C{n}+E{n}))*(1/C{n}+1/E{n})),"")',
                  f'=IF(AND(ISNUMBER(I{n}),C{n}>=Rules!$B$2,E{n}>=Rules!$B$3),'
                  f'IF(AND(G{n}-H{n}>=Rules!$B$4,I{n}>Rules!$B$5),"YES",""),"")'])
        for col in "GH":
            w[f"{col}{n}"].number_format = "0.0%"
        w[f"I{n}"].number_format = "0.0"
    w.freeze_panes = "C2"
    w.auto_filter.ref = w.dimensions
    w.conditional_formatting.add(f"A2:J{w.max_row}", FormulaRule(formula=['$J2="YES"'], fill=RED))

    data = wb.create_sheet("Spike lines")
    header(data, ["Country", "Invoice", "Product code", "Quantity", "Price (GBP)",
                  "Value (GBP)", "Customer ID"], [16, 12, 14, 10, 12, 13, 13])
    for n, r in enumerate(lines.itertuples(), start=2):
        customer = int(r.customer_id) if r.customer_id == r.customer_id else "unknown"
        data.append([r.country, r.invoice, r.stock_code, r.quantity, r.price,
                     f"=-D{n}*E{n}", customer])
    last = data.max_row

    drill = wb.create_sheet("Drill-down", 1)
    header(drill, ["Country", "Customer ID", "Cancelled lines", "Share of the week", "Value (GBP)"],
           [16, 16, 18, 20, 16])
    countries = f"'Spike lines'!$A$2:$A${last}"
    customers = f"'Spike lines'!$G$2:$G${last}"
    values = f"'Spike lines'!$F$2:$F${last}"
    for s in spikes:
        group = lines[lines.country == s["country"]]
        for customer in group.customer_id.value_counts().index:
            n = drill.max_row + 1
            drill.append([s["country"], int(customer),
                          f"=COUNTIFS({countries},A{n},{customers},B{n})",
                          f"=C{n}/COUNTIFS({countries},A{n})",
                          f"=SUMIFS({values},{countries},A{n},{customers},B{n})"])
            drill[f"D{n}"].number_format = "0%"
            drill[f"E{n}"].number_format = "#,##0.00"
    wb.save(path)

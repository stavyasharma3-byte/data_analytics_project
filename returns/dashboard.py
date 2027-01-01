"""Excel dashboard. Every figure on it is an Excel formula over the Data sheet."""
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

BOLD = Font(name="Arial", bold=True)
TITLE = Font(name="Arial", bold=True, size=14)
INPUT = Font(name="Arial", color="0000FF")
HEAD = PatternFill("solid", fgColor="D9E1F2")
YELLOW = PatternFill("solid", fgColor="FFFF00")
RED = PatternFill("solid", fgColor="F4B6B6")


def header(ws, row, names):
    for col, name in enumerate(names, 1):
        c = ws.cell(row, col, name)
        c.font, c.fill = BOLD, HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center")


def build_dashboard(df, summary, path, recent_days, min_orders, min_rise, z, reasons):
    wb = Workbook()
    dash = wb.active
    dash.title = "Dashboard"
    drill = wb.create_sheet("Drilldown")
    daily = wb.create_sheet("Daily")
    data = wb.create_sheet("Data")

    # Data sheet
    cols = ["order_id", "order_date", "brand", "business_type", "style", "city",
            "customer_type", "payment_mode", "warehouse", "returned", "reason"]
    data.append(cols)
    for row in df[cols].itertuples(index=False):
        values = list(row)
        values[1] = values[1].date()
        data.append(values)
    for cell in data["B"][1:]:
        cell.number_format = "dd-mmm-yy"
    last = len(df) + 1
    rng = {name: f"Data!${chr(65 + i)}$2:${chr(65 + i)}${last}" for i, name in enumerate(cols)}

    # Dashboard: settings
    dash["A1"] = "Returns spike dashboard (synthetic data)"
    dash["A1"].font = TITLE
    settings = [("Latest date", f"=MAX({rng['order_date']})", "dd-mmm-yy"),
                ("Recent window (days)", recent_days, "0"),
                ("Minimum recent orders", min_orders, "0"),
                ("Minimum rise (points)", min_rise, "0%"),
                ("Z threshold", z, "0.0"),
                ("Recent window starts", "=B3-B4+1", "dd-mmm-yy")]
    for i, (label, value, fmt) in enumerate(settings, 3):
        dash.cell(i, 1, label)
        c = dash.cell(i, 2, value)
        c.number_format = fmt
        if 4 <= i <= 7:
            c.font, c.fill = INPUT, YELLOW
    dash["C4"] = "Yellow cells are assumptions you can change."

    header(dash, 10, ["Brand", "Business type", "Baseline orders", "Baseline returns",
                      "Recent orders", "Recent returns", "Baseline rate", "Recent rate",
                      "Change", "Z score", "Flag"])
    groups = summary[["brand", "business_type"]].sort_values(["brand", "business_type"])
    for r, (brand, bt) in enumerate(groups.itertuples(index=False), 11):
        both = f"{rng['brand']},A{r},{rng['business_type']},B{r}"
        before = f'{both},{rng["order_date"]},"<"&$B$8'
        after = f'{both},{rng["order_date"]},">="&$B$8'
        row = [brand, bt,
               f"=COUNTIFS({before})",
               f"=COUNTIFS({before},{rng['returned']},1)",
               f"=COUNTIFS({after})",
               f"=COUNTIFS({after},{rng['returned']},1)",
               f"=IFERROR(D{r}/C{r},0)",
               f"=IFERROR(F{r}/E{r},0)",
               f"=H{r}-G{r}",
               f"=IFERROR(I{r}/SQRT(G{r}*(1-G{r})/E{r}),0)",
               f'=IF(AND(E{r}>=$B$5,I{r}>=$B$6,J{r}>$B$7),"SPIKE","OK")']
        for col, value in enumerate(row, 1):
            dash.cell(r, col, value)
        for col in (7, 8, 9):
            dash.cell(r, col).number_format = "0.0%"
        dash.cell(r, 10).number_format = "0.0"
    end = 10 + len(groups)
    dash.conditional_formatting.add(
        f"A11:K{end}", FormulaRule(formula=['$K11="SPIKE"'], fill=RED))

    # Drilldown for one chosen brand and business type
    top = summary.iloc[0]
    drill["A1"], drill["A1"].font = "Drilldown", TITLE
    drill["A2"], drill["A3"] = "Brand", "Business type"
    drill["B2"], drill["B3"] = top.brand, top.business_type
    for ref in ("B2", "B3"):
        drill[ref].font, drill[ref].fill = INPUT, YELLOW
    for ref, options in (("B2", sorted(df.brand.unique())),
                         ("B3", sorted(df.business_type.unique()))):
        dv = DataValidation(type="list", formula1=f'"{",".join(options)}"')
        drill.add_data_validation(dv)
        dv.add(ref)
    base = (f"{rng['brand']},$B$2,{rng['business_type']},$B$3,"
            f'{rng["order_date"]},"<"&Dashboard!$B$8')
    now = (f"{rng['brand']},$B$2,{rng['business_type']},$B$3,"
           f'{rng["order_date"]},">="&Dashboard!$B$8')

    r = 5
    header(drill, r, ["Return reason", "Baseline share of returns",
                      "Recent share of returns", "Change"])
    for reason in reasons:
        r += 1
        drill.cell(r, 1, reason)
        drill.cell(r, 2, f"=IFERROR(COUNTIFS({base},{rng['reason']},A{r})"
                         f"/COUNTIFS({base},{rng['returned']},1),0)")
        drill.cell(r, 3, f"=IFERROR(COUNTIFS({now},{rng['reason']},A{r})"
                         f"/COUNTIFS({now},{rng['returned']},1),0)")
        drill.cell(r, 4, f"=C{r}-B{r}")
        for col in (2, 3, 4):
            drill.cell(r, col).number_format = "0.0%"

    for dim in ["style", "city", "customer_type", "payment_mode", "warehouse"]:
        r += 2
        header(drill, r, [dim.replace("_", " ").title(), "Baseline return rate",
                          "Recent return rate", "Change", "Recent orders"])
        first = r + 1
        for value in sorted(df[dim].unique()):
            r += 1
            drill.cell(r, 1, value)
            for col, crit in ((2, base), (3, now)):
                drill.cell(r, col, f"=IFERROR(COUNTIFS({crit},{rng[dim]},A{r},{rng['returned']},1)"
                                   f"/COUNTIFS({crit},{rng[dim]},A{r}),0)")
            drill.cell(r, 4, f"=C{r}-B{r}")
            drill.cell(r, 5, f"=COUNTIFS({now},{rng[dim]},A{r})")
            for col in (2, 3, 4):
                drill.cell(r, col).number_format = "0.0%"
        drill.conditional_formatting.add(
            f"A{first}:E{r}", FormulaRule(formula=[f"$D{first}=MAX($D${first}:$D${r})"], fill=RED))

    # Daily trend for the chosen brand and business type
    header(daily, 1, ["Date", "Orders", "Returns", "Return rate"])
    both = f"{rng['brand']},Drilldown!$B$2,{rng['business_type']},Drilldown!$B$3"
    for r, day in enumerate(sorted(df.order_date.unique()), 2):
        daily.cell(r, 1, day.date()).number_format = "dd-mmm"
        daily.cell(r, 2, f"=COUNTIFS({both},{rng['order_date']},A{r})")
        daily.cell(r, 3, f"=COUNTIFS({both},{rng['order_date']},A{r},{rng['returned']},1)")
        daily.cell(r, 4, f"=IFERROR(C{r}/B{r},0)").number_format = "0%"
    chart = LineChart()
    chart.title = "Daily return rate (brand chosen on Drilldown)"
    chart.add_data(Reference(daily, min_col=4, min_row=1, max_row=r), titles_from_data=True)
    chart.set_categories(Reference(daily, min_col=1, min_row=2, max_row=r))
    chart.width, chart.height = 22, 9
    chart.legend = None
    chart.series[0].smooth = False
    chart.roundedCorners = False
    chart.title.overlay = False
    chart.x_axis.delete = chart.y_axis.delete = False
    chart.x_axis.number_format = "dd-mmm"
    chart.y_axis.number_format = "0%"
    daily.add_chart(chart, "F2")

    for ws, widths in ((dash, [24, 16] + [13] * 9), (drill, [18, 22, 22, 12, 14]),
                       (daily, [12, 10, 10, 12]), (data, [10, 12] + [14] * 9)):
        for i, width in enumerate(widths):
            ws.column_dimensions[chr(65 + i)].width = width
        for row in ws.iter_rows():
            for c in row:
                if c.font.name != "Arial":
                    c.font = Font(name="Arial")
    data.freeze_panes = "A2"
    wb.save(path)

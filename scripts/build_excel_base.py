import argparse
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

from db import PROJECT_ROOT, connect

PERIOD_START = "2017-01-01"
PERIOD_END = "2018-08-01"

FONT = "Arial"
INK = "191919"
INK_2 = "666666"
BLUE = "257DE0"
ORANGE = "F47230"
INPUT_FILL = PatternFill("solid", fgColor="FFF4CC")
HEADER_FILL = PatternFill("solid", fgColor="E8F1FC")
THIN = Side(style="thin", color="C2C2C2")

CURRENCY = '"R$ "#,##0'
CURRENCY_2 = '"R$ "#,##0.00'
PERCENT = "0.0%"
SCORE = "0.00"
INTEGER = "#,##0"

ORDERS_SQL = f"""
with items as (
    select
        f.order_id,
        f.order_item_id,
        f.price,
        f.freight_value,
        f.is_delivered,
        f.delivered_late,
        f.delivery_days,
        f.review_score,
        f.has_review,
        f.is_low_review,
        d.year_month,
        d.year,
        p.category,
        c.state as customer_state,
        s.seller_label,
        row_number() over (partition by f.order_id order by f.price desc, f.order_item_id) as item_rank
    from mart.fct_order_items f
    join mart.dim_date d on d.date_key = f.purchase_date_key
    join mart.dim_product p on p.product_key = f.product_key
    join mart.dim_customer c on c.customer_key = f.customer_key
    join mart.dim_seller s on s.seller_key = f.seller_key
    where d.month_start between date '{PERIOD_START}' and date '{PERIOD_END}'
)
select
    max(year_month) as year_month,
    max(year) as year,
    max(category) filter (where item_rank = 1) as category,
    max(customer_state) as customer_state,
    max(seller_label) filter (where item_rank = 1) as seller,
    count(*) as items,
    sum(price) as revenue,
    sum(freight_value) as freight,
    max(is_delivered) as delivered,
    case when max(is_delivered) = 1 then max(delivered_late) end as late,
    case when max(is_delivered) = 1 then max(delivery_days) end as delivery_days,
    max(review_score) as review_score,
    case when max(has_review) = 1 then max(is_low_review) end as low_review
from items
group by order_id
order by year_month, category, customer_state, seller
"""

SELLERS_SQL = f"""
with seller_orders as (
    select
        f.seller_key,
        f.order_id,
        sum(f.price) as revenue,
        count(*) as items,
        max(f.is_delivered) as delivered,
        max(f.delivered_late) as late,
        max(f.review_score) as review_score,
        max(f.has_review) as has_review,
        max(f.is_low_review) as low_review
    from mart.fct_order_items f
    join mart.dim_date d on d.date_key = f.purchase_date_key
    where d.month_start between date '{PERIOD_START}' and date '{PERIOD_END}'
    group by f.seller_key, f.order_id
),
seller_categories as (
    select
        f.seller_key,
        p.category,
        row_number() over (partition by f.seller_key order by sum(f.price) desc, p.category) as category_rank
    from mart.fct_order_items f
    join mart.dim_date d on d.date_key = f.purchase_date_key
    join mart.dim_product p on p.product_key = f.product_key
    where d.month_start between date '{PERIOD_START}' and date '{PERIOD_END}'
    group by f.seller_key, p.category
)
select
    s.seller_label as seller,
    s.seller_id,
    s.city,
    s.state,
    sc.category as main_category,
    sum(so.revenue) as revenue,
    count(*) as orders,
    sum(so.items) as items,
    avg(so.late::numeric) filter (where so.delivered = 1) as late_rate,
    avg(so.review_score::numeric) as average_review_score,
    avg(so.low_review::numeric) filter (where so.has_review = 1) as low_review_share
from seller_orders so
join mart.dim_seller s on s.seller_key = so.seller_key
join seller_categories sc on sc.seller_key = so.seller_key and sc.category_rank = 1
group by s.seller_label, s.seller_id, s.city, s.state, sc.category
"""


def font(size=10, bold=False, color=INK, italic=False):
    return Font(name=FONT, size=size, bold=bold, color=color, italic=italic)


def load_data():
    with connect() as conn:
        orders = pd.DataFrame(conn.execute(ORDERS_SQL).fetchall(),
                              columns=["year_month", "year", "category", "customer_state", "seller", "items",
                                       "revenue", "freight", "delivered", "late", "delivery_days", "review_score",
                                       "low_review"])
        sellers = pd.DataFrame(conn.execute(SELLERS_SQL).fetchall(),
                               columns=["seller", "seller_id", "city", "state", "main_category", "revenue", "orders",
                                        "items", "late_rate", "average_review_score", "low_review_share"])
    for column in ["revenue", "freight"]:
        orders[column] = orders[column].astype(float)
    for column in ["revenue", "late_rate", "average_review_score", "low_review_share"]:
        sellers[column] = sellers[column].astype(float)
    sellers["city"] = sellers["city"].fillna("").str.title()
    sellers["average_order_value"] = sellers["revenue"] / sellers["orders"]
    sellers = sellers.sort_values(["revenue", "seller"], ascending=[False, True]).reset_index(drop=True)
    sellers["revenue_rank"] = sellers["revenue"].rank(method="min", ascending=False).astype(int)
    if sellers["seller"].duplicated().any():
        raise SystemExit("Seller labels are not unique")
    return orders, sellers


def category_summary(orders):
    grouped = orders.groupby("category")
    summary = pd.DataFrame({
        "revenue": grouped["revenue"].sum(),
        "orders": grouped.size(),
        "late_rate": grouped["late"].mean(),
        "average_review_score": grouped["review_score"].mean(),
        "low_review_share": grouped["low_review"].mean(),
    }).reset_index()
    summary["average_order_value"] = summary["revenue"] / summary["orders"]
    summary = summary.sort_values("revenue", ascending=False).reset_index(drop=True)
    summary["revenue_rank"] = range(1, len(summary) + 1)
    return summary


def clean(value):
    if value is None or (isinstance(value, float) and pd.isna(value)) or value is pd.NA:
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def write_table(ws, name, columns, rows, formats, widths, style="TableStyleMedium2"):
    rows = list(rows)
    for index, header in enumerate(columns, start=1):
        cell = ws.cell(row=1, column=index, value=header)
        cell.font = font(bold=True, color="FFFFFF")
    for row_index, row in enumerate(rows, start=2):
        for col_index, value in enumerate(row, start=1):
            cell = ws.cell(row=row_index, column=col_index, value=clean(value))
            number_format = formats.get(columns[col_index - 1])
            if number_format:
                cell.number_format = number_format
    last = get_column_letter(len(columns))
    table = Table(displayName=name, ref=f"A1:{last}{len(rows) + 1}")
    table.tableStyleInfo = TableStyleInfo(name=style, showRowStripes=True)
    ws.add_table(table)
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width
    ws.freeze_panes = "A2"
    return len(rows) + 1


def build_data_sheet(wb, orders):
    ws = wb.create_sheet("Data")
    columns = ["Year Month", "Year", "Category", "Customer State", "Seller", "Items", "Revenue", "Freight",
               "Delivered", "Late", "Delivery Days", "Review Score", "Low Review"]
    formats = {"Revenue": "#,##0.00", "Freight": "#,##0.00"}
    rows = orders[["year_month", "year", "category", "customer_state", "seller", "items", "revenue", "freight",
                   "delivered", "late", "delivery_days", "review_score", "low_review"]].itertuples(index=False)
    write_table(ws, "tblOrders", columns, rows, formats, [12, 8, 30, 15, 17, 8, 12, 10, 10, 8, 13, 13, 12])


def build_sellers_sheet(wb, sellers):
    ws = wb.create_sheet("Sellers")
    columns = ["Seller", "Seller ID", "City", "State", "Main Category", "Revenue", "Orders", "Items",
               "Average Order Value", "Late Delivery Rate", "Average Review Score", "Low Review Share",
               "Revenue Rank"]
    formats = {"Revenue": CURRENCY, "Orders": INTEGER, "Items": INTEGER, "Average Order Value": CURRENCY_2,
               "Late Delivery Rate": PERCENT, "Average Review Score": SCORE, "Low Review Share": PERCENT}
    rows = sellers[["seller", "seller_id", "city", "state", "main_category", "revenue", "orders", "items",
                    "average_order_value", "late_rate", "average_review_score", "low_review_share",
                    "revenue_rank"]].itertuples(index=False)
    return write_table(ws, "tblSellers", columns, rows, formats, [17, 36, 22, 8, 28, 14, 10, 9, 21, 19, 22, 19, 15])


def build_categories_sheet(wb, categories):
    ws = wb.create_sheet("Categories")
    columns = ["Category", "Revenue", "Orders", "Average Order Value", "Late Delivery Rate", "Average Review Score",
               "Low Review Share", "Revenue Rank", "Revenue In Selection"]
    formats = {"Revenue": CURRENCY, "Orders": INTEGER, "Average Order Value": CURRENCY_2,
               "Late Delivery Rate": PERCENT, "Average Review Score": SCORE, "Low Review Share": PERCENT,
               "Revenue In Selection": CURRENCY}
    selection = ("=SUMIFS(tblOrders[Revenue],tblOrders[Category],tblCategories[[#This Row],[Category]],"
                 "tblOrders[Year],selYear,tblOrders[Customer State],selState)")
    rows = [list(row) + [selection] for row in categories[
        ["category", "revenue", "orders", "average_order_value", "late_rate", "average_review_score",
         "low_review_share", "revenue_rank"]].itertuples(index=False)]
    return write_table(ws, "tblCategories", columns, rows, formats, [30, 15, 10, 21, 19, 22, 19, 15, 23])


def build_lists_sheet(wb, orders):
    ws = wb.create_sheet("Lists")
    years = ["All"] + sorted(orders["year"].unique().tolist())
    states = ["All"] + sorted(orders["customer_state"].unique().tolist())
    for index, value in enumerate(years, start=1):
        ws.cell(row=index, column=1, value=clean(value))
    for index, value in enumerate(states, start=1):
        ws.cell(row=index, column=2, value=value)
    ws["D1"] = "Year criterion"
    ws["D2"] = '=IF(Summary!$C$4="All","<>",Summary!$C$4)'
    ws["E1"] = "State criterion"
    ws["E2"] = '=IF(Summary!$C$5="All","<>",Summary!$C$5)'
    wb.defined_names["selYear"] = DefinedName("selYear", attr_text="Lists!$D$2")
    wb.defined_names["selState"] = DefinedName("selState", attr_text="Lists!$E$2")
    ws.sheet_state = "hidden"
    return len(years), len(states)


def criteria(column):
    return f"tblOrders[{column}]"


def build_summary_sheet(wb, months, year_count, state_count):
    ws = wb["Summary"]
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 2
    ws.column_dimensions["B"].width = 34
    for column in "CDEFGH":
        ws.column_dimensions[column].width = 17
    ws.column_dimensions["I"].width = 3

    ws["B1"] = "Olist marketplace: manager report"
    ws["B1"].font = font(16, bold=True)
    ws["B2"] = ("Orders placed Jan 2017 - Aug 2018 (complete months). Pick a year and a customer state in the "
                "yellow cells; the Pivot report sheet has its own slicers.")
    ws["B2"].font = font(10, color=INK_2)

    for row, label, list_rows, column in [(4, "Year", year_count, "A"), (5, "Customer state", state_count, "B")]:
        ws.cell(row=row, column=2, value=label).font = font(bold=True)
        cell = ws.cell(row=row, column=3, value="All")
        cell.fill = INPUT_FILL
        cell.font = font(bold=True)
        cell.border = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
        cell.alignment = Alignment(horizontal="center")
        validation = DataValidation(type="list", formula1=f"=Lists!${column}$1:${column}${list_rows}",
                                    allow_blank=False, showDropDown=False)
        validation.error = "Pick a value from the list."
        validation.errorTitle = "Invalid value"
        ws.add_data_validation(validation)
        validation.add(cell.coordinate)

    filters = f"{criteria('Year')},selYear,{criteria('Customer State')},selState"
    kpis = [
        ("Revenue", f"=SUMIFS({criteria('Revenue')},{filters})", '"R$ "#,##0.00,,"M"'),
        ("Orders", f"=COUNTIFS({filters})", INTEGER),
        ("Average order value", "=IFERROR(C8/D8,\"\")", CURRENCY_2),
        ("Late delivery rate", f"=IFERROR(AVERAGEIFS({criteria('Late')},{filters}),\"\")", PERCENT),
        ("Average review score", f"=IFERROR(AVERAGEIFS({criteria('Review Score')},{filters}),\"\")", SCORE),
        ("Share of 1-2 star reviews", f"=IFERROR(AVERAGEIFS({criteria('Low Review')},{filters}),\"\")", PERCENT),
    ]
    ws["B8"] = "Key figures for the selection"
    ws["B8"].font = font(11, bold=True)
    for index, (label, formula, number_format) in enumerate(kpis):
        label_cell = ws.cell(row=7, column=3 + index, value=label)
        value_cell = ws.cell(row=8, column=3 + index, value=formula)
        value_cell.number_format = number_format
        label_cell.font = font(9, color=INK_2)
        label_cell.alignment = Alignment(wrap_text=True, vertical="bottom", horizontal="right")
        value_cell.font = font(14, bold=True)
    ws.row_dimensions[7].height = 26

    ws["B11"] = "Highlights (XLOOKUP)"
    ws["B11"].font = font(11, bold=True)
    first, last = 17, 16 + len(months)
    highlights = [
        ("Month with the highest revenue",
         f"=IFERROR(_xlfn.XLOOKUP(MAX(C{first}:C{last}),C{first}:C{last},B{first}:B{last}),\"\")"),
        ("Month with the highest late delivery rate",
         f"=IFERROR(_xlfn.XLOOKUP(MAX(F{first}:F{last}),F{first}:F{last},B{first}:B{last}),\"\")"),
        ("Top category by revenue",
         "=IFERROR(_xlfn.XLOOKUP(MAX(tblCategories[Revenue In Selection]),tblCategories[Revenue In Selection],"
         "tblCategories[Category]),\"\")"),
    ]
    for offset, (label, formula) in enumerate(highlights):
        ws.cell(row=12 + offset, column=2, value=label).font = font(10, color=INK_2)
        cell = ws.cell(row=12 + offset, column=3, value=formula)
        cell.font = font(10, bold=True)

    headers = ["Month", "Revenue", "Orders", "Average order value", "Late delivery rate", "Average review score"]
    for index, header in enumerate(headers):
        cell = ws.cell(row=16, column=2 + index, value=header)
        cell.font = font(9, bold=True)
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, horizontal="center" if index else "left", vertical="center")
        cell.border = Border(bottom=THIN)
    ws.row_dimensions[16].height = 28
    for offset, month in enumerate(months):
        row = first + offset
        month_filter = f"{criteria('Year Month')},$B{row},{filters}"
        ws.cell(row=row, column=2, value=month)
        ws.cell(row=row, column=3, value=f"=SUMIFS({criteria('Revenue')},{month_filter})").number_format = CURRENCY
        ws.cell(row=row, column=4, value=f"=COUNTIFS({month_filter})").number_format = INTEGER
        ws.cell(row=row, column=5, value=f"=IFERROR(C{row}/D{row},\"\")").number_format = CURRENCY_2
        ws.cell(row=row, column=6,
                value=f"=IFERROR(AVERAGEIFS({criteria('Late')},{month_filter}),\"\")").number_format = PERCENT
        ws.cell(row=row, column=7,
                value=f"=IFERROR(AVERAGEIFS({criteria('Review Score')},{month_filter}),\"\")").number_format = SCORE
        for column in range(2, 8):
            ws.cell(row=row, column=column).font = font(10)
            ws.cell(row=row, column=column).border = Border(bottom=Side(style="hair", color="E7E7E7"))

    categories = Reference(ws, min_col=2, min_row=first, max_row=last)
    revenue = LineChart()
    revenue.title = "Revenue by month"
    revenue.add_data(Reference(ws, min_col=3, min_row=16, max_row=last), titles_from_data=True)
    revenue.set_categories(categories)
    revenue.legend = None
    revenue.height, revenue.width = 7.5, 17
    revenue.y_axis.number_format = '"R$ "#,##0,"K"'
    revenue.y_axis.majorGridlines.spPr = None
    series = revenue.series[0]
    series.graphicalProperties.line.solidFill = BLUE
    series.graphicalProperties.line.width = 25400
    series.smooth = False
    late = BarChart()
    late.type = "col"
    late.title = "Late delivery rate by month"
    late.add_data(Reference(ws, min_col=6, min_row=16, max_row=last), titles_from_data=True)
    late.set_categories(categories)
    late.legend = None
    late.height, late.width = 7.5, 17
    late.y_axis.number_format = "0%"
    late.gapWidth = 60
    late.series[0].graphicalProperties.solidFill = ORANGE
    late.series[0].graphicalProperties.line.noFill = True
    for chart in (revenue, late):
        chart.roundedCorners = False
        chart.title.overlay = False
        chart.x_axis.delete = False
        chart.y_axis.delete = False
        chart.x_axis.tickLblSkip = 3
    ws.add_chart(revenue, "J3")
    ws.add_chart(late, "J19")


def build_lookup_sheet(wb, seller_rows, category_rows, top_seller, top_category):
    ws = wb.create_sheet("Lookup", 1)
    ws.sheet_view.showGridLines = False
    widths = {"A": 2, "B": 34, "C": 37, "D": 4, "E": 24, "F": 22}
    for column, width in widths.items():
        ws.column_dimensions[column].width = width
    ws["B1"] = "Seller and category lookup"
    ws["B1"].font = font(16, bold=True)
    ws["B2"] = "Type or pick a value in the yellow cells. Every result is an XLOOKUP into the Sellers or Categories table."
    ws["B2"].font = font(10, color=INK_2)

    def input_cell(coordinate, value, source):
        cell = ws[coordinate]
        cell.value = value
        cell.fill = INPUT_FILL
        cell.font = font(bold=True)
        cell.border = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
        if source:
            validation = DataValidation(type="list", formula1=source, allow_blank=False)
            validation.error = "Pick a value from the list."
            validation.errorTitle = "Unknown value"
            ws.add_data_validation(validation)
            validation.add(coordinate)

    def lookup_block(title, title_cell, key_label, key_cell, key_value, source, table, key_column, fields,
                     start_row):
        ws[title_cell] = title
        ws[title_cell].font = font(11, bold=True)
        label_column = chr(ord(key_cell[0]) - 1)
        ws[f"{label_column}{key_cell[1:]}"] = key_label
        ws[f"{label_column}{key_cell[1:]}"].font = font(bold=True)
        input_cell(key_cell, key_value, source)
        for offset, (label, column, number_format) in enumerate(fields):
            row = start_row + offset
            ws[f"{label_column}{row}"] = label
            ws[f"{label_column}{row}"].font = font(10, color=INK_2)
            cell = ws[f"{key_cell[0]}{row}"]
            cell.value = (f"=_xlfn.XLOOKUP(${key_cell[0]}${key_cell[1:]},{table}[{key_column}],"
                          f"{table}[{column}],\"Not found\")")
            cell.font = font(10, bold=True)
            cell.alignment = Alignment(horizontal="right")
            if number_format:
                cell.number_format = number_format

    lookup_block("Seller lookup", "B4", "Seller", "C5", top_seller, f"=Sellers!$A$2:$A${seller_rows}", "tblSellers", "Seller", [
        ("Seller ID", "Seller ID", None),
        ("City", "City", None),
        ("State", "State", None),
        ("Main category", "Main Category", None),
        ("Revenue", "Revenue", CURRENCY),
        ("Orders", "Orders", INTEGER),
        ("Average order value", "Average Order Value", CURRENCY_2),
        ("Late delivery rate", "Late Delivery Rate", PERCENT),
        ("Average review score", "Average Review Score", SCORE),
        ("Share of 1-2 star reviews", "Low Review Share", PERCENT),
        ("Revenue rank", "Revenue Rank", INTEGER),
    ], 7)
    lookup_block("Seller by revenue rank", "E4", "Rank", "F5", 1, None, "tblSellers", "Revenue Rank", [
        ("Seller", "Seller", None),
        ("Main category", "Main Category", None),
        ("Revenue", "Revenue", CURRENCY),
        ("Average review score", "Average Review Score", SCORE),
        ("Late delivery rate", "Late Delivery Rate", PERCENT),
    ], 7)
    lookup_block("Category lookup", "B21", "Category", "C22", top_category, f"=Categories!$A$2:$A${category_rows}", "tblCategories",
                 "Category", [
                     ("Revenue", "Revenue", CURRENCY),
                     ("Orders", "Orders", INTEGER),
                     ("Average order value", "Average Order Value", CURRENCY_2),
                     ("Late delivery rate", "Late Delivery Rate", PERCENT),
                     ("Average review score", "Average Review Score", SCORE),
                     ("Share of 1-2 star reviews", "Low Review Share", PERCENT),
                     ("Revenue rank", "Revenue Rank", INTEGER),
                     ("Revenue in the Summary selection", "Revenue In Selection", CURRENCY),
                 ], 24)


def build_pivot_sheet(wb):
    ws = wb.create_sheet("Pivot report", 1)
    ws.sheet_view.showGridLines = False
    ws["B1"] = "Pivot report"
    ws["B1"].font = font(16, bold=True)
    ws["B2"] = "PivotTables on tblOrders (Data sheet). Use the slicers to filter all three tables by year, category and customer state."
    ws["B2"].font = font(10, color=INK_2)


def build_definitions_sheet(wb):
    ws = wb.create_sheet("Definitions")
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 2
    ws.column_dimensions["B"].width = 30
    ws.column_dimensions["C"].width = 100
    ws["B1"] = "Definitions and notes"
    ws["B1"].font = font(16, bold=True)
    rows = [
        ("Period", "Orders placed from January 2017 to August 2018. Earlier and later months are incomplete."),
        ("Orders", "Orders that were not canceled or unavailable. One row of tblOrders is one order."),
        ("Revenue", "Sum of item prices of the order in Brazilian reais (R$). Freight is not included."),
        ("Category", "Category of the most expensive item in the order, so every order counts once."),
        ("Seller", "Seller of the most expensive item in the order (Data sheet); the Sellers sheet counts every "
                   "order a seller took part in."),
        ("Average order value", "Revenue divided by orders."),
        ("Late delivery rate", "Delivered orders that arrived after the estimated delivery date, divided by "
                               "delivered orders. Late is empty for orders that were not delivered."),
        ("Delivery days", "Days from purchase to delivery to the customer."),
        ("Average review score", "Mean review score (1-5) of orders with a review."),
        ("Share of 1-2 star reviews", "Orders with a 1 or 2 star review divided by orders with a review."),
        ("Source", "Olist Brazilian e-commerce public dataset, modeled in PostgreSQL (schema mart). "
                   "Built by scripts/build_excel_base.py; pivot tables and slicers were added in Excel for the web."),
    ]
    for offset, (term, text) in enumerate(rows):
        row = 3 + offset
        ws.cell(row=row, column=2, value=term).font = font(bold=True)
        cell = ws.cell(row=row, column=3, value=text)
        cell.font = font(10)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(row=row, column=2).alignment = Alignment(vertical="top")


def main():
    parser = argparse.ArgumentParser(description="Build the data, lookup and summary sheets of the Excel report.")
    parser.add_argument("--output", default=str(PROJECT_ROOT / "excel" / "stakeholder_report.xlsx"))
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise SystemExit(f"{output} already exists")
    output.parent.mkdir(parents=True, exist_ok=True)

    orders, sellers = load_data()
    categories = category_summary(orders)
    months = sorted(orders["year_month"].unique().tolist())

    wb = Workbook()
    wb.active.title = "Summary"
    build_data_sheet(wb, orders)
    seller_rows = build_sellers_sheet(wb, sellers)
    category_rows = build_categories_sheet(wb, categories)
    build_definitions_sheet(wb)
    year_count, state_count = build_lists_sheet(wb, orders)
    build_summary_sheet(wb, months, year_count, state_count)
    build_lookup_sheet(wb, seller_rows, category_rows, sellers.loc[0, "seller"], categories.loc[0, "category"])
    build_pivot_sheet(wb)
    wb.calculation.fullCalcOnLoad = True
    wb.save(output)
    print(f"orders {len(orders):,}  revenue {orders['revenue'].sum():,.2f}  sellers {len(sellers):,}  "
          f"categories {len(categories)}  months {len(months)}")
    print(f"written {output}")


if __name__ == "__main__":
    main()

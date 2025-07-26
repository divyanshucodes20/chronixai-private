import os
from datetime import datetime
from openpyxl import Workbook, load_workbook


def write_summaries_to_excel(username: str, summaries: dict):
    today_str = datetime.now().strftime("%Y-%m-%d")
    filename = f"chronix_summaries_{username}.xlsx"

    # If the file exists, load it, else create new
    if os.path.exists(filename):
        wb = load_workbook(filename)
    else:
        wb = Workbook()
        wb.remove(wb.active)  # remove default sheet

    # Add new sheet for today
    if today_str in wb.sheetnames:
        sheet = wb[today_str]
    else:
        sheet = wb.create_sheet(title=today_str)

    # Write headers
    sheet.append(["Repository", "Summary"])

    for repo, summary in summaries.items():
        sheet.append([repo, summary])

    wb.save(filename)
    print(f"[✓] Summaries saved to {filename}")

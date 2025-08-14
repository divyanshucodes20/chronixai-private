from datetime import date

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from chronix.config import GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET


class ExcelExporter:

    def __init__(self, google_creds: dict):
        """
        google_creds: dict with minimal info from user.gsheet_creds
        """
        self.creds = Credentials(token=google_creds["token"],
                                 refresh_token=google_creds["refresh_token"],
                                 token_uri=google_creds["token_uri"],
                                 client_id=GOOGLE_CLIENT_ID,
                                 client_secret=GOOGLE_CLIENT_SECRET)

    def write_daily_summary(
            self,
            sheet_id: str | None,
            summary: str,
            target_date: date | None = None,
            sheet_title: str = "Daily Summary-BY Chronix") -> str:
        """
        Writes summary to an existing Google Sheet or creates a new one if sheet_id is None.
        Adds a new column for today's date if it doesn't exist yet.
        Does NOT remove or overwrite any other data.
        """
        target_date = target_date or date.today()
        date_str = target_date.isoformat()

        service = build("sheets", "v4", credentials=self.creds)
        sheets_api = service.spreadsheets()

        # Create new sheet if no sheet_id
        if not sheet_id:
            spreadsheet_body = {
                "properties": {
                    "title": sheet_title
                },
                "sheets": [{
                    "properties": {
                        "title": "Stats"
                    }
                }]
            }
            spreadsheet = sheets_api.create(body=spreadsheet_body).execute()
            sheet_id = spreadsheet["spreadsheetId"]

        # Fetch headers from first row
        try:
            result = sheets_api.values().get(spreadsheetId=sheet_id,
                                             range="Stats!1:1").execute()
            headers = result.get("values", [[]])[0]
        except Exception:
            headers = []

        # Append date column if missing
        if date_str not in headers:
            headers.append(date_str)
            sheets_api.values().update(spreadsheetId=sheet_id,
                                       range="Stats!1:1",
                                       valueInputOption="RAW",
                                       body={
                                           "values": [headers]
                                       }).execute()

        # Determine column index
        col_idx = headers.index(date_str)

        # Fetch first data row (A2)
        try:
            existing_row = sheets_api.values().get(
                spreadsheetId=sheet_id,
                range=f"Stats!A2:{chr(65 + len(headers) - 1)}2").execute().get(
                    "values", [[]])[0]
        except Exception:
            existing_row = []

        # Ensure row length matches headers
        if len(existing_row) < len(headers):
            existing_row.extend([""] * (len(headers) - len(existing_row)))

        # Write summary in correct column
        existing_row[col_idx] = summary

        # Update row back to sheet
        sheets_api.values().update(spreadsheetId=sheet_id,
                                   range="Stats!A2",
                                   valueInputOption="RAW",
                                   body={
                                       "values": [existing_row]
                                   }).execute()

        return sheet_id

import datetime

from notion_client import Client


class NotionExporter:

    def __init__(self, notion_token_json: dict, database_id: str):
        self.client = Client(auth=notion_token_json["integration_token"])
        self.database_id = database_id

    def write_daily_summary(self,
                            summary: str,
                            date: datetime.date | None = None) -> str:
        date_val = (date or datetime.date.today()).isoformat()
        properties = {
            "Date": {
                "date": {
                    "start": date_val
                }
            },
            "Summary": {
                "rich_text": [{
                    "type": "text",
                    "text": {
                        "content": summary
                    }
                }]
            }
        }
        page = self.client.pages.create(
            parent={"database_id": self.database_id}, properties=properties)

        return page["id"]

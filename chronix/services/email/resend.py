import os
from typing import Any

import resend

from chronix.config import FROM_EMAIL, RESEND_API_KEY

resend.api_key = RESEND_API_KEY


async def send_email(to_email: str,
                     subject: str,
                     html: str,
                     from_email: str = FROM_EMAIL,
                     attachments: list[str] | None = None) -> dict:
    payload: dict[str, Any] = {
        "from": from_email,
        "to": [to_email],
        "subject": subject,
        "html": html
    }
    if attachments:
        files: list[dict[str, object]] = []
        for file_path in attachments:
            file_name = os.path.basename(file_path)
            with open(file_path, "rb") as f:
                content = list(f.read())
            files.append({"filename": file_name, "content": content})
        payload["attachments"] = files
    response = await resend.Emails.send(payload)
    return response

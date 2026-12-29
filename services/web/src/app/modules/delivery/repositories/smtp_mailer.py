import smtplib
import ssl
from email.message import EmailMessage
from typing import Literal
from uuid import UUID


class SMTPMailer:
    def __init__(self, host: str, port: int, sender: str, username: str, password: str):
        self.host, self.port, self.sender = host, port, sender
        self.username, self.password = username, password

    def send(self, key: UUID, recipient: str, body: str) -> Literal[
        "sent", "temporary", "failed", "unknown"
    ]:
        message = EmailMessage()
        message["From"] = self.sender
        message["To"] = recipient
        message["Subject"] = "Your PromptHive result"
        message["Message-ID"] = f"<{key}@{self.sender.rsplit('@', 1)[-1]}>"
        message.set_content(body, cte="base64")
        sending = False
        try:
            client = smtplib.SMTP(self.host, self.port, timeout=8)
            try:
                if self.host != "mailpit":
                    client.starttls(context=ssl.create_default_context())
                    if self.username:
                        client.login(self.username, self.password)
                sending = True
                client.send_message(message)
                return "sent"
            finally:
                client.close()
        except smtplib.SMTPRecipientsRefused as exc:
            code = exc.recipients[recipient][0]
        except smtplib.SMTPResponseException as exc:
            code = exc.smtp_code
        except OSError:
            # A lost acknowledgement after DATA does not prove a rejection.
            return "unknown" if sending else "temporary"
        return "temporary" if 400 <= code < 500 else "failed"

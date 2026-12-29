import smtplib
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from app.modules.delivery.repositories.smtp_mailer import SMTPMailer
from app.modules.delivery.schemas import DeliveryRequest
from app.modules.delivery.services.delivery_service import DeliveryService


class DeliveryTests(unittest.TestCase):
    def test_unverified_self_and_invalid_addresses(self) -> None:
        directory = Mock()
        directory.verified_email.return_value = None
        repository = Mock()
        service = DeliveryService(repository, directory)
        for recipient in (None, "x@y", "a@b.com,other@b.com", "a@b.com\r\nBcc: x@y.com"):
            with self.subTest(recipient=recipient), self.assertRaises(ValueError):
                service.queue(uuid4(), uuid4(), DeliveryRequest(format="link", recipient=recipient))
        self.assertIsNone(service.result(uuid4(), uuid4()))
        repository.queue.assert_not_called()
        repository.result.assert_not_called()

    @patch("smtplib.SMTP")
    def test_smtp_outcomes(self, smtp: Mock) -> None:
        client = smtp.return_value
        recipient = "runner@example.invalid"
        mailer = SMTPMailer("smtp.example.invalid", 587, "from@example.invalid", "user", "test")
        key = uuid4()
        for error, expected in (
            (smtplib.SMTPRecipientsRefused({recipient: (550, b"rejected")}), "failed"),
            (smtplib.SMTPDataError(451, b"later"), "temporary"),
            (smtplib.SMTPServerDisconnected(), "unknown"),
            (None, "sent"),
        ):
            with self.subTest(outcome=expected):
                client.send_message.side_effect = error
                self.assertEqual(mailer.send(key, recipient, "Hello ✓"), expected)
                message = client.send_message.call_args.args[0]
                self.assertEqual(message.get_content().strip(), "Hello ✓")
                self.assertEqual(message["Message-ID"], f"<{key}@example.invalid>")
        client.starttls.assert_called()
        client.login.assert_called_with("user", "test")
        smtp.side_effect = ConnectionRefusedError()
        self.assertEqual(mailer.send(key, recipient, "Hello"), "temporary")

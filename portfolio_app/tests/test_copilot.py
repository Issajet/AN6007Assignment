# Student Name: Hu Zhiyun
# Admin Number: G2600342D

import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from analytics import PortfolioEngine
from copilot import CopilotConfigurationError, CopilotInputError, InvestmentCopilot
from models import Transaction


class FakeAsyncOpenAI:
    def __init__(self) -> None:
        self.responses = SimpleNamespace(
            create=AsyncMock(return_value=SimpleNamespace(output_text="Portfolio summary."))
        )

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


def build_engine() -> PortfolioEngine:
    transaction = Transaction(
        tx_id="PRIVATE_TX_ID",
        symbol="XYZ",
        date="2026-01-01",
        side="BUY",
        quantity=10,
        unit_price=100,
        broker="Private Broker",
        fee=1,
    )
    return PortfolioEngine([transaction], {"XYZ": {"price": 110}})


class InvestmentCopilotTests(unittest.IsolatedAsyncioTestCase):
    async def test_sends_only_summary_and_question_without_persisting_response(self) -> None:
        fake_client = FakeAsyncOpenAI()
        copilot = InvestmentCopilot(build_engine(), model="test-model")

        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}):
            with patch("copilot.AsyncOpenAI", return_value=fake_client) as client_factory:
                answer = await copilot.answer_question("Summarise my portfolio")

        self.assertEqual(answer, "Portfolio summary.")
        client_factory.assert_called_once_with(
            api_key="test-key",
            base_url="https://api.groq.com/openai/v1",
            timeout=45.0,
            max_retries=1,
        )
        request = fake_client.responses.create.await_args.kwargs
        self.assertEqual(request["model"], "test-model")
        self.assertNotIn("store", request)
        self.assertIn("Summarise my portfolio", request["input"])
        self.assertIn("XYZ", request["input"])
        self.assertNotIn("PRIVATE_TX_ID", request["input"])
        self.assertNotIn("Private Broker", request["input"])

    async def test_missing_api_key_explains_local_configuration_without_request(self) -> None:
        copilot = InvestmentCopilot(build_engine())

        with patch.dict(os.environ, {"GROQ_API_KEY": ""}):
            with self.assertRaisesRegex(CopilotConfigurationError, "GROQ_API_KEY"):
                await copilot.answer_question("Summarise my portfolio")

    async def test_empty_question_is_rejected_before_api_request(self) -> None:
        copilot = InvestmentCopilot(build_engine())

        with self.assertRaisesRegex(CopilotInputError, "portfolio question"):
            await copilot.answer_question(" ")


if __name__ == "__main__":
    unittest.main()

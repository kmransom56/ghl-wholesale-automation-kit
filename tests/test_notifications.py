import os
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime
import requests
import smtplib

from src.models.schemas import (
    BuyerModel,
    PropertyModel,
    MatchModel,
    SummaryMetricsModel,
)
from src.integrations.notifications import NotificationDispatcher


@pytest.fixture
def sample_match():
    buyer = BuyerModel(name="John Doe", email="john@example.com", phone="+14045551234")
    prop = PropertyModel(
        address="123 Main St",
        zip_code="30301",
        price=100000.0,
    )
    return MatchModel(
        buyer=buyer,
        property=prop,
        match_score=95,
        confidence="High",
        is_qualified=True,
        breakdown={"price": 50, "location": 45},
    )


@pytest.fixture
def sample_metrics(sample_match):
    return SummaryMetricsModel(
        run_timestamp=datetime.now(),
        total_buyers_evaluated=10,
        hot_buyers_selected=2,
        total_properties_ingested=20,
        pairs_evaluated=200,
        qualified_matches_count=5,
        avg_match_score=85.5,
        top_10_matches=[sample_match],
    )


@patch.dict(os.environ, {"SLACK_WEBHOOK_URL": "https://hooks.slack.com/services/test"})
def test_send_deal_slack_alert_success(sample_match):
    dispatcher = NotificationDispatcher()

    with patch("requests.post") as mock_post:
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        result = dispatcher.send_deal_slack_alert(
            match=sample_match,
            opportunity_id="opp_123",
            rep_name="Jane Rep",
            rep_email="jane@example.com",
        )

        assert result is True
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        assert (
            kwargs["json"]["blocks"][0]["text"]["text"] == "New Deal Match! Score: 95"
        )


@patch.dict(os.environ, {"SLACK_WEBHOOK_URL": "https://hooks.slack.com/services/test"})
def test_send_deal_slack_alert_failure(sample_match):
    dispatcher = NotificationDispatcher()

    with patch("requests.post") as mock_post:
        mock_post.side_effect = requests.RequestException("Network error")

        result = dispatcher.send_deal_slack_alert(
            match=sample_match, opportunity_id="opp_123", rep_name="Jane Rep"
        )

        assert result is False


@patch.dict(os.environ, {"SLACK_WEBHOOK_URL": ""})
def test_send_deal_slack_alert_no_url(sample_match):
    dispatcher = NotificationDispatcher()
    result = dispatcher.send_deal_slack_alert(
        match=sample_match, opportunity_id="opp_123", rep_name="Jane Rep"
    )
    assert result is False


def test_send_weekly_executive_summary_success(sample_metrics):
    dispatcher = NotificationDispatcher()

    with patch("smtplib.SMTP") as mock_smtp:
        mock_server = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_server

        result = dispatcher.send_weekly_executive_summary(
            metrics=sample_metrics, recipient_email="boss@example.com"
        )

        assert result is True
        mock_server.send_message.assert_called_once()
        msg = mock_server.send_message.call_args[0][0]
        assert msg["Subject"] == "Weekly Executive Summary"
        assert msg["To"] == "boss@example.com"

        html_payload = msg.get_payload()[1].get_payload()
        assert "123 Main St" in html_payload
        assert "John Doe" in html_payload
        assert "95" in html_payload


def test_send_weekly_executive_summary_failure(sample_metrics):
    dispatcher = NotificationDispatcher()

    with patch("smtplib.SMTP") as mock_smtp:
        mock_smtp.side_effect = smtplib.SMTPException("SMTP Error")

        result = dispatcher.send_weekly_executive_summary(
            metrics=sample_metrics, recipient_email="boss@example.com"
        )

        assert result is False

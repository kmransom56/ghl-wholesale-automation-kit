import os
import logging
import smtplib
from email.message import EmailMessage
from typing import Optional, List
import requests

from src.models.schemas import MatchModel, SummaryMetricsModel

logger = logging.getLogger(__name__)


class NotificationDispatcher:
    def __init__(self):
        self.slack_webhook_url = os.getenv("SLACK_WEBHOOK_URL")
        self.smtp_host = os.getenv("SMTP_HOST", "localhost")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user = os.getenv("SMTP_USER", "")
        self.smtp_password = os.getenv("SMTP_PASSWORD", "")
        self.smtp_from = os.getenv("SMTP_FROM", "noreply@example.com")

    def send_deal_slack_alert(
        self,
        match: MatchModel,
        opportunity_id: str,
        rep_name: str,
        rep_email: str = "",
    ) -> bool:
        if not self.slack_webhook_url:
            logger.warning("SLACK_WEBHOOK_URL is not set.")
            return False

        monetary_value = match.property.price * 0.05

        payload = {
            "blocks": [
                {
                    "type": "header",
                    "text": {
                        "type": "plain_text",
                        "text": f"New Deal Match! Score: {match.match_score}",
                    },
                },
                {
                    "type": "section",
                    "fields": [
                        {
                            "type": "mrkdwn",
                            "text": f"*Property Address:*\n{match.property.address}",
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Monetary Value:*\n${monetary_value:,.2f}",
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Buyer Name:*\n{match.buyer.name}",
                        },
                        {
                            "type": "mrkdwn",
                            "text": (
                                f"*Buyer Contact:*\n{match.buyer.email} / "
                                f"{match.buyer.phone}"
                            ),
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Assigned Rep:*\n{rep_name} ({rep_email})",
                        },
                    ],
                },
            ]
        }

        try:
            response = requests.post(self.slack_webhook_url, json=payload, timeout=10)
            response.raise_for_status()
            return True
        except requests.RequestException as e:
            logger.warning(f"Failed to send Slack alert: {e}")
            return False

    def send_weekly_executive_summary(
        self,
        metrics: SummaryMetricsModel,
        recipient_email: str,
        top_matches: Optional[List[MatchModel]] = None,
    ) -> bool:
        if not top_matches:
            top_matches = metrics.top_10_matches

        projected_fees = (
            sum(m.property.price * 0.05 for m in top_matches) if top_matches else 0.0
        )

        html_content = f"""
        <html>
            <body>
                <h2>Weekly Executive Summary</h2>
                <h3>Aggregate Metrics</h3>
                <table border="1">
                    <tr>
                        <th>Total Matches</th>
                        <th>Average Score</th>
                        <th>Projected Wholesale Fees</th>
                    </tr>
                    <tr>
                        <td>{metrics.qualified_matches_count}</td>
                        <td>{metrics.avg_match_score:.2f}</td>
                        <td>${projected_fees:,.2f}</td>
                    </tr>
                </table>
                <h3>Top Ranked Deals</h3>
                <table border="1">
                    <tr>
                        <th>Rank</th>
                        <th>Property Address</th>
                        <th>Buyer Name</th>
                        <th>Match Score</th>
                    </tr>
        """

        for idx, m in enumerate(top_matches, start=1):
            html_content += f"""
                    <tr>
                        <td>{idx}</td>
                        <td>{m.property.address}</td>
                        <td>{m.buyer.name}</td>
                        <td>{m.match_score}</td>
                    </tr>
            """

        html_content += """
                </table>
            </body>
        </html>
        """

        msg = EmailMessage()
        msg["Subject"] = "Weekly Executive Summary"
        msg["From"] = self.smtp_from
        msg["To"] = recipient_email
        msg.set_content("Please enable HTML to view this email.")
        msg.add_alternative(html_content, subtype="html")

        try:
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                if self.smtp_user and self.smtp_password:
                    server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)
            return True
        except smtplib.SMTPException as e:
            logger.warning(f"Failed to send email summary: {e}")
            return False
        except Exception as e:
            logger.warning(f"Unexpected error sending email summary: {e}")
            return False

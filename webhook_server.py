"""Standalone webhook listener for Meta WhatsApp Cloud API delivery/read updates.

Run with:
    python webhook_server.py

Expose locally via HTTPS tunnel (e.g., ngrok or Cloudflare Tunnel) when testing live Meta webhooks.
"""

from __future__ import annotations

from src.config.settings import get_settings
from src.core.logging_setup import get_logger, setup_logging
from src.db.database import DatabaseManager
from src.db.repository import Repository
from src.senders.webhook import create_webhook_server


def main() -> None:
    settings = get_settings()
    setup_logging(settings.resolved_log_file, level=settings.app_log_level)
    logger = get_logger("webhook_server")

    creds = settings.get_effective_meta_credentials()
    db = DatabaseManager(settings.resolved_database_url)
    db.init_db()
    repo = Repository(db)

    server = create_webhook_server(
        host=settings.webhook_host,
        port=settings.webhook_port,
        verify_token=creds["webhook_verify_token"],
        app_secret=creds["app_secret"],
        repo=repo,
    )
    logger.info(
        "Webhook listener running on http://%s:%d/webhook (Press Ctrl+C to stop)",
        settings.webhook_host,
        settings.webhook_port,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down webhook listener...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

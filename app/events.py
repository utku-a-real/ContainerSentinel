import json
import logging
from datetime import datetime, timezone


logger = logging.getLogger("uvicorn.error")


def log_event(event, **details):
    logger.info(json.dumps({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": "containersentinel",
        "event": event,
        **details,
    }))

import logging
import sys
from .. import config

# A list of substrings that identify sensitive keys.
# If a log record's attribute or dictionary key contains one of these (case-insensitive),
# its value will be redacted.
SENSITIVE_FIELD_NAMES = [
    "token",
    "password",
    "secret",
    "authorization",
    "gitlab_private_token",
    "gitlab_webhook_secret",
]

class RedactingFilter(logging.Filter):
    """
    A logging filter that redacts values associated with sensitive keys.
    """
    def filter(self, record):
        # Redact from 'extra' fields passed to the logger
        for attr, value in record.__dict__.items():
            for sensitive_name in SENSITIVE_FIELD_NAMES:
                if sensitive_name in attr.lower():
                    setattr(record, attr, "***REDACTED***")

        # Redact from dictionary arguments
        if isinstance(record.args, dict):
            for key in list(record.args.keys()):
                for sensitive_name in SENSITIVE_FIELD_NAMES:
                    if sensitive_name in key.lower():
                        record.args[key] = "***REDACTED***"

        return True

def get_logger(name: str) -> logging.Logger:
    """
    Configures and returns a logger instance.
    - Log level is configured from config.LOG_LEVEL.
    - A redacting filter is applied to prevent secrets from being logged.
    - Logs are output to stdout.
    """
    logger = logging.getLogger(name)

    # If logger is already configured, don't add handlers again
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, config.LOG_LEVEL.upper(), logging.INFO))

    # Add the redacting filter
    logger.addFilter(RedactingFilter())

    # Configure handler and formatter
    handler = logging.StreamHandler(sys.stdout)
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    handler.setFormatter(formatter)

    logger.addHandler(handler)

    # Do not propagate to the root logger
    logger.propagate = False

    return logger

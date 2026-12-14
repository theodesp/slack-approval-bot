from collections.abc import Mapping
from dataclasses import dataclass

REQUIRED_VARIABLES = ("SLACK_BOT_TOKEN", "SLACK_APP_TOKEN", "SLACK_APPROVAL_CHANNEL")


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    bot_token: str
    app_token: str
    channel: str
    expiry_seconds: float
    db_path: str


def load_config(env: Mapping[str, str]) -> Config:
    missing = [name for name in REQUIRED_VARIABLES if not env.get(name)]
    if missing:
        raise ConfigError(f"missing environment variable(s): {', '.join(missing)}")
    return Config(
        bot_token=env["SLACK_BOT_TOKEN"],
        app_token=env["SLACK_APP_TOKEN"],
        channel=env["SLACK_APPROVAL_CHANNEL"],
        expiry_seconds=float(env.get("APPROVAL_EXPIRY_SECONDS", "3600")),
        db_path=env.get("APPROVAL_DB_PATH", "./approvals.db"),
    )

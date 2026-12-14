import pytest

from slack_approval_gate.config import ConfigError, load_config

FAKE_ENV = {
    "SLACK_BOT_TOKEN": "xoxb-fake-bot",
    "SLACK_APP_TOKEN": "xapp-fake-app",
    "SLACK_APPROVAL_CHANNEL": "C_FAKE",
}


def test_loads_required_values_and_defaults():
    config = load_config(FAKE_ENV)

    assert config.bot_token == "xoxb-fake-bot"
    assert config.app_token == "xapp-fake-app"
    assert config.channel == "C_FAKE"
    assert config.expiry_seconds == 3600.0
    assert config.db_path == "./approvals.db"


def test_reads_optional_overrides():
    env = {**FAKE_ENV, "APPROVAL_EXPIRY_SECONDS": "120", "APPROVAL_DB_PATH": "/tmp/fake.db"}

    config = load_config(env)

    assert config.expiry_seconds == 120.0
    assert config.db_path == "/tmp/fake.db"


def test_missing_variable_is_named_without_printing_other_values():
    env = {key: value for key, value in FAKE_ENV.items() if key != "SLACK_BOT_TOKEN"}

    with pytest.raises(ConfigError) as error:
        load_config(env)

    message = str(error.value)
    assert "SLACK_BOT_TOKEN" in message
    assert "xapp-fake-app" not in message
    assert "C_FAKE" not in message

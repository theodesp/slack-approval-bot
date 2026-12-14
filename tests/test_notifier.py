from slack_approval_gate.core import ApprovalGate
from slack_approval_gate.notifier import APPROVE_ACTION, REJECT_ACTION, SECTION_TEXT_LIMIT, SlackNotifier
from slack_approval_gate.store import APPROVED, EXPIRED, PENDING, Store


class FakeSlackClient:
    def __init__(self, post_error: Exception | None = None) -> None:
        self.posts: list[dict] = []
        self.updates: list[dict] = []
        self.ephemerals: list[dict] = []
        self._post_error = post_error

    def chat_postMessage(self, **kwargs):
        if self._post_error is not None:
            raise self._post_error
        self.posts.append(kwargs)
        return {"ts": f"1700000000.{len(self.posts):06d}"}

    def chat_update(self, **kwargs):
        self.updates.append(kwargs)

    def chat_postEphemeral(self, **kwargs):
        self.ephemerals.append(kwargs)


class Counter:
    def __init__(self) -> None:
        self.calls = 0

    def __call__(self) -> None:
        self.calls += 1


def make_notifier():
    client = FakeSlackClient()
    return client, SlackNotifier(client, channel="C_FAKE")


def test_post_request_sends_title_details_and_both_buttons():
    client, notifier = make_notifier()

    notifier.post_request("req-1", "Send fake invoice", "To: test@example.com")

    post = client.posts[0]
    assert post["channel"] == "C_FAKE"
    assert "Send fake invoice" in post["blocks"][0]["text"]["text"]
    assert "To: test@example.com" in post["blocks"][0]["text"]["text"]
    buttons = post["blocks"][1]["elements"]
    assert [b["action_id"] for b in buttons] == [APPROVE_ACTION, REJECT_ACTION]
    assert all(b["value"] == "req-1" for b in buttons)


def test_post_request_returns_the_message_id():
    client, notifier = make_notifier()

    message_id = notifier.post_request("req-1", "Action", "details")

    assert message_id == "1700000000.000001"


def test_update_request_shows_outcome_and_removes_buttons():
    client, notifier = make_notifier()

    notifier.update_request("1700000000.000001", APPROVED, "U_FAKE_1")

    update = client.updates[0]
    assert update["ts"] == "1700000000.000001"
    assert "Approved by <@U_FAKE_1>" in update["text"]
    assert all(block["type"] != "actions" for block in update["blocks"])


def test_title_with_slack_mentions_is_escaped():
    client, notifier = make_notifier()

    notifier.post_request("req-1", "<!channel> & <@U_FAKE>", "details")

    text = client.posts[0]["blocks"][0]["text"]["text"]
    assert "<!channel>" not in text
    assert "&lt;!channel&gt; &amp; &lt;@U_FAKE&gt;" in text


def test_very_long_details_are_shortened_and_buttons_remain():
    client, notifier = make_notifier()

    notifier.post_request("req-1", "Action", "x" * 5000)

    text = client.posts[0]["blocks"][0]["text"]["text"]
    assert len(text) <= SECTION_TEXT_LIMIT
    assert client.posts[0]["blocks"][1]["type"] == "actions"


def test_clipping_does_not_split_an_escape_code():
    client, notifier = make_notifier()

    notifier.post_request("req-1", "Action", "<" * 2000)

    text = client.posts[0]["blocks"][0]["text"]["text"]
    assert len(text) <= SECTION_TEXT_LIMIT
    assert text.endswith("&lt;…")


def test_notify_user_sends_private_message_in_channel():
    client, notifier = make_notifier()

    notifier.notify_user("U_FAKE_2", "This request is already closed.")

    assert client.ephemerals == [
        {"channel": "C_FAKE", "user": "U_FAKE_2", "text": "This request is already closed."}
    ]


def test_slack_unreachable_leaves_no_pending_request(tmp_path):
    client = FakeSlackClient(post_error=ConnectionError("fake outage"))
    gate = ApprovalGate(Store(str(tmp_path / "test.db")), SlackNotifier(client, "C_FAKE"), expiry_seconds=60)

    try:
        gate.submit("Action", "details", Counter())
    except ConnectionError:
        pass

    assert gate._store.list_by_status(PENDING) == []

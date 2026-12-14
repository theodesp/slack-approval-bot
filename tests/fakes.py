class FakeNotifier:
    def __init__(
        self,
        post_error: Exception | None = None,
        update_error: Exception | None = None,
        notify_error: Exception | None = None,
    ) -> None:
        self.posted: list[tuple[str, str, str]] = []
        self.updates: list[tuple[str, str, str | None]] = []
        self.notices: list[tuple[str, str]] = []
        self._post_error = post_error
        self._update_error = update_error
        self._notify_error = notify_error

    def post_request(self, request_id: str, title: str, details: str) -> str:
        if self._post_error is not None:
            raise self._post_error
        self.posted.append((request_id, title, details))
        return f"msg-{request_id}"

    def update_request(self, message_id: str, status: str, decided_by: str | None) -> None:
        if self._update_error is not None:
            raise self._update_error
        self.updates.append((message_id, status, decided_by))

    def notify_user(self, user_id: str, text: str) -> None:
        if self._notify_error is not None:
            raise self._notify_error
        self.notices.append((user_id, text))

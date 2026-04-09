from __future__ import annotations

import json
from dataclasses import dataclass
from urllib import error, request


class FeishuApiError(RuntimeError):
    """Raised when the Feishu API request fails."""


@dataclass(frozen=True)
class FeishuCredentials:
    app_id: str
    app_secret: str


class FeishuMessenger:
    def __init__(self, credentials: FeishuCredentials) -> None:
        self._credentials = credentials

    def send_text(self, *, open_id: str, text: str) -> None:
        token = self._get_tenant_access_token()
        payload = {
            "receive_id": open_id,
            "msg_type": "text",
            "content": json.dumps({"text": text}, ensure_ascii=False),
        }
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id",
            data=body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=utf-8",
            },
            method="POST",
        )
        response = self._request_json(req)
        if response.get("code") != 0:
            raise FeishuApiError(f"Feishu send failed: {response}")

    def _get_tenant_access_token(self) -> str:
        payload = {
            "app_id": self._credentials.app_id,
            "app_secret": self._credentials.app_secret,
        }
        req = request.Request(
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        response = self._request_json(req)
        if response.get("code") != 0:
            raise FeishuApiError(f"Feishu auth failed: {response}")
        token = str(response.get("tenant_access_token", "")).strip()
        if not token:
            raise FeishuApiError(f"Feishu auth succeeded without token: {response}")
        return token

    def _request_json(self, req: request.Request) -> dict[str, object]:
        try:
            with request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise FeishuApiError(f"HTTP {exc.code}: {body}") from exc
        except error.URLError as exc:
            raise FeishuApiError(f"Network error: {exc}") from exc

from __future__ import annotations

import requests

SESSION = requests.Session()
SESSION.headers.update(
    {
        "User-Agent": "LaneSafeTruckRouting/1.0 (assessment; contact: local-dev)",
        "Accept": "application/json",
    }
)


class ExternalAPIError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def get_json(
    url: str, params: dict | None = None, timeout: int = 25, retries: int = 1
) -> dict | list:
    """GET JSON; a timeout or 5xx is retried `retries` times before giving up."""
    for attempt in range(retries + 1):
        try:
            response = SESSION.get(url, params=params, timeout=timeout)
            if response.status_code >= 500 and attempt < retries:
                continue
            response.raise_for_status()
            return response.json()
        except requests.Timeout as exc:
            if attempt < retries:
                continue
            raise ExternalAPIError("A maps or weather service timed out. Try again.") from exc
        except requests.RequestException as exc:
            raise ExternalAPIError(
                "A maps or weather service is unavailable. Try again."
            ) from exc
    raise ExternalAPIError("A maps or weather service is unavailable. Try again.")

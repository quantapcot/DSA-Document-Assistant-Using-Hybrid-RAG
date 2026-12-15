"""Private Judge0 CE transport. Expose only bounded, typed results to callers."""

import asyncio
from base64 import b64decode, b64encode
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from enum import StrEnum
import json
import logging
from uuid import UUID

import httpx

from .schemas import SupportedLanguage

# HTTPX emits full request URLs at INFO. Submission URLs contain private provider tokens.
for namespace in ("httpx", "httpcore"):
    for suffix in ("", ".connection", ".http11", ".http2", ".proxy", ".socks"):
        logging.getLogger(namespace + suffix).addFilter(lambda _: False)


async def _quiet_httpx_trace(*_):
    # Override the per-request httpcore trace hook, including its default debug logger.
    return None


RUNTIMES = {SupportedLanguage.PYTHON3: 71, SupportedLanguage.CPP17: 54}
# Internal grading output limit (2 MiB decoded stdout). Base64 expansion is ~4/3x (~2.67 MiB),
# so RESPONSE_LIMIT is set to 3 MiB to hold a full valid stdout plus JSON metadata without truncation.
OUTPUT_LIMIT = 2 * 1024 * 1024
MAX_FILE_SIZE_KIB = 2048
RESPONSE_LIMIT = 3 * 1024 * 1024


class JudgeError(Exception):
    """Only fixed messages or HTTP status codes may escape the adapter."""


class UncertainSubmission(JudgeError):
    """The provider could have accepted the POST. The caller must retain its intent."""


class MissingSubmission(JudgeError):
    pass


class ResourceLimit(StrEnum):
    MEMORY = "memory"
    OUTPUT = "output"
    UNSPECIFIED = "unspecified"


@dataclass(frozen=True)
class JudgeResult:
    status: int
    runtime_ms: int | None
    memory_kib: int | None
    stdout: bytes = field(repr=False)
    resource_limit: ResourceLimit | None = None


def _token(value: object) -> str:
    try:
        if isinstance(value, str) and str(UUID(value)) == value:
            return value
    except ValueError:
        pass
    raise JudgeError("Invalid Judge0 token")


def _base64(value: str) -> str:
    return b64encode(value.encode("utf-8")).decode("ascii")


class _Transport:
    def __init__(self, origin: str, auth: str, *, transport: httpx.AsyncBaseTransport | None = None):
        try:
            url = httpx.URL(origin)
        except httpx.InvalidURL:
            raise JudgeError("Invalid Judge0 origin") from None
        if (url.scheme != "http" or url.host not in ("127.0.0.1", "::1")
                or url.userinfo or url.path != "/" or url.query or url.fragment or not url.port):
            raise JudgeError("Judge0 requires a loopback SSH forward with an explicit port")
        if not auth or not auth.isascii() or not auth.isprintable() or auth.strip() != auth:
            raise JudgeError("Invalid Judge0 credential")
        self._origin = url
        self._headers = {"X-Auth-Token": auth, "Accept-Encoding": "identity", "Accept": "application/json"}
        self._transport = transport

    def _request(self, method, path, *, accepted, read_json=True, **kwargs):
        try:
            return asyncio.run(self._exchange(method, path, accepted, read_json, kwargs))
        except (httpx.HTTPError, TimeoutError, UnicodeError, ValueError, RecursionError):
            raise JudgeError("Judge0 transport or response error") from None

    async def _exchange(self, method, path, accepted, read_json, kwargs):
        transport = self._transport
        if transport is None:
            transport = httpx.AsyncHTTPTransport(retries=0, trust_env=False)
        # Bound the entire exchange, including streamed bodies and trickled headers.
        async with asyncio.timeout(5), httpx.AsyncClient(
            base_url=self._origin, headers=self._headers, trust_env=False, follow_redirects=False,
            timeout=httpx.Timeout(4.0), transport=transport,
        ) as client, client.stream(method, path, extensions={"trace": _quiet_httpx_trace}, **kwargs) as response:
            status = response.status_code
            if status not in accepted:
                raise JudgeError(f"Judge0 HTTP {status}")
            if not read_json:
                return status, None
            body = bytearray()
            if response.is_stream_consumed:
                body.extend(response.content)
            else:
                async for chunk in response.aiter_raw():
                    if len(body) + len(chunk) > RESPONSE_LIMIT:
                        raise JudgeError("Judge0 response exceeded bounds")
                    body.extend(chunk)
            if len(body) > RESPONSE_LIMIT:
                raise JudgeError("Judge0 response exceeded bounds")
            return status, json.loads(body)


class Judge0(_Transport):
    def check(self):
        _, versions = self._request("GET", "/languages", accepted=(200,))
        if not isinstance(versions, list) or not all(isinstance(item, dict) for item in versions):
            raise JudgeError("Invalid Judge0 language response")
        entries = {(item.get("id"), item.get("name")) for item in versions
                   if type(item.get("id")) is int and isinstance(item.get("name"), str)}
        if not {(71, "Python (3.8.1)"), (54, "C++ (GCC 9.2.0)")} <= entries:
            raise JudgeError("Judge0 runtime mismatch")

    def create(self, language: SupportedLanguage, source: str, stdin: str, *,
               cpu_ms: int, memory_kib: int) -> str:
        if language not in RUNTIMES or not 1 <= cpu_ms <= 3000 or not 1 <= memory_kib <= 262144:
            raise JudgeError("Invalid execution profile or limits")
        data = {
            "language_id": RUNTIMES[language],
            "source_code": _base64(source),
            "stdin": _base64(stdin),
            "cpu_time_limit": cpu_ms / 1000,
            "wall_time_limit": min(15, 2 * cpu_ms / 1000 + 2),
            "memory_limit": memory_kib,
            "max_file_size": MAX_FILE_SIZE_KIB,
            "number_of_runs": 1,
            "enable_network": False,
        }
        if language == SupportedLanguage.CPP17:
            data["compiler_options"] = "-std=c++17"
        try:
            _, reply = self._request("POST", "/submissions", accepted=(201,),
                                     params={"base64_encoded": "true", "wait": "false"}, json=data)
            return _token(reply.get("token") if isinstance(reply, dict) else None)
        except JudgeError:
            raise UncertainSubmission("Judge0 submission could not be confirmed") from None

    def poll(self, token: str, *, stdout: bool = False, metrics: bool | None = None) -> JudgeResult:
        if metrics is None:
            metrics = stdout
        fields = ["status"]
        if stdout:
            fields.append("stdout")
        if metrics:
            fields.extend(("time", "memory"))
        status, reply = self._request("GET", f"/submissions/{_token(token)}", accepted=(200, 404),
                                      params={"base64_encoded": "true", "fields": ",".join(fields)})
        if status == 404:
            raise MissingSubmission("Judge0 submission is missing")
        try:
            state = reply["status"]["id"]
            if type(state) is not int or not 1 <= state <= 14:
                raise ValueError
            output = reply.get("stdout") if stdout else None
            data = b64decode("".join(output.split()), validate=True) if output is not None else b""
            # Actual decoded bytes over the application limit are direct evidence.
            # Judge0 status, message, and memory samples alone do not prove a limit.
            output_limit = len(data) > OUTPUT_LIMIT
            seconds = reply.get("time") if metrics else None
            elapsed = Decimal(str(seconds)) * 1000 if seconds is not None else None
            if elapsed is not None and not (elapsed.is_finite() and 0 <= elapsed < 2**31):
                raise ValueError
            memory = reply.get("memory") if metrics else None
            if memory is not None and (type(memory) is not int or not 0 <= memory < 2**31):
                raise ValueError
            return JudgeResult(state, int(elapsed) if elapsed is not None else None, memory,
                               b"" if output_limit else data, ResourceLimit.OUTPUT if output_limit else None)
        except (TypeError, ValueError, KeyError, InvalidOperation, AttributeError):
            raise JudgeError("Invalid Judge0 result") from None


class Judge0Deletion(_Transport):
    def __init__(self, origin: str, auth: str, authorization: str, **kwargs):
        if (not authorization or not authorization.isascii() or not authorization.isprintable()
                or authorization.strip() != authorization or auth == authorization):
            raise JudgeError("A separate Judge0 deletion credential is required")
        super().__init__(origin, auth, **kwargs)
        self._authorize = {"X-Auth-User": authorization}

    def check(self):
        self._request("POST", "/authorize", accepted=(200,), read_json=False, headers=self._authorize)

    def delete(self, token: str):
        status, reply = self._request("DELETE", f"/submissions/{_token(token)}", accepted=(200, 404),
                                      params={"fields": "token"}, headers=self._authorize)
        if not isinstance(reply, dict) or (status == 200 and reply.get("token") != token):
            raise JudgeError("Unconfirmed Judge0 deletion")
        if status == 404 and not (reply.get("error") == "submission not found"
                                  or reply.get("status") == 404 and reply.get("error") == "Not Found"):
            raise JudgeError("Unconfirmed Judge0 absence")

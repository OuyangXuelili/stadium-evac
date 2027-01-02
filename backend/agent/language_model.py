"""Nối tới mô hình ngôn ngữ. Chỉ biết gửi và nhận tin nhắn, không biết gì về sơ tán. Đổi nhà cung cấp bằng biến môi trường.

Hai kiểu nối: "chat" là kiểu chat/completions mà nhiều nơi cùng hỗ trợ (Gemini, OpenAI, và Ollama hay LM Studio chạy ngay trên máy),
"claude" là API Messages của Anthropic. Gọi thẳng bằng thư viện có sẵn của Python nên không phải cài thêm gói nào.
Chỉ đặt GEMINI_API_KEY là đủ để dùng Gemini.

Nhận: lời dặn, các tin đã có, danh sách hàm. Trả: câu trả lời hoặc các hàm mô hình muốn gọi."""
import json
import os
import re
import time
from dataclasses import dataclass, field
from http.client import HTTPException as BrokenReply
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ADDRESS = {"claude": "https://api.anthropic.com/v1", "chat": None}
GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai"
GEMINI_MODEL = "gemini-3.5-flash-lite"  # trang của Google (bản 27/10 và 02/11/2026) ghi có mức miễn phí và gọi được hàm
HERE = {"localhost", "127.0.0.1", "::1"}
LONGEST = 8000  # token cho một câu trả lời, tính cả phần mô hình tự suy nghĩ


class ModelError(Exception):
    """Mô hình không trả lời được. Nội dung là câu cho người dùng đọc, không chứa khóa."""


class Busy(ModelError):
    """Bị hỏi quá nhanh hoặc đang quá tải, chờ wait giây thì có thể gọi lại được."""

    def __init__(self, message: str, wait: float):
        super().__init__(message)
        self.wait = wait


@dataclass
class Call:
    id: str
    name: str
    arguments: dict | None  # None: mô hình viết tham số hỏng


@dataclass
class Turn:
    """Một tin. who: user, model hoặc tools. raw: tin gốc của mô hình, phải gửi lại nguyên vẹn ở lần gọi sau."""
    who: str
    text: str = ""
    calls: list[Call] = field(default_factory=list)
    results: list[tuple[str, str, dict]] = field(default_factory=list)  # (mã lần gọi, tên hàm, kết quả)
    raw: object = None


class _Stay(HTTPRedirectHandler):
    def redirect_request(self, *_):  # chuyển sang địa chỉ khác là mang theo cả khóa
        return None


def send(url: str, headers: dict, body: dict, wait: float) -> dict:
    request = Request(url, json.dumps(body, ensure_ascii=False).encode(), {"Content-Type": "application/json"} | headers)
    try:
        with build_opener(_Stay).open(request, timeout=wait) as r:
            found = json.load(r)
    except HTTPError as e:
        raise refused(e) from None
    except TimeoutError:
        raise ModelError(f"Mô hình không trả lời trong {wait:g} giây") from None
    except (URLError, OSError, BrokenReply) as e:
        late = isinstance(getattr(e, "reason", None), TimeoutError)
        raise ModelError(f"Mô hình không trả lời trong {wait:g} giây" if late else "Chưa gọi được mô hình, hãy xem lại mạng và địa chỉ") from None
    except ValueError:
        raise ModelError("Mô hình trả về dữ liệu không đọc được") from None
    if not isinstance(found, dict):
        raise ModelError("Mô hình trả về dữ liệu không đọc được")
    return found


def refused(e: HTTPError) -> ModelError:
    """Đổi mã lỗi thành câu dễ hiểu. Chỉ dò vài chữ trong lời báo của nơi cung cấp, không chép lại, vì có thể lẫn khóa."""
    try:
        said = e.read(20000).decode("utf-8", "replace")
    except OSError:
        said = ""
    if e.code == 429:
        if re.search(r"PerDay|per day", said):
            return ModelError("Mô hình báo đã hết số lượt hỏi của hôm nay")
        told = re.search(r'"retryDelay":\s*"([\d.]+)s"', said)
        return Busy("Mô hình đang bị hỏi quá nhanh, chờ khoảng một phút rồi hỏi lại", float(told[1]) if told else 20)
    if e.code in (500, 503, 529):
        return Busy("Mô hình đang quá tải, hãy hỏi lại sau ít phút", 2)
    if e.code == 401 or e.code == 400 and re.search(r"API[_ ]key", said, re.I):  # Gemini báo khóa sai bằng mã 400
        return ModelError("Khóa của mô hình không dùng được")
    return ModelError({400: "Mô hình không nhận yêu cầu, hãy xem lại tên mô hình và kiểu nối", 403: "Khóa của mô hình không có quyền dùng mô hình này",
                       404: "Không có mô hình này, hoặc khóa mới không được dùng nó"}.get(e.code, f"Mô hình báo lỗi {e.code}"))


def parsed(text) -> dict | None:
    try:
        found = json.loads(text or "{}") if isinstance(text, str) or text is None else text
    except ValueError:
        return None
    return found if isinstance(found, dict) else None


@dataclass
class Model:
    name: str
    kind: str
    url: str
    key: str = field(default="", repr=False)
    wait: float = 60
    patience: float = 20  # bị báo hỏi quá nhanh thì chờ tối đa chừng này giây rồi gọi lại, lâu hơn thì báo người dùng
    pace: float = 0  # số giây tối thiểu giữa hai lần gọi, để khỏi vượt mức mỗi phút khi hỏi liền nhiều câu
    last: float = field(default=0, repr=False, compare=False)

    def reply(self, rules: str, turns: list[Turn], tools: list[dict]) -> Turn:
        """tools: [{name, description, parameters}] với parameters là JSON Schema."""
        if (early := self.last + self.pace - time.monotonic()) > 0:
            time.sleep(early)
        self.last = time.monotonic()
        try:
            return self._once(rules, turns, tools)
        except Busy as e:
            if e.wait > self.patience:
                raise
            time.sleep(e.wait)
            return self._once(rules, turns, tools)

    def _once(self, rules, turns, tools) -> Turn:
        try:
            return (self._claude if self.kind == "claude" else self._chat)(rules, turns, tools)
        except (KeyError, IndexError, TypeError, AttributeError):
            raise ModelError("Mô hình trả về dữ liệu không đúng dạng, hãy xem lại kiểu nối") from None

    def _chat(self, rules, turns, tools) -> Turn:
        messages = [{"role": "system", "content": rules}]
        for t in turns:
            if t.who == "tools":
                messages += [{"role": "tool", "tool_call_id": key, "name": name, "content": json.dumps(r, ensure_ascii=False)} for key, name, r in t.results]
            else:
                messages.append(t.raw or {"role": "assistant" if t.who == "model" else "user", "content": t.text})
        # hàm không có tham số thì bỏ hẳn phần tham số: có nơi không nhận một danh sách trống
        offered = [{k: v for k, v in t.items() if k != "parameters" or v["properties"]} for t in tools]
        found = send(f"{self.url}/chat/completions", {"Authorization": f"Bearer {self.key}"} if self.key else {}, {
            "model": self.name, "messages": messages, "tools": [{"type": "function", "function": t} for t in offered]}, self.wait)
        choice = found["choices"][0]
        said = choice["message"]
        if choice.get("finish_reason") in ("length", "content_filter"):
            raise ModelError("Mô hình dừng giữa chừng, hãy hỏi ngắn hơn")
        calls = [Call(c["id"], c["function"]["name"], parsed(c["function"].get("arguments"))) for c in said.get("tool_calls") or []]
        return Turn("model", (said.get("content") or "").strip(), calls, raw=said)

    def _claude(self, rules, turns, tools) -> Turn:
        messages = []
        for t in turns:
            if t.who == "tools":
                messages.append({"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": key, "content": json.dumps(r, ensure_ascii=False)} for key, _, r in t.results]})
            else:
                messages.append({"role": "assistant" if t.who == "model" else "user", "content": t.raw or t.text})
        found = send(f"{self.url}/messages", {"x-api-key": self.key, "anthropic-version": "2026-10-21"}, {
            "model": self.name, "max_tokens": LONGEST, "system": rules, "messages": messages,
            "tools": [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in tools]}, self.wait)
        if found["stop_reason"] not in ("end_turn", "tool_use", "stop_sequence"):
            raise ModelError("Mô hình từ chối trả lời câu này" if found["stop_reason"] == "refusal" else "Mô hình dừng giữa chừng, hãy hỏi ngắn hơn")
        parts = found["content"]
        return Turn("model", "".join(p["text"] for p in parts if p["type"] == "text").strip(),
                    [Call(p["id"], p["name"], parsed(p["input"])) for p in parts if p["type"] == "tool_use"], raw=parts)


def chosen() -> Model | None:
    """Mô hình đã chọn trong biến môi trường. Chưa đặt GEMINI_API_KEY hay EVAC_LLM_MODEL thì phần hỏi đáp tắt."""
    read = lambda name, usual="": os.environ.get(name, "").strip() or usual  # noqa: E731
    name, kind, key, google = read("EVAC_LLM_MODEL"), read("EVAC_LLM_KIND", "chat"), read("EVAC_LLM_KEY"), read("GEMINI_API_KEY")
    if kind not in ADDRESS:
        raise ModelError("EVAC_LLM_KIND phải là chat hoặc claude")
    url = read("EVAC_LLM_URL", ADDRESS[kind] or (GEMINI if google else "")).rstrip("/")
    if url == GEMINI:  # khóa Gemini chỉ gửi tới Google, không gửi tới địa chỉ nào khác
        name, key = name or GEMINI_MODEL, key or google
    if not name:
        return None
    if not url:
        raise ModelError("Thiếu EVAC_LLM_URL, địa chỉ của nơi cung cấp mô hình")
    if key and not re.fullmatch(r"[!-~]+", key):
        raise ModelError("Khóa của mô hình có khoảng trắng hoặc chữ lạ, hãy chép lại")
    try:
        parts, wait = urlsplit(url), float(read("EVAC_LLM_WAIT", "60"))
    except ValueError:
        raise ModelError("EVAC_LLM_URL hoặc EVAC_LLM_WAIT viết sai") from None
    if parts.scheme not in ("http", "https") or not parts.hostname or not 0 < wait <= 600:
        raise ModelError("EVAC_LLM_URL hoặc EVAC_LLM_WAIT viết sai")
    if key and parts.scheme == "http" and parts.hostname not in HERE:
        raise ModelError("Địa chỉ mô hình phải là https, vì khóa đi kèm mỗi câu hỏi")
    return Model(name, kind, url, key, wait)

"""Soát câu trả lời của mô hình trước khi đưa cho người dùng: số nào không có trong kết quả tra thì không cho qua.

Mô hình có thể bịa số dù đã dặn, nên không dựa vào lời dặn. Soát thêm bốn chỗ dễ nói quá: "đạt", "nhanh hơn", "an toàn" và "đã tạo".
Phần soát này không hiểu nghĩa cả câu: gán nhầm hai số cùng đơn vị (ví dụ đổi chỗ nhanh nhất với chậm nhất) thì không bắt được.

Nhận: câu trả lời và các kết quả của ask.py. Trả: các chỗ sai, rỗng là được."""
import re
from collections import defaultdict
from decimal import Decimal

TIME, HEAD, SEAT, RUN, WAY = "giây", "người", "ghế", "lượt", "lối"
UNIT = {"total_seconds": TIME, "acceptance_seconds": TIME, "limit_seconds": TIME, "last_out_seconds": TIME, "seconds_saved_by_second": TIME, "faster_by_seconds": TIME, "over_limit_seconds": TIME,
        "wait_seconds_all_people": TIME, "people": HEAD, "simulated": HEAD, "sold": HEAD, "scanned": HEAD, "camera": HEAD, "in_seat": HEAD,
        "left_seat": HEAD, "inside_not_seated": HEAD, "not_arrived": HEAD, "in_seat_groups": HEAD, "by_exit": HEAD, "need_staff": HEAD,
        "longest_queue_people": HEAD, "people_not_out": HEAD, "to_other_area": HEAD, "runs_done": RUN, "seats": SEAT, "design_seats": SEAT, "runs_everyone_out": RUN, "runs_with_people_left": RUN,
        "pairs": RUN, "exits": WAY, "blocked_exits": WAY, "blocked": WAY, "rows": "hàng", "blocks": "khối", "scenarios": "kịch bản", "areas": "khu"}
# chữ đứng ngay sau số trong câu nói. Vé và khán giả cũng là đếm người.
AFTER = {"giây": TIME, "phút": "phút", "giờ": "giờ", "người": HEAD, "khán giả": HEAD, "vé": HEAD, "trẻ em": HEAD, "ghế": SEAT, "lượt": RUN,
         "cặp": RUN, "lối": WAY, "hàng": "hàng", "khối": "khối", "kịch bản": "kịch bản", "khu": "khu", "%": "%", "phần trăm": "%"}
UNITS = "|".join(sorted(AFTER, key=len, reverse=True))
TOKEN = re.compile(rf"(\w*\d\w*(?:[.,:]\w*\d\w*)*)\s*({UNITS})?", re.I)
WORDS = re.compile(rf"\b(?:hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|mươi|chục|trăm|nghìn|ngàn|triệu|vài|nửa|rưỡi)\s+(?:{UNITS})\b", re.I)
QUOTED = re.compile(r"“([^”]*)”")
SENTENCE = re.compile(r"[.!?;]\s|\n")
NO = re.compile(r"\b(?:không|chưa|chẳng)\b", re.I)
WAYS = {"khán giả tự đi": ("tự đi",), "theo phiếu": ("theo phiếu",), "LED đổi hướng": ("led",), "khu cháy ra trước, khu khác chờ thêm": ("ra trước",)}
# "LED không nhanh hơn", "không giúp ra sớm hơn". Không bắt "không kết luận được là nhanh hơn"
NOT_FASTER = re.compile(r"\b(?:không|chẳng)(?:\s+(?:hề|hẳn|có|phải|là|giúp|làm|cho|mọi|người|khán|giả|ra|đi|thoát|sơ|tán|được))*\s+(?:nhanh|chậm|lâu|sớm|muộn) hơn")
# thứ người dùng hỏi mà không có thì được nhắc lại tên, miễn là đã tra danh sách của đúng loại đó: {loại: các trường chứa danh sách}
LISTS = {"kịch bản": {"scenarios"}, "lối": {"exits", "areas"}, "khu": {"areas"}, "hàng": {"rows"}}
HIDDEN = {"evidence"}  # mã và seed, không phải số liệu để nói


def readings(token: str) -> set:
    """Một số viết kiểu Việt (1.454 hay 110,1) hoặc kiểu máy (110.1) có thể đọc thành những giá trị nào."""
    if ":" in token:
        return {token}
    found = set()
    for text in (token.replace(".", "").replace(",", "."), token.replace(",", "")):
        if re.fullmatch(r"\d+(\.\d+)?", text):
            found.add(Decimal(text).normalize())
    return found


class Facts:
    """Mọi số và tên có trong các kết quả vừa tra."""

    def __init__(self, results: list[dict]):
        self.numbers, self.names, self.quoted = defaultdict(set), set(), set()
        self.verdicts, self.conclusions = set(), set()
        self.found = [r for r in results if r["about"] != "chưa có"]
        self.lacking = [r for r in results if r["about"] == "chưa có"]
        # [(khu ra muộn nhất, mọi khu)] của từng kết quả. "Khu A (phía Nam)" hay được gọi gọn là khu A
        short = lambda name: name.split(" (")[0].lower()  # noqa: E731
        self.areas = [(short(r["slowest_area"]), {short(a["name"]) for a in r["areas"]}) for r in self.found if r.get("slowest_area")]
        self.draft = any(r.get("needs_confirmation") for r in self.found)
        for r in results:
            self.read(r)

    def read(self, value, key="", unit=None):
        unit = UNIT.get(key, unit)
        if isinstance(value, bool) or value is None or key in HIDDEN:
            return
        if isinstance(value, int | float):
            self.numbers[unit].add(Decimal(str(value)).normalize())
        elif isinstance(value, str):
            self.text(value, key, unit)
        elif isinstance(value, list):
            if key:
                self.numbers[unit].add(Decimal(len(value)).normalize())
            for v in value:
                self.read(v, "", unit)
        else:
            for k, v in value.items():
                if any(c.isdigit() for c in k):
                    self.text(k, unit=WAY)  # tên lối ra làm khóa
                self.read(v, k, unit)

    def text(self, value: str, key: str = "", unit=None):
        if key in ("about", "name", "place") and re.search(r"\D", value):
            unit = "tên"  # số nằm trong tên thì chỉ khớp khi không kèm đơn vị
            self.names |= {value, value.split(", ")[0], value.split(": ")[0], value.rsplit(" lúc ", 1)[0]}
        if value.startswith(("đạt", "không đạt", "chưa")):
            self.verdicts.add(value)
        if key == "conclusion":
            self.conclusions.add(value)
        self.quoted |= set(QUOTED.findall(value))  # chữ người dùng gõ được nhắc lại, không phải số liệu
        for token, after in TOKEN.findall(QUOTED.sub(" ", value)):
            self.numbers[AFTER.get(after.lower(), unit)] |= readings(token) or {token}

    def has(self, token: str, after: str) -> bool:
        unit = AFTER.get(after.lower())
        pool = self.numbers[unit] | self.numbers[None] if unit else set().union(*self.numbers.values())
        return bool((readings(token) or {token}) & pool)


def _not_there(answer: str, question: str, token: str, results: list[dict]) -> bool:
    """Câu trả lời chỉ nhắc token để nói là không có nó, token do người dùng hỏi, và danh sách loại đó đã được tra.
    Ví dụ hỏi KB-2b thì được nói không có kịch bản KB-2b, dù KB-2b không nằm trong kết quả nào."""
    plain = lambda t: t.lower().lstrip("0")  # noqa: E731  hỏi kịch bản số 7 thì hay được trả lời là KB-07
    if plain(token) not in {plain(t) for t, _ in TOKEN.findall(question)}:
        return False
    looked = {k for r in results for k in r}
    kinds = "|".join(k for k, keys in LISTS.items() if keys & looked)
    said = len(re.findall(rf"(?<!\w){re.escape(token)}(?!\w)", answer, re.I))
    denied = rf"\b(?:không|chưa) (?:hề )?(?:có|tìm thấy) (?:{kinds})(?: nào| ra| tên| là| số| mang| hiệu| chặn| lối| cả)* [“\"']?(?:KB[-\s]?)?{re.escape(token)}(?!\w)"
    unknown = rf"\b(?:không|chưa) có (?:thông tin|số liệu|dữ liệu) (?:về|cho|của) (?:{'|'.join(LISTS)}|lượt|seed)?(?: số)? ?{re.escape(token)}(?!\w)"
    return said > 0 and len(re.findall(denied, answer, re.I) if kinds else []) + len(re.findall(unknown, answer, re.I)) == said


def _denied(answer: str, code: str) -> bool:
    """Có câu nào nói rõ là không có kịch bản mang số hiệu này không."""
    named = re.compile(rf"\bKB[-\s]?0*{int(code[3:])}\b", re.I)
    return any(named.search(s) and re.search(r"\b(?:không|chưa) (?:hề )?(?:có|tồn tại|tìm thấy)\b", s, re.I) for s in SENTENCE.split(answer))


def mistakes(answer: str, results: list[dict], absent: list[str] = (), present: list[str] = (), question: str = "") -> list[str]:
    """Các chỗ phải sửa, viết thành câu để gửi lại cho mô hình.
    absent: các số hiệu người dùng hỏi mà không có kịch bản nào. present: các số hiệu người dùng hỏi và đang có."""
    facts, wrong = Facts(results), []
    if not answer.strip():
        return ["Câu trả lời đang trống"]
    text = answer
    for code in absent:  # được nhắc tên kịch bản không có, miễn là nói rõ không có nó
        if not _denied(answer, code):
            wrong.append(f"Phải nói rõ là không có kịch bản {code}")
        text = re.sub(rf"\bKB[-\s]?0*{int(code[3:])}\b", " ", text, flags=re.I)
    for code in present:
        same = rf"[“\"']?KB[-\s]?0*{int(code[3:])}\b"
        if re.search(rf"\b(?:không|chưa) (?:hề )?(?:có|tìm thấy) kịch bản (?:nào )?(?:tên |là |mang số hiệu |số )?{same}|{same}[”\"']? (?:không|chưa) (?:hề )?tồn tại", answer, re.I):
            wrong.append(f"Kịch bản {code} đang có, đừng nói là không có. Nếu nó chưa chạy cách đi được hỏi thì nói đúng như vậy")
    for name in sorted(facts.quoted, key=len, reverse=True):
        text = re.sub(rf"[“\"']{re.escape(name)}[”\"']", " ", text)
        if re.search(r"\D", name) and name[:1].isdigit():  # “25:99” người dùng gõ được nhắc lại cả khi không để trong ngoặc
            text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", text)
    for name in sorted(filter(None, facts.names), key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", text, flags=re.I)
    asked = {n.replace(".", "") for n in re.findall(r"\d[\d.]*\d|\d", question)}  # hỏi nếu có 5000 người: được nói là chưa chạy với 5000 người
    text = re.sub(r"(\bchưa (?:hề )?(?:chạy|mô phỏng|có lượt)[^\d.,;:\n]{0,40})(\d[\d.]*\d|\d)(?![\d,]*\d)",
                  lambda m: m[1] if m[2].replace(".", "") in asked else m[0], text, flags=re.I)
    for token, after in TOKEN.findall(text):
        if not facts.has(token, after) and not _not_there(answer, question, token, facts.found):
            wrong.append(f"“{token} {after}".rstrip() + "” không có trong kết quả tra")
    wrong += [f"“{m}”: hãy viết số bằng chữ số, đúng như kết quả tra" for m in WORDS.findall(text)]
    if facts.lacking and not facts.found and not NO.search(answer):
        wrong.append("Mọi hàm đều trả “chưa có”, phải nói là chưa có và nêu lý do")
    if m := re.search(r"\b(?:verdict|conclusion|mean|min|max)\b", answer, re.I):
        wrong.append(f"“{m[0]}” là tên trường, hãy nói bằng tiếng Việt")
    if m := re.search(r"\b(?:here (?:is|are)|based? on)\b", text, re.I):
        wrong.append(f"“{m[0]}” là tiếng Anh. Viết cả câu trả lời bằng tiếng Việt, không có lời mở đầu")
    seated = {str(r["in_seat"]) for r in facts.found if "in_seat" in r} | {str(n) for r in facts.found for n in r.get("in_seat_groups", {}).values()}
    for n in re.findall(r"(\d[\d.]*) (?:người|khán giả)(?: đang| còn| đã)* (?:ở|ngồi)(?: ở| trên| tại)* ghế", answer, re.I):
        if n.replace(".", "") not in seated:  # số đã chốt hay đã vào cổng không phải số đang ngồi
            wrong.append(f"“{n} người ở ghế” không đúng: số người ở ghế chỉ lấy từ audience_at. Không có giờ hợp lệ thì nói là chưa có và hỏi lại giờ")
    for sentence in SENTENCE.split(answer):
        wrong += [w for rule in (_verdict, _faster, _safe, _done) if (w := rule(sentence, facts))]
    return list(dict.fromkeys(wrong))


def _verdict(sentence: str, facts: Facts) -> str | None:
    if not (m := re.search(r"\bđạt\b", sentence, re.I)):
        return None
    if re.search(r"\bchưa\s+$", sentence[:m.start()], re.I):
        return "Không nói “chưa đạt”. Hãy nói không đạt hoặc chưa kết luận, đúng như kết quả tra"
    starts = "không đạt" if re.search(r"\bkhông\s+$", sentence[:m.start()], re.I) else "chưa" if NO.search(sentence) else "đạt"
    if any(v.startswith(starts) for v in facts.verdicts):
        return None
    return f"Kết luận “{starts if starts != 'chưa' else 'chưa kết luận'}” không có trong kết quả tra, hãy chép đúng phần verdict"


def _faster(sentence: str, facts: Facts) -> str | None:
    low = sentence.lower()
    if not (m := re.search(r"\b(nhanh|chậm|lâu|sớm|muộn) hơn\b", low)):
        return None
    unsure = any(c.startswith("chưa kết luận") for c in facts.conclusions) and not any("nhanh hơn ở mọi" in c for c in facts.conclusions)
    if unsure and NOT_FASTER.search(low):
        return "Kết quả so sánh là chưa kết luận, khác với không nhanh hơn. Hãy nói chưa kết luận được trước, rồi nêu lý do"
    if NO.search(sentence):
        return None
    if "có cặp nhanh hơn" in low and any("có cặp nhanh hơn" in c for c in facts.conclusions):
        return None
    if _areas(low, m, facts):
        return None
    sure = [w for w in WAYS for c in facts.conclusions if c.startswith(f"{w} nhanh hơn")]
    # cách đi được nhắc gần nhất phía trước chữ "nhanh hơn" là cách đang được khen
    before = {w: max(low.rfind(x, 0, m.start()) for x in names) for w, names in WAYS.items()}
    praised = max(before, key=before.get)
    if sure and (before[praised] < 0 or (praised in sure) == (m[1] in ("nhanh", "sớm"))):
        return None
    return "Chỉ được nói nhanh hơn hay chậm hơn khi hàm compare đã kết luận đúng như vậy. Nếu không, hãy nêu từng số và nói chưa kết luận"


def _areas(low: str, m: re.Match, facts: Facts) -> bool:
    """Câu so các khu với nhau trong cùng một kết quả, và nói đúng khu ra muộn nhất."""
    ways = sum(any(x in low for x in names) for names in WAYS.values())
    for slowest, every in facts.areas:
        at = {a: [p.start() for p in re.finditer(rf"(?<!\w){re.escape(a)}(?!\w)", low)] for a in every}
        named = {a for a, places in at.items() if places}
        front = {a: max((p for p in places if p < m.start()), default=-1) for a, places in at.items()}
        told = max(front, key=front.get)
        if front[told] >= 0 and (len(named) > 1 or not ways) and ways < 2:
            if m[1] in ("chậm", "lâu", "muộn") and told == slowest or m[1] in ("nhanh", "sớm") and told != slowest and slowest in named:
                return True
    return False


def _safe(sentence: str, facts: Facts) -> str | None:
    if re.search(r"\ban toàn\b", sentence, re.I) and not NO.search(sentence):
        return "Mô phỏng không chứng minh được là an toàn, đừng nói như vậy"


def _done(sentence: str, facts: Facts) -> str | None:
    if re.search(r"\bđã (?:tạo|lưu|chạy|xếp|duyệt|đổi|sửa|xóa)\b", sentence, re.I) and (facts.draft or not facts.found) and not NO.search(sentence):
        return "Chưa có gì được tạo, lưu hay chạy. Bản nháp phải chờ người dùng tự bấm tạo"

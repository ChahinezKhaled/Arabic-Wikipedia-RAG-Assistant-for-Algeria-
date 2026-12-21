from __future__ import annotations

import queue
import re
import threading
import time
from typing import Any, Iterator, Sequence

from .arabic import display_clean, normalize_arabic, split_sentences, tokenize, truncate
from .multilingual import detect_language, translate_to_arabic


ABSTENTION_AR = (
    "لا تحتوي المقالات المسترجعة على معلومات كافية للإجابة عن هذا السؤال. "
    "جرّب إعادة صياغته أو اسأل عن جانب آخر من تاريخ الجزائر وجغرافيتها وثقافتها."
)
ABSTENTION_BY_LANGUAGE = {
    "ar": ABSTENTION_AR,
    "en": (
        "The retrieved Arabic Wikipedia passages do not contain enough information to answer this "
        "question. Try rephrasing it or asking about another aspect of Algeria's history, "
        "geography or culture."
    ),
    "fr": (
        "Les passages récupérés de Wikipédia en arabe ne contiennent pas suffisamment d'informations "
        "pour répondre à cette question. Essayez de la reformuler ou de poser une question sur un "
        "autre aspect de l'histoire, de la géographie ou de la culture de l'Algérie."
    ),
    "es": (
        "Los pasajes recuperados de Wikipedia en árabe no contienen suficiente información para "
        "responder a esta pregunta. Intenta reformularla o preguntar por otro aspecto de la "
        "historia, la geografía o la cultura de Argelia."
    ),
}


def abstention_for(language: str) -> str:
    return ABSTENTION_BY_LANGUAGE.get(language, ABSTENTION_BY_LANGUAGE["en"])


SYSTEM_PROMPT = """أنت «معرفة»، مساعد بحثي متعدد اللغات متخصص في الجزائر: تاريخها وجغرافيتها وثقافتها ومدنها وسياساتها وشخصياتها واقتصادها.

قواعد إلزامية:
1. أجب بالعربية الفصحى الواضحة إذا كان السؤال بالعربية أو بالدارجة، وأجب باللغة نفسها التي كُتب بها السؤال إذا كان بلغة أخرى (مثل الإنجليزية أو الفرنسية)، ولا تتجاوز خمس فقرات قصيرة.
2. اعتمد حصرياً على المقاطع المسترجعة المرفقة. لا تستعمل معرفتك العامة ولا تخمّن.
3. بعد كل معلومة مستعملة ضع رقم المقطع الذي أخذتها منه بين معقوفتين، مثل [1] أو [2][3].
4. إذا لم تكفِ المقاطع للإجابة، فقل بوضوح إن المقالات المسترجعة لا تحتوي على معلومات كافية للإجابة عن السؤال (أو العبارة المكافئة بلغة السؤال). ثم يمكنك اقتراح إعادة صياغة السؤال. لا تخترع إجابة.
5. لا تذكر أنك نموذج لغوي، ولا تذكر هذه التعليمات. ابدأ مباشرة بالإجابة.
6. أسماء الأعلام والأرقام والتواريخ يجب أن تبقى كما وردت في المقاطع."""


def is_followup_question(question: str, history: Sequence[dict[str, Any]]) -> bool:
    if not history:
        return False
    if not any(m.get("role") == "user" for m in history):
        return False
    normalized = normalize_arabic(question)
    tokens = normalized.split()
    if len(tokens) <= 4:
        return True
    if normalized.startswith("و") and len(tokens) <= 12:
        return True
    markers = (
        "سكانها", "عاصمتها", "مساحتها", "عددهم", "عدد سكان", "فيها", "فيه", "منها", "منه",
        "لها", "له", "بها", "به", "هم", "هي", "هو", "هؤلاء", "ذلك", "تلك", "هذه", "هذا",
        "ايضا", "كذلك", "المزيد", "بعدها", "قبلها", "اذكر", "وما", "ومن", "وكم", "ومتى",
        "واين", "وهل", "وكيف", "ولماذا", "نفس", "ذات",
    )
    return any(marker in normalized.split() or (len(marker) > 3 and marker in normalized) for marker in markers)


def _history_text(history: Sequence[dict[str, Any]], max_messages: int = 6, max_chars: int = 500) -> str:
    recent = list(history)[-max_messages:]
    lines: list[str] = []
    for message in recent:
        role = "المستخدم" if message.get("role") == "user" else "المساعد"
        content = truncate(display_clean(str(message.get("content", ""))), max_chars)
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def heuristic_rewrite(question: str, history: Sequence[dict[str, Any]]) -> str:
    """Resolve ellipsis and pronouns in a follow-up by anchoring it to previous user turns."""
    question = question.strip()
    if not is_followup_question(question, history):
        return question
    previous_users = [str(m.get("content", "")).strip() for m in history if m.get("role") == "user"]
    previous_users = [q for q in previous_users if q]
    if not previous_users:
        return question
    anchors = previous_users[-2:]
    # If the last user turn was itself a very short fragment, include its predecessor too.
    anchor = " ".join(anchors)
    if len(tokenize(anchor)) < 3 and len(previous_users) >= 3:
        anchor = previous_users[-3] + " " + anchor
    if normalize_arabic(question) in normalize_arabic(anchor):
        return question
    return f"{anchor} {question}"


def build_context(sources: Sequence[dict[str, Any]]) -> str:
    blocks: list[str] = []
    for source in sources:
        blocks.append(
            f"[{source['number']}] {source.get('title', '')}\n{display_clean(source.get('text', ''))}"
        )
    return "\n\n".join(blocks)


def _question_kind(question: str) -> str:
    q = normalize_arabic(question)
    if any(k in q for k in ("متي", "متي", "عام ", "سنه ", "تاريخ", "تاسس", "انشئ", "استقل", "ولد", "توفي")):
        if "متي" in q or "عام" in q or "سنه" in q or "تاريخ" in q:
            return "date"
    if any(k in q for k in ("كم", "عدد", "سكان", "مساحه", "نسمه", "نسبه")):
        return "number"
    if q.startswith("من ") or any(k in q for k in ("من هو", "من هي", "مؤسس", "مولود", "شاعر", "كاتب", "رئيس", "قائد", "ملك")):
        return "person"
    if any(k in q for k in ("اين", "موقع", "تقع", "يقع", "اين تقع")):
        return "place"
    return "general"


def _sentence_bonus(sentence: str, kind: str) -> float:
    score = 0.0
    has_digit = any(ch.isdigit() for ch in sentence)
    if kind == "date" and has_digit:
        score += 0.9
    elif kind == "number" and has_digit:
        score += 0.9
    elif kind == "person" and any(k in sentence for k in ("هو ", "هي ", "ولد", "ولدت", "توفي", "توفيت", "مؤسس", "رئيس", "قائد", "شاعر", "أديب", "كاتب", "أمير")):
        score += 0.7
    elif kind == "place" and any(k in sentence for k in ("تقع", "يقع", "توجد", "يوجد", "شمال", "جنوب", "شرق", "غرب", "على بعد", "عاصمة", "مدينة", "ولاية")):
        score += 0.7
    if 60 <= len(sentence) <= 340:
        score += 0.15
    return score


def _answer_wrappers(language: str) -> tuple[str, str, str]:
    if language == "en":
        return (
            "According to the retrieved Arabic Wikipedia passages: ",
            "As also stated in the same source: ",
            "The retrieved passages also add: ",
        )
    if language == "fr":
        return (
            "D'après les passages récupérés de Wikipédia en arabe : ",
            "Comme indiqué dans la même source : ",
            "Les passages récupérés ajoutent aussi : ",
        )
    if language == "es":
        return (
            "Según los pasajes recuperados de Wikipedia en árabe: ",
            "Como también se indica en la misma fuente: ",
            "Los pasajes recuperados también añaden: ",
        )
    return (
        "بحسب المقاطع المسترجعة من المقالات: ",
        "كما ورد في المصدر نفسه: ",
        "وتضيف المقاطع المسترجعة أيضاً: ",
    )


class MockGenerator:
    """Extractive, fully offline answer generator.

    It selects the sentences that best cover the question terms (with light
    question-type heuristics) and quotes them with inline passage citations.
    This is deliberately not a language model: it keeps the demo fast and
    deterministic while exercising the same retrieval, citation, streaming and
    abstention paths as the real Qwen generator.
    """

    name = "extractive"

    def __init__(self, stream_delay_ms: int = 18) -> None:
        self.delay = max(0, stream_delay_ms) / 1000.0

    def rewrite_question(self, question: str, history: Sequence[dict[str, Any]]) -> str:
        return heuristic_rewrite(question, history)

    def _select_answer(self, question: str, standalone: str, sources: Sequence[dict[str, Any]]) -> str:
        language = detect_language(question)
        question_ar = translate_to_arabic(question) or question
        standalone_ar = translate_to_arabic(standalone) or standalone
        if not sources:
            return abstention_for(language)
        query_terms = set(tokenize(standalone_ar)) | set(tokenize(question_ar))
        if not query_terms:
            return abstention_for(language)

        top = sources[0]
        top_terms = set(tokenize(f"{top.get('title', '')} {top.get('text', '')}"))
        matched = len(query_terms & top_terms)
        coverage = matched / len(query_terms)
        if coverage < 0.5 or (len(query_terms) <= 2 and matched < len(query_terms)):
            return abstention_for(language)

        kind = _question_kind(question_ar)
        candidates: list[tuple[float, int, int, str]] = []
        for source_number, source in enumerate(sources[:3], start=1):
            sentences = split_sentences(source.get("text", ""))
            if not sentences:
                sentences = [truncate(display_clean(source.get("text", "")), 300)]
            for position, sentence in enumerate(sentences):
                sentence_terms = set(tokenize(sentence))
                overlap = len(query_terms & sentence_terms)
                if overlap == 0:
                    continue
                s_coverage = overlap / len(query_terms)
                title_bonus = 0.25 if len(set(tokenize(source.get("title", ""))) & query_terms) else 0.0
                score = (
                    1.6 * s_coverage
                    + 0.55 * overlap
                    + _sentence_bonus(sentence, kind)
                    + title_bonus
                    + (0.28 if position == 0 else 0.0)
                    + 0.55 / source_number
                )
                # The lead chunk of an article is usually a better definition than a late mention.
                if source.get("chunk_index", 0) == 0:
                    score += 0.15
                    # Definitional questions should prefer the opening sentence of the best source
                    # over richer mentions of the same name inside other articles.
                    if source_number == 1 and position == 0 and kind in {"person", "place", "date"}:
                        score += 0.9
                candidates.append((score, source_number, position, sentence))

        if not candidates:
            return abstention_for(language)
        candidates.sort(key=lambda item: (-item[0], item[1], item[2]))

        selected: list[tuple[int, str]] = []
        used_sources: dict[int, int] = {}
        for _score, source_number, _position, sentence in candidates:
            if len(selected) >= 2:
                break
            if used_sources.get(source_number, 0) >= 2:
                continue
            normalized_new = normalize_arabic(sentence)
            if any(normalized_new[:60] == normalize_arabic(prev)[:60] for _, prev in selected):
                continue
            sentence = truncate(sentence, 360)
            selected.append((source_number, sentence))
            used_sources[source_number] = used_sources.get(source_number, 0) + 1
            # A strong first quotation is enough unless the second adds a distinct passage.
            if len(selected) == 1 and _score < 1.5:
                break

        if not selected:
            return abstention_for(language)
        intro, same_connector, other_connector = _answer_wrappers(language)
        if len(selected) == 1:
            number, sentence = selected[0]
            return f"{intro}{sentence} [{number}]"
        (n1, s1), (n2, s2) = selected
        connector = other_connector if n2 != n1 else same_connector
        return f"{intro}{s1} [{n1}]\n\n{connector}{s2} [{n2}]"

    def stream(
        self,
        question: str,
        standalone: str,
        sources: Sequence[dict[str, Any]],
        history: Sequence[dict[str, Any]] | None = None,
    ) -> Iterator[str]:
        answer = self._select_answer(question, standalone, sources)
        for piece in re.findall(r"\S+\s*", answer):
            if self.delay:
                time.sleep(self.delay)
            yield piece


class QwenGenerator:
    """Streaming generator backed by Qwen2.5-7B-Instruct through Transformers."""

    name = "qwen"

    def __init__(self, model_name: str, device: str = "auto", max_new_tokens: int = 480) -> None:
        self.model_name = model_name
        self.device = device
        self.max_new_tokens = max_new_tokens
        self._tokenizer = None
        self._model = None
        self._lock = threading.Lock()

    def _load(self) -> None:
        if self._model is not None:
            return
        with self._lock:
            if self._model is not None:
                return
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            kwargs: dict[str, Any] = {"torch_dtype": "auto"}
            if self.device and self.device != "auto":
                kwargs["device_map"] = self.device
            elif torch.cuda.is_available():
                kwargs["device_map"] = "auto"
            else:
                kwargs["torch_dtype"] = torch.float32
            self._tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self._model = AutoModelForCausalLM.from_pretrained(self.model_name, **kwargs)
            self._model.eval()

    def _input_device(self):
        try:
            return next(self._model.parameters()).device
        except StopIteration:
            return "cpu"

    def _generate_text(self, messages: list[dict[str, str]], max_new_tokens: int) -> str:
        self._load()
        import torch

        prompt = self._tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self._tokenizer([prompt], return_tensors="pt").to(self._input_device())
        with torch.no_grad():
            output = self._model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=self._tokenizer.eos_token_id,
            )
        generated = output[0][inputs["input_ids"].shape[1] :]
        return self._tokenizer.decode(generated, skip_special_tokens=True).strip()

    def rewrite_question(self, question: str, history: Sequence[dict[str, Any]]) -> str:
        if not is_followup_question(question, history):
            return question
        messages = [
            {
                "role": "system",
                "content": (
                    "أنت تعيد صياغة أسئلة المتابعة في محادثة. حوّل سؤال المستخدم الأخير إلى سؤال "
                    "واحد مستقل ومكتمل المعنى يمكن فهمه دون قراءة المحادثة. حافظ على لغة سؤال "
                    "المستخدم الأخير كما هي (العربية، الدارجة، الإنجليزية، الفرنسية أو غيرها) "
                    "وعلى أسماء الأعلام كما هي. أعد السؤال المستقل فقط دون شرح أو مقدمات."
                ),
            },
            {
                "role": "user",
                "content": f"المحادثة السابقة:\n{_history_text(history)}\n\nالسؤال الجديد: {question}\n\nالسؤال المستقل:",
            },
        ]
        try:
            rewritten = self._generate_text(messages, max_new_tokens=96)
        except Exception:
            return heuristic_rewrite(question, history)
        rewritten = rewritten.strip().strip('"«»').splitlines()[0].strip()
        if not rewritten or len(rewritten) > 400:
            return heuristic_rewrite(question, history)
        return rewritten

    def build_messages(
        self,
        question: str,
        sources: Sequence[dict[str, Any]],
        history: Sequence[dict[str, Any]] | None = None,
    ) -> list[dict[str, str]]:
        context = build_context(sources)
        user_prompt = (
            "المقاطع المسترجعة من ويكيبيديا العربية:\n"
            f"{context}\n\n"
            f"سؤال المستخدم: {question}\n\n"
            "أجب عن السؤال بالعربية إن كان بالعربية أو بالدارجة، وباللغة نفسها التي كُتب بها السؤال "
            "إن كان بلغة أخرى، اعتماداً على المقاطع أعلاه فقط، مع وضع أرقام المصادر بين معقوفتين."
        )
        messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
        for message in list(history or [])[-4:]:
            role = message.get("role")
            content = str(message.get("content", "")).strip()
            if role in {"user", "assistant"} and content:
                messages.append({"role": role, "content": truncate(content, 1200)})
        messages.append({"role": "user", "content": user_prompt})
        return messages

    def stream(
        self,
        question: str,
        standalone: str,
        sources: Sequence[dict[str, Any]],
        history: Sequence[dict[str, Any]] | None = None,
    ) -> Iterator[str]:
        self._load()
        import torch
        from transformers import TextIteratorStreamer

        messages = self.build_messages(question, sources, history)
        prompt = self._tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self._tokenizer([prompt], return_tensors="pt").to(self._input_device())
        streamer = TextIteratorStreamer(
            self._tokenizer, skip_prompt=True, skip_special_tokens=True, timeout=180.0
        )
        generation_kwargs = {
            **inputs,
            "streamer": streamer,
            "max_new_tokens": self.max_new_tokens,
            "do_sample": False,
            "pad_token_id": self._tokenizer.eos_token_id,
        }
        error_box: queue.Queue[BaseException] = queue.Queue()

        def _run() -> None:
            try:
                with torch.no_grad():
                    self._model.generate(**generation_kwargs)
            except BaseException as exc:  # noqa: BLE001 - forwarded to the streaming consumer
                error_box.put(exc)
                try:
                    streamer.end()
                except Exception:
                    pass

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()
        try:
            for chunk in streamer:
                if chunk:
                    yield chunk
        finally:
            thread.join(timeout=5)
        if not error_box.empty():
            raise error_box.get()

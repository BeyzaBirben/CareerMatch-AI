from dataclasses import dataclass, field
from typing import Literal

from careermatch.matching.embeddings.backend import Tokenizer
from careermatch.matching.embeddings.config import EmbeddingConfig
from careermatch.matching.embeddings.exceptions import EmbeddingError, EmbeddingErrorCode
from careermatch.matching.embeddings.preprocessing import prepare_semantic_text


@dataclass(frozen=True)
class DocumentChunks:
    inputs: tuple[str, ...] = field(repr=False)
    token_counts: tuple[int, ...]


def chunk_document(
    text: str,
    tokenizer: Tokenizer,
    config: EmbeddingConfig,
    *,
    kind: Literal["query", "passage"],
) -> DocumentChunks:
    if kind not in ("query", "passage"):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_INPUT)
    text = prepare_semantic_text(text, max_characters=config.max_text_characters)
    prefix = kind + ": "
    try:
        overhead = len(
            tokenizer(prefix, add_special_tokens=True, truncation=False, verbose=False)["input_ids"]
        )
        if config.chunk_token_limit + overhead > config.max_sequence_length:
            raise EmbeddingError(EmbeddingErrorCode.INVALID_CONFIG)
        tokenized = tokenizer(
            text,
            add_special_tokens=False,
            return_offsets_mapping=True,
            truncation=False,
            verbose=False,
        )
        offsets = tokenized["offset_mapping"]
        if (
            not offsets
            or len(offsets) != len(tokenized["input_ids"])
            or any(not 0 <= left < right <= len(text) for left, right in offsets)
        ):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_INPUT)
        chunks, counts, seen = [], [], set()
        start, windows = 0, 0
        while start < len(offsets):
            windows += 1
            if windows > config.max_chunks_per_document:
                raise EmbeddingError(EmbeddingErrorCode.RESOURCE_LIMIT)
            end = min(start + config.chunk_token_limit, len(offsets))
            if end < len(offsets):
                lower = start + max(config.chunk_token_limit // 2, config.chunk_overlap_tokens + 1)
                boundaries = [
                    position
                    for position in range(lower, end + 1)
                    if "\n" in text[offsets[position - 1][1] : offsets[position][0]]
                    or text[offsets[position - 1][1] - 1] in ".!?"
                ]
                if boundaries:
                    end = boundaries[-1]
            while end > start:
                value = prefix + text[offsets[start][0] : offsets[end - 1][1]].strip()
                length = len(
                    tokenizer(value, add_special_tokens=True, truncation=False, verbose=False)[
                        "input_ids"
                    ]
                )
                if length <= config.max_sequence_length:
                    break
                end -= 1
            if end <= start:
                raise EmbeddingError(EmbeddingErrorCode.INVALID_CONFIG)
            if value not in seen:
                chunks.append(value)
                counts.append(length)
                seen.add(value)
            if end == len(offsets):
                break
            start = max(start + 1, end - config.chunk_overlap_tokens)
        if not chunks:
            raise EmbeddingError(EmbeddingErrorCode.INSUFFICIENT_TEXT)
        return DocumentChunks(tuple(chunks), tuple(counts))
    except EmbeddingError:
        raise
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_INPUT) from None

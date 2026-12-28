import re

MAX_CHUNK_CHARS = 260

def split_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """Split at sentence endings when possible; never return empty chunks."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    # Keep sentence punctuation attached to its sentence.
    sentences = re.split(r"(?<=[.!?।؟])\s+", text)
    chunks, current = [], ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(sentence) > max_chars:
            words = sentence.split(" ")
            piece = ""
            for word in words:
                candidate = f"{piece} {word}".strip()
                if len(candidate) > max_chars and piece:
                    if current:
                        chunks.append(current)
                        current = ""
                    chunks.append(piece)
                    piece = word
                else:
                    piece = candidate
            if piece:
                if current and len(current) + 1 + len(piece) <= max_chars:
                    current = f"{current} {piece}"
                else:
                    if current:
                        chunks.append(current)
                    current = piece
            continue
        candidate = f"{current} {sentence}".strip()
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = sentence
    if current:
        chunks.append(current)
    return chunks

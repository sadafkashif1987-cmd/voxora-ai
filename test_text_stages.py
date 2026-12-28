from backend.text_splitter import split_text

def run_stage(char_count):
    source = ("This is a sentence for checking long text processing. " * (char_count // 54 + 2))[:char_count]
    chunks = split_text(source)
    assert chunks, f"No chunks generated for {char_count}"
    assert all(0 < len(chunk) <= 260 for chunk in chunks)
    rebuilt = " ".join(chunks)
    assert rebuilt == source.strip()
    print(f"PASS: {char_count:,} chars -> {len(chunks)} chunks; largest chunk {max(map(len, chunks))} chars")

if __name__ == "__main__":
    for size in (500, 5_000, 100_000):
        run_stage(size)

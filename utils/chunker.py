from langchain_text_splitters import RecursiveCharacterTextSplitter

def chunk_text(text: str) -> list[str]:
    """
    Split a long text into overlapping chunks.
    
    chunk_size=800   — each chunk is max 800 characters
    chunk_overlap=100 — each chunk shares 100 chars with the previous one
                        so context is not lost at boundaries
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=100,
        separators=["\n\n", "\n", ".", " "]
        # tries to split at paragraph breaks first,
        # then line breaks, then sentences, then words
        # this keeps chunks semantically meaningful
    )

    chunks = splitter.split_text(text)
    return chunks
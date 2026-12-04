from langchain_text_splitters import RecursiveCharacterTextSplitter

_splitter = RecursiveCharacterTextSplitter(chunk_size=1500, chunk_overlap=150)
def chunk_documents(docs: list[dict]):
    chunks = []
    for d in docs:
        chunks.extend(
            _splitter.create_documents(
                [d["text"]],
                metadatas=[{"url": d["url"], "title": d["title"]}],
            )
        )
    return chunks
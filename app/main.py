import os
from typing import List, Optional

from fastapi import FastAPI
from pydantic import BaseModel
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_chroma import Chroma

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
DATA_DIR = os.path.join(PROJECT_DIR, "data")
DEFAULT_PDF = os.path.join(DATA_DIR, "资本论.pdf")
CHROMA_DIR = os.path.join(PROJECT_DIR, "chroma_db")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "capital_book")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-4o-mini")
API_KEY = os.getenv("OPENAI_API_KEY", "")
BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.zhizengzeng.com/v1")
TOP_K = int(os.getenv("TOP_K", "3"))

app = FastAPI(title="Simple RAG Agent", version="1.0.0")


def get_embeddings() -> OpenAIEmbeddings:
    if not API_KEY:
        raise ValueError("OPENAI_API_KEY 未配置")
    return OpenAIEmbeddings(
        model=EMBEDDING_MODEL,
        api_key=API_KEY,
        base_url=BASE_URL,
    )


def get_llm() -> ChatOpenAI:
    if not API_KEY:
        raise ValueError("OPENAI_API_KEY 未配置")
    return ChatOpenAI(
        model=CHAT_MODEL,
        api_key=API_KEY,
        base_url=BASE_URL,
        temperature=0,
    )


def get_vectorstore() -> Chroma:
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=CHROMA_DIR,
    )


class AskRequest(BaseModel):
    question: str
    k: Optional[int] = None


class BuildRequest(BaseModel):
    pdf_path: Optional[str] = None
    start_page: int = 0
    end_page: Optional[int] = None
    chunk_size: int = 800
    chunk_overlap: int = 100


@app.get("/")
def root():
    return {
        "message": "RAG Agent is running",
        "endpoints": ["GET /health", "POST /build", "POST /retrieve", "POST /ask"],
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "pdf_exists": os.path.exists(DEFAULT_PDF),
        "chroma_exists": os.path.exists(CHROMA_DIR),
        "collection_name": COLLECTION_NAME,
    }


@app.post("/build")
def build_index(req: BuildRequest):
    pdf_path = req.pdf_path or DEFAULT_PDF
    if not os.path.exists(pdf_path):
        return {"ok": False, "error": f"PDF 不存在: {pdf_path}"}

    loader = PyPDFLoader(pdf_path)
    documents = loader.load()

    start = max(req.start_page, 0)
    end = req.end_page if req.end_page is not None else len(documents)
    documents = documents[start:end]

    for doc in documents:
        doc.page_content = doc.page_content.replace("\n", " ")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=req.chunk_size,
        chunk_overlap=req.chunk_overlap,
        separators=["\n\n", "\n", "。", "；", "，", ".", " ", ""],
    )
    docs = splitter.split_documents(documents)

    db = get_vectorstore()
    db.add_documents(docs)

    return {
        "ok": True,
        "pdf_path": pdf_path,
        "pages_loaded": len(documents),
        "chunks": len(docs),
        "message": "索引构建完成",
    }


@app.post("/retrieve")
def retrieve(req: AskRequest):
    db = get_vectorstore()
    k = req.k or TOP_K
    results = db.similarity_search(req.question, k=k)
    return {
        "ok": True,
        "question": req.question,
        "matches": [
            {
                "content": r.page_content,
                "metadata": r.metadata,
            }
            for r in results
        ],
    }


@app.post("/ask")
def ask(req: AskRequest):
    db = get_vectorstore()
    llm = get_llm()
    k = req.k or TOP_K
    results = db.similarity_search(req.question, k=k)
    context_blocks: List[str] = []
    sources = []

    for idx, r in enumerate(results, start=1):
        context_blocks.append(f"[片段{idx}] {r.page_content}")
        sources.append(r.metadata)

    context = "\n\n".join(context_blocks)

    prompt = f"""
你是一个简单的RAG问答助手。
请严格根据给定材料回答，不要编造。
如果材料里没有明确答案，就回答：文档中未明确提到。

材料：
{context}

问题：
{req.question}
"""

    answer = llm.invoke(prompt)
    return {
        "ok": True,
        "question": req.question,
        "answer": answer.content,
        "sources": sources,
    }

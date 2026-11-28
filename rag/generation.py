"""Generation: OpenAI chat model answers the question grounded in retrieved chunks."""

from pathlib import Path

from langchain_core.documents import Document
from langchain_core.messages import BaseMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI

from rag.config import Settings

SYSTEM_PROMPT = (
    "You are a helpful assistant. Answer the user's question using ONLY the context "
    "provided. If the context does not contain the answer, say you don't know. "
    "Cite the sources you used by their [number] labels."
)

PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        MessagesPlaceholder("history"),
        ("human", "Context:\n{context}\n\nQuestion: {question}"),
    ]
)


def format_context(docs: list[Document]) -> str:
    blocks = []
    for i, doc in enumerate(docs, start=1):
        source = Path(doc.metadata.get("source", "unknown")).name
        blocks.append(f"[{i}] (source: {source})\n{doc.page_content}")
    return "\n\n".join(blocks)


class Generator:
    def __init__(self, settings: Settings):
        llm = ChatOpenAI(
            model=settings.chat_model,
            temperature=settings.temperature,
            api_key=settings.openai_api_key,
        )
        self._chain = PROMPT | llm | StrOutputParser()

    def answer(
        self,
        question: str,
        docs: list[Document],
        history: list[BaseMessage] | None = None,
    ) -> str:
        return self._chain.invoke(
            {
                "context": format_context(docs) or "(no relevant context found)",
                "question": question,
                "history": history or [],
            }
        )

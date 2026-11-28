"""Entry point: index a documents folder, then chat with it in the terminal.

Usage:
    uv run python main.py docs/
    uv run python main.py docs/ --top-k 6
    uv run python main.py docs/ --ingest-only

Or from Python:
    from main import run_chatbot
    run_chatbot("docs/")
"""

import argparse
import logging

from rag.config import Settings
from rag.pipeline import RAGPipeline

EXIT_COMMANDS = {"exit", "quit", "q"}


def chat_loop(pipeline: RAGPipeline) -> None:
    print("Ask a question about your documents. Type 'exit' to quit.")
    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not question:
            continue
        if question.lower() in EXIT_COMMANDS:
            break

        answer = pipeline.ask(question)
        print(f"\nBot: {answer.text}")
        if answer.sources:
            print("\nSources:")
            for i, (doc, score) in enumerate(answer.sources, start=1):
                source = doc.metadata.get("source", "unknown")
                page = doc.metadata.get("page")
                location = f"{source} (page {page + 1})" if page is not None else source
                print(f"  [{i}] {location}  distance={score:.3f}")


def run_chatbot(docs_path: str, ingest_only: bool = False, **overrides) -> None:
    """Index `docs_path` and start the chat loop. `overrides` are Settings fields, e.g. top_k=6."""
    settings = Settings.from_env(**overrides)
    pipeline = RAGPipeline(settings)

    print(f"Indexing documents from {docs_path} ...")
    report = pipeline.ingest(docs_path)
    print(
        f"Indexed {report.files_indexed} new/changed file(s) "
        f"({report.chunks_added} chunk(s)), skipped {report.files_skipped} unchanged, "
        f"removed {report.files_removed} deleted."
    )

    if ingest_only:
        return
    chat_loop(pipeline)


def main() -> None:
    parser = argparse.ArgumentParser(description="Chat with your documents (RAG).")
    parser.add_argument("docs", help="Folder containing .pdf, .txt, .md and .csv files")
    parser.add_argument("--top-k", type=int, default=None, help="Chunks to retrieve per question")
    parser.add_argument("--ingest-only", action="store_true", help="Index documents and exit")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show loader/indexing logs")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    run_chatbot(args.docs, ingest_only=args.ingest_only, top_k=args.top_k)


if __name__ == "__main__":
    main()

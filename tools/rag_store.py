import os

from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader

from langchain_text_splitters import RecursiveCharacterTextSplitter

from langchain_huggingface import HuggingFaceEmbeddings

from langchain_community.vectorstores import FAISS


DOCS_DIR = Path("knowledge_docs")

INDEX_DIR = "vectorstore/faiss_deliveryiq"


def get_embeddings():

    return HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )


def build_index():

    documents = []

    for pdf in DOCS_DIR.glob("*.pdf"):

        loader = PyPDFLoader(str(pdf))

        pages = loader.load()

        for page in pages:
            page.metadata["source"] = pdf.name

        documents.extend(pages)

    if not documents:
        raise ValueError("No business PDFs found")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=900,
        chunk_overlap=150
    )

    chunks = splitter.split_documents(documents)

    embeddings = get_embeddings()

    vectorstore = FAISS.from_documents(
        chunks,
        embeddings
    )

    os.makedirs("vectorstore", exist_ok=True)

    vectorstore.save_local(INDEX_DIR)

    print("FAISS index created successfully")


def retrieve_documents(question, k=4):

    if not os.path.exists(INDEX_DIR):
        raise FileNotFoundError("Build the FAISS index first")

    embeddings = get_embeddings()

    vectorstore = FAISS.load_local(
        INDEX_DIR,
        embeddings,
        allow_dangerous_deserialization=True
    )

    docs = vectorstore.similarity_search(
        question,
        k=k
    )

    context = []
    sources = []

    for doc in docs:

        source = doc.metadata.get("source", "Unknown")
        page = doc.metadata.get("page", 0) + 1

        context.append(
            f"Source: {source}, Page: {page}\n"
            f"{doc.page_content}"
        )

        sources.append({
            "document": source,
            "page": page
        })

    return "\n\n".join(context), sources
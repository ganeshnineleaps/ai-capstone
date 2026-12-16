
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

API_KEY = os.getenv("OPENROUTER_API_KEY")
MODEL_NAME = os.getenv("OPENROUTER_MODEL", "openrouter/free")

if not API_KEY:
    raise ValueError("OPENROUTER_API_KEY is missing in .env")

llm = ChatOpenAI(
    model=MODEL_NAME,
    base_url="https://openrouter.ai/api/v1",
    api_key=API_KEY,
    temperature=0.1,
    max_retries=2,
    timeout=120
)

print("LLM Provider: OpenRouter")
print(f"LLM Model: {MODEL_NAME}")

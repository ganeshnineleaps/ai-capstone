import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

PROVIDER = os.getenv("LLM_PROVIDER", "groq").lower()

if PROVIDER == "groq":

    API_KEY = os.getenv("GROQ_API_KEY")
    BASE_URL = "https://api.groq.com/openai/v1"

    MODEL_NAME = os.getenv(
        "GROQ_MODEL",
        "openai/gpt-oss-120b"
    )

elif PROVIDER == "openrouter":

    API_KEY = os.getenv("OPENROUTER_API_KEY")
    BASE_URL = "https://openrouter.ai/api/v1"

    MODEL_NAME = os.getenv(
        "OPENROUTER_MODEL"
    )

else:
    raise ValueError(
        "LLM_PROVIDER must be groq or openrouter"
    )

if not API_KEY:
    raise ValueError(
        f"API key missing for {PROVIDER}"
    )

if not MODEL_NAME:
    raise ValueError(
        f"Model name missing for {PROVIDER}"
    )

# Single central LLM instance
llm = ChatOpenAI(
    model=MODEL_NAME,
    base_url=BASE_URL,
    api_key=API_KEY,
    temperature=0.1,
    max_retries=2,
    timeout=120
)

print(f"LLM Provider: {PROVIDER}")
print(f"LLM Model: {MODEL_NAME}")
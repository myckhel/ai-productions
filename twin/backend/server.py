import json
import os
import uuid
from datetime import datetime
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel

from context import prompt

load_dotenv(override=True)

BASE_DIR = Path(__file__).resolve().parent
USE_S3 = os.getenv("USE_S3", "false").lower() == "true"
S3_BUCKET = os.getenv("S3_BUCKET", "")


def resolve_memory_dir() -> Path | None:
    if USE_S3:
        return None

    default_path = "/tmp/memory" if os.getenv("AWS_LAMBDA_FUNCTION_NAME") else "../memory"
    raw_path = os.getenv("MEMORY_DIR", default_path)
    memory_path = Path(raw_path)
    if not memory_path.is_absolute():
        memory_path = (BASE_DIR / raw_path).resolve()
    memory_path.mkdir(parents=True, exist_ok=True)
    return memory_path


MEMORY_DIR = resolve_memory_dir()

app = FastAPI()

origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"), base_url=os.getenv("OPENAI_API_BASE_URL"))
s3_client = boto3.client("s3") if USE_S3 else None


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class ChatResponse(BaseModel):
    response: str
    session_id: str


class Message(BaseModel):
    role: str
    content: str
    timestamp: str


def get_memory_path(session_id: str) -> str:
    return f"{session_id}.json"


def load_conversation(session_id: str) -> list[dict[str, str]]:
    if USE_S3:
        try:
            assert s3_client is not None
            response = s3_client.get_object(Bucket=S3_BUCKET, Key=get_memory_path(session_id))
            return json.loads(response["Body"].read().decode("utf-8"))
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "NoSuchKey":
                return []
            raise

    assert MEMORY_DIR is not None
    file_path = MEMORY_DIR / get_memory_path(session_id)
    if file_path.exists():
        with file_path.open("r", encoding="utf-8") as file:
            return json.load(file)
    return []


def save_conversation(session_id: str, messages: list[dict[str, str]]) -> None:
    if USE_S3:
        assert s3_client is not None
        s3_client.put_object(
            Bucket=S3_BUCKET,
            Key=get_memory_path(session_id),
            Body=json.dumps(messages, indent=2),
            ContentType="application/json",
        )
        return

    assert MEMORY_DIR is not None
    file_path = MEMORY_DIR / get_memory_path(session_id)
    with file_path.open("w", encoding="utf-8") as file:
        json.dump(messages, file, indent=2)


@app.get("/")
async def root() -> dict[str, str | bool]:
    return {
        "message": "AI Digital Twin API",
        "memory_enabled": True,
        "storage": "S3" if USE_S3 else "local",
    }


@app.get("/health")
async def health_check() -> dict[str, str | bool]:
    return {"status": "healthy", "use_s3": USE_S3}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        session_id = request.session_id or str(uuid.uuid4())
        conversation = load_conversation(session_id)

        messages = [{"role": "system", "content": prompt()}]
        for message in conversation[-10:]:
            messages.append({"role": message["role"], "content": message["content"]})
        messages.append({"role": "user", "content": request.message})

        response = client.chat.completions.create(model="gpt-4o-mini", messages=messages)
        assistant_response = response.choices[0].message.content or ""

        conversation.append(
            {
                "role": "user",
                "content": request.message,
                "timestamp": datetime.now().isoformat(),
            }
        )
        conversation.append(
            {
                "role": "assistant",
                "content": assistant_response,
                "timestamp": datetime.now().isoformat(),
            }
        )

        save_conversation(session_id, conversation)
        return ChatResponse(response=assistant_response, session_id=session_id)
    except Exception as exc:
        print(f"Error in chat endpoint: {exc}")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/conversation/{session_id}")
async def get_conversation(session_id: str) -> dict[str, str | list[dict[str, str]]]:
    try:
        conversation = load_conversation(session_id)
        return {"session_id": session_id, "messages": conversation}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
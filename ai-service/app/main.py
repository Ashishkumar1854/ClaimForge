from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes import analyze

import os

app = FastAPI()

api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("OPENAI_API_KEY_1")
print(f"OPENAI_API_KEY present: {api_key is not None}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analyze.router)

@app.get("/health")
def health():
    return {"status": "ok"}

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.routes import upload, files, chat, file_search

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router)
app.include_router(files.router)
app.include_router(chat.router)
app.include_router(file_search.router)


@app.get("/")
async def root():
    return {"name": settings.app_name, "status": "running"}


@app.get("/health")
async def health():
    return {"status": "ok"}

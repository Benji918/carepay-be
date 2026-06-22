from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.core.database import init_db, close_db
from app.core.redis import close_redis
from app.modules.auth.router import router as auth_router
from app.modules.hospitals.router import router as hospitals_router
from app.modules.patients.router import router as patients_router
from app.modules.payments.router import router as payments_router
from app.modules.payments.webhook import router as webhook_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await close_db()
    await close_redis()


app = FastAPI(
    title="CarePay API",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(hospitals_router)
app.include_router(patients_router)
app.include_router(payments_router)
app.include_router(webhook_router)


@app.get("/health")
async def health():
    return {"status": "ok"}

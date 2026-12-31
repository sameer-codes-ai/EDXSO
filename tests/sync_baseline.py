from asyncio import sleep

from fastapi import FastAPI

from app.settings import GENERATION_SECONDS

app = FastAPI()


@app.post("/api/generate")
async def synchronous_generation():
    await sleep(GENERATION_SECONDS)
    return {"status": "succeeded"}

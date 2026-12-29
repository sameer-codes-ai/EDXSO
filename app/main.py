from fastapi import FastAPI

app= FastAPI(
    title="Secure AI Video Studio",
    version="1.0.0.0"
)

@app.get("/")

def home():
    return {
        "message":"AI Video Studio API is running"
    }

@app.get("/health")
def health():
    return {
        "status":"healthy"
    }
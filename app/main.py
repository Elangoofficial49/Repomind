from fastapi import FastAPI

app = FastAPI(title="RepoMind")


@app.get("/health")
def health():
    return {"status": "ok", "project": "RepoMind"}
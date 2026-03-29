from fastapi import FastAPI

app = FastAPI()

@app.get("/health")
def read_root():
    return {"status": "healthy", "service_name": "envelope-validator", "version": "0.1.0"}
from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def home():
    return {"status": "Zolandia Bank API is online"}


@app.get("/test")
def get_test_byte():
    return {"value": "00001011"}

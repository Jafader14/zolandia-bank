from fastapi import FastAPI, Request
from pydantic import BaseModel

app = FastAPI()


# Define the expected JSON structure from the HTTP Transmitter
class TransmitterPayload(BaseModel):
    value: str


# Store the last received byte in memory so we can inspect it
last_received_byte = "00000000"


@app.get("/test")
def get_test_byte():
    return {"value": "00001011"}


@app.post("/post-test")
async def receive_post_byte(payload: TransmitterPayload, request: Request):
    global last_received_byte
    last_received_byte = payload.value
    print(f"Received POST from Roblox: {payload.value}")
    print(f"Headers: {dict(request.headers)}")
    # Return the inverted bits or echo back so [8-bit Received POST] updates!
    return {"value": payload.value}


@app.get("/last-post")
def check_last_post():
    return {"last_received_from_roblox": last_received_byte}

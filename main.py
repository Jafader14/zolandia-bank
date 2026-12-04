from fastapi import FastAPI, Request

app = FastAPI()

last_raw_post = "Nothing received yet"


@app.get("/test")
def get_test_byte():
    return {"value": "00001011"}


@app.post("/post-test")
async def receive_post_byte(request: Request):
    global last_raw_post
    raw_bytes = await request.body()
    last_raw_post = raw_bytes.decode("utf-8", errors="replace")
    print(f"RAW POST FROM ROBLOX: {last_raw_post}")
    return {"value": "01010101"}


@app.get("/last-post")
def check_last_post():
    return {"raw_body_from_roblox": last_raw_post}

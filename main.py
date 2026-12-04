from fastapi import FastAPI, Request

app = FastAPI()

last_headers = {}


@app.get("/header-test")
def test_headers(request: Request):
    global last_headers
    last_headers = dict(request.headers)

    # HTTP headers are always lowercased by FastAPI/Uvicorn
    byte_select = request.headers.get("byte")

    if byte_select == "0":
        return {"value": "11110000"}  # Test High Byte (240)
    elif byte_select == "1":
        return {"value": "00001111"}  # Test Low Byte (15)
    else:
        return {"value": "10101010"}  # Fallback if header wasn't recognized


@app.get("/debug-headers")
def debug_headers():
    return {"received_headers": last_headers}

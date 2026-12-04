from fastapi import FastAPI, Request

app = FastAPI()


def decimal_to_16bit_bytes(value: float) -> tuple[str, str]:
    """Multiplies value by 100 and splits into (high_byte, low_byte) 8-bit MSB binary strings."""
    scaled_int = round(value * 100)

    # Clamp to valid unsigned 16-bit range (0 to 65535 -> 0.00 to 655.35)
    scaled_int = max(0, min(65535, scaled_int))

    bits_16 = f"{scaled_int:016b}"
    high_byte = bits_16[:8]  # Left 8 bits (MSB)
    low_byte = bits_16[8:]  # Right 8 bits (LSB)
    return high_byte, low_byte


@app.get("/fixed16")
def get_fixed16(request: Request):
    # Test value: 12.75 -> 1275 -> high: 00000100 (4), low: 11111011 (251)
    test_number = 12.75
    high_byte, low_byte = decimal_to_16bit_bytes(test_number)

    byte_select = request.headers.get("byte")
    if byte_select == "0":
        return {"value": high_byte}
    elif byte_select == "1":
        return {"value": low_byte}
    else:
        return {"value": "00000000"}

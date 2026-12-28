# The Lab's SHA-256 of a JSON value, computed again inside the world so that an answer can be checked here.

def number_text(x):
    if x == 0:
        return "0"
    text = str(float(x))
    if "e" not in text:
        return text[:-2] if text.endswith(".0") else text
    sign = "-" if x < 0 else ""
    parts = (text[1:] if x < 0 else text).split("e")
    halves = parts[0].split(".")
    fraction = halves[1] if len(halves) > 1 else ""
    digits = (halves[0] + fraction).rstrip("0")
    point = int(parts[1]) + len(halves[0])
    if len(digits) <= point and point <= 21:
        return sign + digits + "0" * (point - len(digits))
    if 0 < point and point <= 21:
        return sign + digits[:point] + "." + digits[point:]
    if -6 < point and point <= 0:
        return sign + "0." + "0" * (0 - point) + digits
    tail = "." + digits[1:] if len(digits) > 1 else ""
    return sign + digits[0] + tail + "e" + ("+" if point > 0 else "-") + str(abs(point - 1))

def canonical(x):
    if x is None:
        return "null"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, str):
        return '"' + x + '"'
    if isinstance(x, int) or isinstance(x, float):
        return number_text(x)
    if isinstance(x, dict):
        return "{" + ",".join(['"' + k + '":' + canonical(x[k]) for k in sorted(x)]) + "}"
    return "[" + ",".join([canonical(v) for v in x]) + "]"

def digest(x):
    return sha256(canonical(x))

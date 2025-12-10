from datetime import timedelta


def safe_get(data, path, default=None):
    """Безпечне отримання вкладених значень з словника."""
    keys = path.split(".")
    for key in keys:
        if not isinstance(data, dict):
            return default
        data = data.get(key)
        if data is None:
            return default
    return data


def total_minutes(td: timedelta) -> float:
    return td.total_seconds() / 60


async def send_long_message(message, text, chunk_size=4000):
    for i in range(0, len(text), chunk_size):
        await message.answer(text[i:i+chunk_size])

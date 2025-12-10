from typing import Optional, Dict, Any

import aiohttp, os
from dotenv import load_dotenv

load_dotenv()


class AIClient:
    def __init__(self, base_url: str, headers: Dict[str, str]):
        self.base_url = base_url
        self.headers = headers

    async def _post_json(
            self,
            endpoint: str,
            payload: Dict[str, Any],
            *,
            return_key: Optional[str] = None,
    ) -> Any:
        """🔹 Внутрішній метод для безпечного POST-запиту з JSON-тілом"""
        url = f"{self.base_url}{endpoint}"

        async with aiohttp.ClientSession() as session:
            try:
                async with session.post(url, headers=self.headers, json=payload) as response:
                    data = await response.json(content_type=None)  # гнучка обробка JSON

                    if response.status != 200:
                        error_msg = data.get("message", f"HTTP {response.status}")
                        print(f"⚠️ Помилка POST-запиту {url}: {error_msg}")
                        return {"error": error_msg}

                    # Якщо потрібно одразу повернути конкретне поле
                    if return_key and return_key in data:
                        return data[return_key]

                    return data
            except aiohttp.ClientError as e:
                print(f"❌ Помилка з'єднання: {e}")
                return {"error": str(e)}
            except Exception as e:
                print(f"❌ Неочікувана помилка: {e}")
                return {"error": str(e)}

    # ---------- GEMINI ----------
    async def get_answer_from_gemini(self, endpoint: str, prompt: str) -> str:
        payload = {
            "contents": [{"parts": [{"text": prompt}]}]
        }

        data = await self._post_json(endpoint, payload)
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, TypeError):
            return data.get("error", "❌ Некоректна відповідь від Gemini")

    # ---------- MISTRAL ----------
    async def get_answer_from_mistral(self, endpoint: str, prompt: str) -> str:
        payload = {
            "model": "mistral-tiny",
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.7,
        }

        data = await self._post_json(endpoint, payload)
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, TypeError):
            return data.get("error", "❌ Некоректна відповідь від Mistral")


client_mistral = AIClient(
    base_url="https://api.mistral.ai",
    headers={
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {os.getenv('MISTRAL_API_KEY')}",
    },
)

client_gemini = AIClient(
    base_url="https://generativelanguage.googleapis.com",
    headers={
        "Content-Type": "application/json",
        "x-goog-api-key": os.getenv('GEMINI_API_KEY'),
    }
)

# class AIHTTPClient:
#     def __init__(self, base_url: str, headers: dict) -> None:
#         self.base_url = base_url
#         self.headers = headers
#
#     async def get_answer_from_mistral(
#             self,
#             endpoint: str,
#             prompt: str,
#             retries: int = 3,
#             delay: int = 2,
#             timeout: int = 20
#     ) -> Optional[str]:
#         """
#         Надсилає запит до Mistral API для отримання відповіді на prompt.
#         Повторює запит при тимчасових помилках або лімітах.
#         """
#         payload = {
#             "model": "mistral-tiny",
#             "messages": [
#                 {"role": "system", "content": "You are a helpful assistant."},
#                 {"role": "user", "content": prompt.strip()},
#             ],
#             "temperature": 0.7,
#         }
#
#         url = f"{self.base_url}{endpoint}"
#
#         for attempt in range(1, retries + 1):
#             try:
#                 async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as session:
#                     async with session.post(url, headers=self.headers, json=payload) as response:
#                         data = await response.json(content_type=None)
#
#                         # ✅ Якщо сервер перевантажений або rate limit
#                         if response.status == 429:
#                             print(f"⚠️ Перевищено ліміт запитів Mistral (спроба {attempt}/{retries}). "
#                                   f"Повтор через {delay}s...")
#                             await asyncio.sleep(delay)
#                             continue
#
#                         # ❌ Якщо будь-яка інша помилка
#                         if response.status >= 400:
#                             msg = data.get("message", f"Помилка: {response.status}")
#                             print(f"❌ Помилка Mistral API [{response.status}]: {msg}")
#                             return msg
#
#                         # ✅ Безпечне отримання відповіді
#                         return (
#                             data.get("choices", [{}])[0]
#                             .get("message", {})
#                             .get("content", "❌ Порожня відповідь від Mistral")
#                         )
#
#             except aiohttp.ClientError as e:
#                 print(f"⚠️ Помилка з'єднання з Mistral: {e} (спроба {attempt}/{retries})")
#                 await asyncio.sleep(delay)
#             except asyncio.TimeoutError:
#                 print(f"⏳ Перевищено час очікування відповіді від Mistral (спроба {attempt}/{retries})")
#                 await asyncio.sleep(delay)
#             except Exception as e:
#                 print(f"❌ Неочікувана помилка при зверненні до Mistral: {e}")
#                 return None
#
#         print("🚫 Не вдалося отримати відповідь від Mistral після кількох спроб.")
#         return None
#
#     async def get_answer_from_gemini(
#             self,
#             endpoint: str,
#             prompt: str,
#             retries: int = 3,
#             delay: int = 2
#     ) -> Optional[str]:
#         """
#         Надсилає запит до Gemini API та повертає текст відповіді.
#         Підтримує повтор при перевищенні ліміту (429) або тимчасовій помилці.
#         """
#         payload = {
#             "contents": [
#                 {"parts": [{"text": prompt.strip()}]}
#             ]
#         }
#
#         url = f"{self.base_url}{endpoint}"
#
#         for attempt in range(1, retries + 1):
#             try:
#                 async with aiohttp.ClientSession() as session:
#                     async with session.post(url, headers=self.headers, json=payload) as response:
#                         if response.status == 429:
#                             print(f"⚠️ Перевищено ліміт запитів (спроба {attempt}/{retries}). Повтор через {delay}s...")
#                             await asyncio.sleep(delay)
#                             continue
#
#                         if response.status >= 400:
#                             err = await response.text()
#                             print(f"❌ Помилка Gemini API ({response.status}): {err}")
#                             return None
#
#                         data = await response.json()
#
#                         # Безпечне отримання тексту відповіді
#                         return (
#                             data.get("candidates", [{}])[0]
#                             .get("content", {})
#                             .get("parts", [{}])[0]
#                             .get("text", "❌ Відповідь порожня")
#                         )
#
#             except aiohttp.ClientError as e:
#                 print(f"⚠️ Помилка з'єднання з Gemini: {e} (спроба {attempt}/{retries})")
#                 await asyncio.sleep(delay)
#             except Exception as e:
#                 print(f"❌ Неочікувана помилка: {e}")
#                 return None
#
#         print("🚫 Не вдалося отримати відповідь після кількох спроб.")
#         return None
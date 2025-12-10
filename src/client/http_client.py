import asyncio
import aiohttp
from dotenv import load_dotenv
from core.settings import LANGUAGES
from utils.utils import safe_get
import os
from typing import Any, Dict

load_dotenv()

class HTTPClient:
    def __init__(self, base_url:str) -> None:
        self.base_url = base_url
        self.headers = {
            'Content-Type': 'application/json',
            "Accept-Language": LANGUAGES[0],
            "Authorization": f"Bearer {os.getenv("FREELANCEHUNT_API_KEY")}"
        }

    async def get_my_projects(self, endpoint:str) -> dict:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}{endpoint}?filter[only_my_skills]=1", headers=self.headers) as response:
                response.raise_for_status()
                return await response.json()

    async def get_full_info_from_projects(self, endpoint: str, page_number: int) -> Dict[str, Any]:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}{endpoint}?page[number]={page_number}", headers=self.headers) as response:
                    response.raise_for_status()
                    json_data = await response.json()
                    projects = json_data.get("data", [])

                    data = [
                        {
                            "id": safe_get(p, "id"),
                            "name": safe_get(p, "attributes.name"),
                            "description": safe_get(p, "attributes.description"),
                            "description_html": safe_get(p, "attributes.description_html"),
                            "bid_count": safe_get(p, "attributes.bid_count"),
                            "budget_amount": safe_get(p, "attributes.budget.amount", 0),
                            "budget_currency": safe_get(p, "attributes.budget.currency", ""),
                            "is_premium": safe_get(p, "attributes.is_premium", False),
                            "is_only_for_plus": safe_get(p, "attributes.is_only_for_plus", False),
                            "employer_id": safe_get(p, "attributes.employer.id"),
                            "employer_first_name": safe_get(p, "attributes.employer.first_name"),
                            "employer_last_name": safe_get(p, "attributes.employer.last_name"),
                            "published_at": safe_get(p, "attributes.published_at"),
                            "expired_at": safe_get(p, "attributes.expired_at"),
                            "comments": safe_get(p, "links.comments", ""),
                            "bids": safe_get(p, "links.bids", []),
                            "link_self": safe_get(p, "links.self.web", []),
                            "query_links": json_data.get("links", []),
                        }
                        for p in projects
                    ]

                    return {"success": True, "data": data}

        except aiohttp.ClientResponseError as e:
            return {"success": False, "error": f"HTTP error {e.status}: {e.message}"}
        except aiohttp.ClientError as e:
            return {"success": False, "error": f"Connection error: {str(e)}"}
        except Exception as e:
            return {"success": False, "error": f"Unexpected error: {str(e)}"}


    async def get_short_info_from_project(self, endpoint: str, page_number: int):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}{endpoint}?page[number]={page_number}",
                                       headers=self.headers) as response:
                    response.raise_for_status()
                    json_data = await response.json()
                    projects = json_data.get("data", [])
                    data = [
                        {
                            "id": safe_get(p, "id"),
                            "name": safe_get(p, "attributes.name"),
                            "description": safe_get(p, "attributes.description"),
                            "description_html": safe_get(p, "attributes.description_html"),
                        }
                        for p in projects
                    ]

                    return {"success": True, "data": data}

        except aiohttp.ClientResponseError as e:
            return {"success": False, "error": f"HTTP error {e.status}: {e.message}"}
        except aiohttp.ClientError as e:
            return {"success": False, "error": f"Connection error: {str(e)}"}
        except Exception as e:
            return {"success": False, "error": f"Unexpected error: {str(e)}"}



    async def get_single_project(self, endpoint:str, project_id:int) -> dict:
        async with aiohttp.ClientSession() as session:
            async with session.get(f'{self.base_url}{endpoint}/{project_id}', headers=self.headers) as response:
                response.raise_for_status()
                data = await response.json()
                return data

    async def create_bid_to_project(
            self,
            project_id: int,
            bid_comment: str,
            days: int,
            amount: int,
            is_hidden: bool = False
    ) -> dict:
        """
        Створює ставку на проєкт Freelancehunt.
        """
        payload = {
            "days": days,
            "safe_type": "employer",
            "budget": {
                "amount": amount,
                "currency": "UAH"
            },
            "comment": bid_comment,
            "is_hidden": is_hidden
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                    f"{self.base_url}/projects/{project_id}/bids",
                    headers=self.headers,
                    json=payload  # тут має бути json, а не payload
            ) as response:
                if response.status != 201:
                    text = await response.text()
                    raise Exception(f"HTTP {response.status}: {text}")
                return await response.json()

    # 🔁 нова універсальна функція повтору запиту
    async def repeat_request(self, func_name: str, interval: int = 15, *args, **kwargs):
        """
        Повторює виклик методу класу через кожні `interval` секунд.
        :param func_name: назва методу (рядком), наприклад "get_my_projects"
        :param interval: інтервал у секундах (за замовчуванням 15)
        :param args, kwargs: аргументи для виклику методу
        """
        if not hasattr(self, func_name):
            raise ValueError(f"Метод '{func_name}' не існує в HTTPClient")

        func = getattr(self, func_name)

        while True:
            try:
                result = await func(*args, **kwargs)
                print(f"[✅] Результат ({func_name}):", result)
            except Exception as e:
                print(f"[❌] Помилка при виклику {func_name}: {e}")

            await asyncio.sleep(interval)



client = HTTPClient(
    base_url="https://api.freelancehunt.com/v2",
)
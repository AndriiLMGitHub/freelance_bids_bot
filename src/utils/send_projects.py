import asyncio
import logging
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from core.settings import TIMEOUT
from client.http_client import client
from core import state

logger = logging.getLogger(__name__)

async def send_projects_periodically(bot: Bot):
    if state.TASK_RUNNING:
        logger.info("send_projects_periodically already running, not starting another.")
        return
    state.TASK_RUNNING = True
    logger.info("Started send_projects_periodically task")

    try:
        while True:
            try:
                data = await client.get_short_info_from_project("/projects", 1)
            except Exception as e:
                logger.exception("HTTP client error while fetching projects: %s", e)
                data = None

            if data and data.get("success"):
                # if no active user — skip sending
                if not state.ACTIVE_USER_ID:
                    logger.debug("No ACTIVE_USER_ID set, skipping send.")
                else:
                    for project in data["data"][:10]:
                        text = (
                            f"🆔 <b>{project.get('id')}</b>\n"
                            f"📦 {project.get('name')}\n"
                            f"📝 { (project.get('description') or '')[:256] }...\n\n"
                        )
                        keyboard = InlineKeyboardMarkup(inline_keyboard=[
                            [InlineKeyboardButton(text="🔍 Детальніше", callback_data=f"project_{project.get('id')}")]
                        ])
                        try:
                            await bot.send_message(state.ACTIVE_USER_ID, text, reply_markup=keyboard)
                        except Exception:
                            logger.exception("Failed to send project message to user %s", state.ACTIVE_USER_ID)
            else:
                logger.warning("No data or unsuccessful response from client: %s", data)

            # sleep
            sleep_time = TIMEOUT.total_seconds() if hasattr(TIMEOUT, "total_seconds") else (TIMEOUT or 10)
            await asyncio.sleep(sleep_time)
    finally:
        state.TASK_RUNNING = False
        logger.info("Stopped send_projects_periodically task")

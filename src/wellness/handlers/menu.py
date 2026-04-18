from __future__ import annotations

from typing import Any

from wellness.handlers.common import ensure_user_id, get_settings
from wellness.handlers.guard import extract_chat_id, owner_only
from wellness.state.store import ensure_state_layout


MENU_PREFIX = "botmenu"

MENU_SECTIONS: dict[str, dict[str, Any]] = {
    "daily": {
        "label": "Daily Core",
        "title": "Daily Core",
        "body": [
            "這是每天最常用的主流程。",
            "",
            "1. /check_in",
            "2. /import_whoop",
            "3. /today",
            "4. /check_out",
            "5. /training_quality",
            "",
            "推薦節奏：早上 check-in + today，晚上 check-out。",
        ],
    },
    "setup": {
        "label": "Setup & Goals",
        "title": "Setup & Goals",
        "body": [
            "這一區負責定義你的基線、目標與優先序。",
            "",
            "- /profile：身高、體重、體脂、基線頻率",
            "- /goal：自然語言或 key=value 更新 active goal",
            "- /goal_menu：按鈕式目標精靈",
            "- /goals：查看目前 goal 摘要",
        ],
    },
    "logging": {
        "label": "Logging",
        "title": "Logging",
        "body": [
            "這一區是日常執行紀錄。",
            "",
            "- /food：飲食紀錄",
            "- /lift：重訓紀錄",
            "- /training_quality：記錄昨天那堂課是有效刺激還是高疲勞低收益",
            "- /note：補充情境，例如疲勞、壓力、聚餐、疼痛",
            "- /block：加時間區塊",
            "- /schedule：看今日行程",
        ],
    },
    "imports": {
        "label": "Imports",
        "title": "Imports",
        "body": [
            "這一區處理外部資料輸入。",
            "",
            "- /import_whoop：目前支援 physiological_cycles + sleeps",
            "- 上傳方式：每份 CSV 的 caption 都寫 /import_whoop",
            "- 建議順序：先 physiological_cycles，再 sleeps，再跑 /today",
        ],
    },
    "security": {
        "label": "Security",
        "title": "Security",
        "body": [
            "這一區是安全控制。",
            "",
            "- /lock：暫時上鎖",
            "- /unlock：解鎖敏感互動",
            "- /panic：進入 panic mode",
            "",
            "這些通常不是日常高頻功能，但需要時很重要。",
        ],
    },
}


@owner_only("menu.view")
async def handle_menu_command(update: Any, context: Any) -> None:
    settings = get_settings(context)
    ensure_state_layout(settings)
    ensure_user_id(update, context)
    text, markup = _render_home()
    await update.message.reply_text(text, reply_markup=markup)


@owner_only("menu.view")
async def handle_menu_callback(update: Any, context: Any) -> None:
    query = getattr(update, "callback_query", None)
    if query is None:
        return
    await query.answer()

    chat_id = extract_chat_id(update)
    if chat_id is None:
        return

    data = getattr(query, "data", "") or ""
    parts = data.split(":")
    if len(parts) < 2 or parts[0] != MENU_PREFIX:
        return

    action = parts[1]
    if action == "home":
        text, markup = _render_home()
        await query.edit_message_text(text, reply_markup=markup)
        return

    if action == "close":
        await query.edit_message_text("已關閉功能選單。之後可以再用 /menu 打開。")
        return

    if action == "section" and len(parts) >= 3:
        section = parts[2]
        if section not in MENU_SECTIONS:
            return
        text, markup = _render_section(section)
        await query.edit_message_text(text, reply_markup=markup)


def _render_home() -> tuple[str, Any]:
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    buttons = [
        [InlineKeyboardButton(MENU_SECTIONS[key]["label"], callback_data=f"{MENU_PREFIX}:section:{key}")]
        for key in ["daily", "setup", "logging", "imports", "security"]
    ]
    buttons.append([InlineKeyboardButton("關閉", callback_data=f"{MENU_PREFIX}:close")])
    text = "\n".join(
        [
            "Lilh 功能選單",
            "你可以從這裡快速看目前 bot 的功能分區。",
            "",
            "最常用的主流程：",
            "1. /check_in",
            "2. /import_whoop",
            "3. /today",
            "4. /check_out",
            "",
            "點下面的分類可以展開看細節。",
        ]
    )
    return text, InlineKeyboardMarkup(buttons)


def _render_section(section: str) -> tuple[str, Any]:
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup

    payload = MENU_SECTIONS[section]
    buttons = [
        [InlineKeyboardButton("回主選單", callback_data=f"{MENU_PREFIX}:home")],
        [InlineKeyboardButton("關閉", callback_data=f"{MENU_PREFIX}:close")],
    ]
    text = "\n".join(
        [
            f"Lilh 功能選單",
            payload["title"],
            "",
            *payload["body"],
        ]
    )
    return text, InlineKeyboardMarkup(buttons)

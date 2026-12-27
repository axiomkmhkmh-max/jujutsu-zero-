"""Entry point: python -m jjk. Connects the screens and starts the bot."""
import asyncio
from . import content, pack1  # register items, dungeons and events (order matters)
from . import app, gacha_ui, market_ui, online_ui, panel_ui, ui4, war

for module in (online_ui, market_ui, war):
    app.router.include_router(module.router)
ui4.install()  # ban check, paging and reroll handlers, full game class
gacha_ui.install()  # rarity draws on registration
panel_ui.install()  # admin panel and activity log channel (after the ban check)
asyncio.run(app.main())

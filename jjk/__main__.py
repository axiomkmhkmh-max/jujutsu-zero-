"""Entry point: python -m jjk. Connects the screens and starts the bot."""
import asyncio
from . import content, pack1  # register items, dungeons and events (order matters)
from . import app, market_ui, online_ui, ui4, war

for module in (online_ui, market_ui, war):
    app.router.include_router(module.router)
ui4.install()  # ban check, paging and reroll handlers, full game class
asyncio.run(app.main())

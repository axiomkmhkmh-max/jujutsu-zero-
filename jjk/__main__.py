"""Entry point: python -m jjk"""
import asyncio

from .app import main

asyncio.run(main())

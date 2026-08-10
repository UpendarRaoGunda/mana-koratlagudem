"""Mana Koratlagudem live social API.

The KGM chat router is installed at package import time so it is available to the
existing FastAPI application without duplicating the service or MongoDB stack.
"""

from fastapi import FastAPI

from .kgm_chat import router as kgm_chat_router


if not getattr(FastAPI, "_kgm_chat_installed", False):
    _original_fastapi_init = FastAPI.__init__

    def _fastapi_init_with_kgm_chat(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        _original_fastapi_init(self, *args, **kwargs)
        self.include_router(kgm_chat_router)

    FastAPI.__init__ = _fastapi_init_with_kgm_chat  # type: ignore[method-assign]
    FastAPI._kgm_chat_installed = True  # type: ignore[attr-defined]

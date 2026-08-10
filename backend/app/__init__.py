"""Mana Koratlagudem live social API.

KGM feature routers are installed when the FastAPI app is created so Village Chat,
the public upload gallery, and Science Cinema can share the existing MongoDB/Render backend.
"""

from fastapi import FastAPI

from .kgm_chat import router as kgm_chat_router
from .kgm_uploads import router as kgm_uploads_router
from .kgm_cinema import router as kgm_cinema_router


if not getattr(FastAPI, "_kgm_features_installed", False):
    _original_fastapi_init = FastAPI.__init__

    def _fastapi_init_with_kgm_features(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        _original_fastapi_init(self, *args, **kwargs)
        self.include_router(kgm_chat_router)
        self.include_router(kgm_uploads_router)
        self.include_router(kgm_cinema_router)

    FastAPI.__init__ = _fastapi_init_with_kgm_features  # type: ignore[method-assign]
    FastAPI._kgm_features_installed = True  # type: ignore[attr-defined]

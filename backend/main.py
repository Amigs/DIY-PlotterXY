# -*- coding: utf-8 -*-
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from core.settings import settings, FONTS_DIR
from routers import misc, gcode_router, mimic_ws, ai

app = FastAPI(title="PlotterXY API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# static fonts
app.mount("/static/fonts", StaticFiles(directory=str(FONTS_DIR)), name="static-fonts")

# Routers
app.include_router(misc.router)
app.include_router(gcode_router.router)
app.include_router(ai.router)
app.include_router(mimic_ws.router)

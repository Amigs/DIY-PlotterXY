# app/routers/ai.py
# -*- coding: utf-8 -*-
from fastapi import APIRouter, HTTPException
from typing import List
from pydantic import BaseModel
import json

from services.openai_client import get_openai
from services.vectorize import image_b64_to_strokes

router = APIRouter(prefix="/ai", tags=["ai"])

SYSTEM_PROMPT1 = (
    "A simple black-and-white line art illustration of `{subject}`, "
    "using clean, bold outlines with minimal details. The design should be "
    "stylized and suitable for a small-scale drawing (30mm max). Focus on "
    "recognizable shapes and avoid shading or complex textures. The lines "
    "must be continuous and easy to trace."
)
SYSTEM_PROMPT = (
    "A line art illustration of `{subject}`, "
    "The design should be stylized and suitable for a small-scale drawing (30mm max). "
)
# ----------  Imagen con IA ----------
class ImageRequest(BaseModel):
    prompt: str
    size: str = "1024x1024" 
    model: str = "dall-e-3"
    style: str = "vivid"
    quality: str = "standard"

class ImageResponse(BaseModel):
    b64: str

@router.post("/generate_image", response_model=ImageResponse)
def generate_image(req: ImageRequest):
    client = get_openai()
    try:
        out = client.images.generate(
            model=req.model,
            prompt= SYSTEM_PROMPT.format(subject=req.prompt),
            n=1,
            style=req.style,
            quality=req.quality,
            response_format="b64_json",
        )
        b64 = out.data[0].b64_json

        return {"b64": b64}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image error: {e}")

# ----------  Vectorizar (imagen b64 -> strokes) ----------
class VectorizeRequest(BaseModel):
    b64: str
    work_mm: float = 35.0
    margin_mm: float = 0.0
    flip_y: bool = False
    blur: int = 3
    canny1: int = 80
    canny2: int = 160
    min_points: int = 30
    simplify_eps_mm: float = 0.10
    resample_step_mm: float = 0.20

class StrokesResponse(BaseModel):
    strokes: List[dict]

@router.post("/vectorize_image", response_model=StrokesResponse)
def vectorize_image(req: VectorizeRequest):
    try:
        strokes = image_b64_to_strokes(
            req.b64,
            work_mm=req.work_mm,
            margin_mm=req.margin_mm,
            flip_y=req.flip_y,
            blur=req.blur,
            canny1=req.canny1,
            canny2=req.canny2,
            min_points=req.min_points,
            simplify_eps_mm=req.simplify_eps_mm,
            resample_step_mm=req.resample_step_mm,
        )
        return {"strokes": strokes}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Vectorize error: {e}")

# ----------  Prompt -> (imagen) -> strokes (wrapper) ----------
class PromptToStrokesRequest(ImageRequest):
    work_mm: float = 35.0
    margin_mm: float = 0.0
    flip_y: bool = False
    blur: int = 3
    canny1: int = 80
    canny2: int = 160
    min_points: int = 30
    simplify_eps_mm: float = 0.10
    resample_step_mm: float = 0.20

@router.post("/prompt_to_strokes", response_model=StrokesResponse)
def prompt_to_strokes(req: PromptToStrokesRequest):
    # 1) Genera imagen (con tu mismo endpoint/cliente)
    img = generate_image(ImageRequest(**req.dict(include={"prompt","size","model","style","quality"})))
    # 2) Vectoriza
    strokes = vectorize_image(VectorizeRequest(
        b64=img["b64"],
        work_mm=req.work_mm,
        margin_mm=req.margin_mm,
        flip_y=req.flip_y,
        blur=req.blur, canny1=req.canny1, canny2=req.canny2,
        min_points=req.min_points, simplify_eps_mm=req.simplify_eps_mm,
        resample_step_mm=req.resample_step_mm
    ))
    return strokes
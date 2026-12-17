from fastapi import APIRouter

from healthcare_care_copilot.api.v1 import admin, documents, feedback, health, intake, match, proposals

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(match.router)
api_router.include_router(intake.router)
api_router.include_router(documents.router)
api_router.include_router(proposals.router)
api_router.include_router(feedback.router)
api_router.include_router(admin.router)
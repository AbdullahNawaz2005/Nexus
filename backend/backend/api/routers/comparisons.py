from fastapi import APIRouter, Request

from backend.schemas.models import ComparisonRequest, ComparisonResult
from backend.services.comparison_service import compare_runs

router = APIRouter(tags=["comparisons"])


@router.post("/comparisons", response_model=ComparisonResult)
def compare(body: ComparisonRequest, request: Request):
    return compare_runs(body, request.app.state.simulations)

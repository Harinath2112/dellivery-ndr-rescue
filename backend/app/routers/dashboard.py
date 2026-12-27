from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.analytics import compute_detailed_analytics, compute_overview_metrics
from app.services.auth import require_dashboard_auth

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"], dependencies=[Depends(require_dashboard_auth)])


@router.get("/overview")
def get_overview(db: Session = Depends(get_db)):
    return compute_overview_metrics(db)


@router.get("/analytics")
def get_analytics(db: Session = Depends(get_db)):
    return compute_detailed_analytics(db)

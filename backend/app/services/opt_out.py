from sqlalchemy.orm import Session
from app.models import OptOut


def is_opted_out(db: Session, *, phone: str = "", awb: str = "") -> bool:
    if phone:
        if db.query(OptOut).filter(OptOut.phone == phone).first():
            return True
    if awb:
        if db.query(OptOut).filter(OptOut.awb == awb).first():
            return True
    return False


def record_opt_out(db: Session, *, phone: str, awb: str, tms_confirmed: bool = False) -> OptOut:
    existing = db.query(OptOut).filter(OptOut.phone == phone).first()
    if existing:
        if tms_confirmed:
            existing.tms_confirmed = True
        if not existing.awb and awb:
            existing.awb = awb
        db.flush()
        return existing

    rec = OptOut(phone=phone, awb=awb, tms_confirmed=tms_confirmed)
    db.add(rec)
    db.flush()
    return rec

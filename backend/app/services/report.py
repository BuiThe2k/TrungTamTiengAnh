from datetime import date
from sqlalchemy import case, extract, func, select
from sqlalchemy.orm import Session, joinedload
from app.domain.enums import ClassStatus, EnrollStatus, StudentStatus, TxType
from app.models.entities import Enrollment, Grade, PaymentTransaction, SchoolClass, Student, Tuition


def _signed_tx_amount():
    return case(
        (PaymentTransaction.tx_type == TxType.PAYMENT, PaymentTransaction.amount),
        else_=-PaymentTransaction.amount,
    )


class ReportService:
    def __init__(self, db: Session):
        self.db = db

    def revenue_monthly(self, year: int) -> list[dict]:
        months = [0.0] * 12
        rows = self.db.execute(
            select(
                extract("month", PaymentTransaction.paid_at).label("m"),
                func.coalesce(func.sum(_signed_tx_amount()), 0),
            )
            .where(extract("year", PaymentTransaction.paid_at) == year)
            .group_by("m")
        ).all()
        for m, total in rows:
            idx = int(m) - 1
            if 0 <= idx < 12:
                months[idx] = float(total or 0)
        return [{"month": i + 1, "revenue": v} for i, v in enumerate(months)]

    def dashboard(self, today: date) -> dict:
        paid_month = self.db.scalar(
            select(func.coalesce(func.sum(_signed_tx_amount()), 0)).where(
                extract("year", PaymentTransaction.paid_at) == today.year,
                extract("month", PaymentTransaction.paid_at) == today.month,
            )
        ) or 0

        net_expr = Tuition.total_amount - func.coalesce(Tuition.discount_amount, 0)
        rem_expr = net_expr - func.coalesce(Tuition.paid_amount, 0)
        totals = self.db.execute(
            select(func.coalesce(func.sum(net_expr), 0), func.coalesce(func.sum(rem_expr), 0))
        ).one()

        overdue_rows = list(
            self.db.scalars(
                select(Tuition)
                .join(Tuition.enrollment)
                .where(
                    Enrollment.status != EnrollStatus.DROPPED,
                    Tuition.due_date < today,
                    rem_expr > 0,
                )
                .options(
                    joinedload(Tuition.enrollment).joinedload(Enrollment.student).joinedload(Student.user),
                    joinedload(Tuition.enrollment).joinedload(Enrollment.klass),
                )
                .order_by(Tuition.due_date)
            )
        )
        overdue = [
            {
                "tuition_id": t.id,
                "student": t.enrollment.student.user.full_name,
                "class": t.enrollment.klass.class_code,
                "remaining": float(t.remaining_balance),
                "due_date": t.due_date.isoformat(),
            }
            for t in overdue_rows
        ]

        counts = dict(
            self.db.execute(
                select(Enrollment.class_id, func.count(Enrollment.id))
                .where(Enrollment.status != EnrollStatus.DROPPED)
                .group_by(Enrollment.class_id)
            ).all()
        )
        classes = list(self.db.scalars(select(SchoolClass).order_by(SchoolClass.id)))
        fill = [
            {"class": c.class_code, "enrolled": int(counts.get(c.id, 0)), "max": c.max_students}
            for c in classes
        ]

        rank_rows = self.db.execute(
            select(Grade.grade_rank, func.count(Grade.id))
            .join(Grade.enrollment)
            .where(Grade.grade_rank.is_not(None), Enrollment.status != EnrollStatus.DROPPED)
            .group_by(Grade.grade_rank)
        ).all()

        active_students = self.db.scalar(
            select(func.count(Student.id)).where(Student.status == StudentStatus.ACTIVE)
        ) or 0
        open_classes = sum(1 for c in classes if c.status != ClassStatus.FINISHED)
        return {
            "revenue_this_month": float(paid_month),
            "total_receivable": float(totals[0] or 0),
            "total_outstanding": float(totals[1] or 0),
            "overdue": overdue,
            "active_students": int(active_students),
            "open_classes": open_classes,
            "class_fill": fill,
            "grade_distribution": {r: int(cnt) for r, cnt in rank_rows},
        }

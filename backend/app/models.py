"""Database tables."""
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    inventory: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    references: Mapped[list["ReferenceView"]] = relationship(back_populates="room", order_by="ReferenceView.view_id")


class ReferenceView(Base):
    __tablename__ = "reference_views"
    __table_args__ = (UniqueConstraint("room_id", "view_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    view_id: Mapped[str] = mapped_column(String(40))
    image_path: Mapped[str] = mapped_column(String(500))
    room: Mapped[Room] = relationship(back_populates="references")


class Inspection(Base):
    __tablename__ = "inspections"
    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    stage: Mapped[str] = mapped_column(String(10))  # before | after
    video_path: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    missing_views: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    keyframes: Mapped[list["Keyframe"]] = relationship(order_by="Keyframe.view_id")
    room: Mapped[Room] = relationship()


class Keyframe(Base):
    __tablename__ = "keyframes"
    id: Mapped[int] = mapped_column(primary_key=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("inspections.id"))
    view_id: Mapped[str] = mapped_column(String(40))
    image_path: Mapped[str] = mapped_column(String(500))
    sharpness: Mapped[float] = mapped_column(Float)


class Comparison(Base):
    __tablename__ = "comparisons"
    id: Mapped[int] = mapped_column(primary_key=True)
    before_id: Mapped[int] = mapped_column(ForeignKey("inspections.id"))
    after_id: Mapped[int] = mapped_column(ForeignKey("inspections.id"))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    reported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # reviews locked after
    before: Mapped[Inspection] = relationship(foreign_keys=[before_id])
    after: Mapped[Inspection] = relationship(foreign_keys=[after_id])
    findings: Mapped[list["FindingRow"]] = relationship(order_by="FindingRow.id")


class FindingRow(Base):
    __tablename__ = "findings"
    id: Mapped[int] = mapped_column(primary_key=True)
    comparison_id: Mapped[int] = mapped_column(ForeignKey("comparisons.id"))
    view_id: Mapped[str] = mapped_column(String(40))
    type: Mapped[str] = mapped_column(String(20))
    label: Mapped[str] = mapped_column(String(60))
    confidence: Mapped[float] = mapped_column(Float)
    severity: Mapped[str | None] = mapped_column(String(10), nullable=True)
    damage_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    box_before: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    box_after: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    review_status: Mapped[str] = mapped_column(String(10), default="pending")
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

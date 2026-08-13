from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database.base import Base


class Vendor(Base):
    __tablename__ = "vendors"

    vendor_id: Mapped[int] = mapped_column(
        SmallInteger,
        primary_key=True,
        autoincrement=False,
    )

    vendor_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
    )

    trips = relationship("TaxiTrip", back_populates="vendor")

    def __repr__(self):
        return f"Vendor(vendor_id={self.vendor_id}, vendor_name='{self.vendor_name}')"


class PaymentType(Base):
    __tablename__ = "payment_types"

    payment_type_id: Mapped[int] = mapped_column(
        SmallInteger,
        primary_key=True,
        autoincrement=False,
    )

    payment_name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
    )

    trips = relationship("TaxiTrip", back_populates="payment_type")


class RateCode(Base):
    __tablename__ = "rate_codes"

    rate_code_id: Mapped[int] = mapped_column(
        SmallInteger,
        primary_key=True,
        autoincrement=False,
    )

    rate_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        unique=True,
    )

    trips = relationship("TaxiTrip", back_populates="rate_code")


class Location(Base):
    __tablename__ = "locations"

    location_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=False,
    )

    borough: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    zone: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    service_zone: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )


class TaxiTrip(Base):
    __tablename__ = "taxi_trips"

    trip_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    vendor_id: Mapped[int] = mapped_column(
        ForeignKey("vendors.vendor_id"),
        nullable=False,
    )

    pickup_datetime: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )

    dropoff_datetime: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
    )

    passenger_count: Mapped[int | None] = mapped_column(
        SmallInteger,
        nullable=True,
    )

    trip_distance: Mapped[float] = mapped_column(
        Numeric(8, 2),
        nullable=False,
    )

    rate_code_id: Mapped[int | None] = mapped_column(
        ForeignKey("rate_codes.rate_code_id"),
        nullable=True,
    )

    pickup_location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.location_id"),
        nullable=False,
    )

    dropoff_location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.location_id"),
        nullable=False,
    )

    payment_type_id: Mapped[int] = mapped_column(
        ForeignKey("payment_types.payment_type_id"),
        nullable=False,
    )

    fare_amount: Mapped[float] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    extra: Mapped[float] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    mta_tax: Mapped[float] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    tip_amount: Mapped[float] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    tolls_amount: Mapped[float] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    improvement_surcharge: Mapped[float] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    total_amount: Mapped[float] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    congestion_surcharge: Mapped[float | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
    )

    airport_fee: Mapped[float | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
    )

    cbd_congestion_fee: Mapped[float] = mapped_column(
        Numeric(10, 2),
        nullable=False,
    )

    # Week 4 — SCD change detection (MD5 hex over source row values)
    raw_row_hash: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    # Week 7 — derived columns (also created by cleaning layer; optional in DB)
    trip_duration_min: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    pickup_hour: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    pickup_day: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    pickup_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_weekend: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    speed_mph: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    tip_pct: Mapped[float | None] = mapped_column(Numeric(6, 2), nullable=True)

    vendor = relationship(
        "Vendor",
        back_populates="trips",
    )

    payment_type = relationship(
        "PaymentType",
        back_populates="trips",
    )

    rate_code = relationship(
        "RateCode",
        back_populates="trips",
    )
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class AppConfig(Base):
    __tablename__ = 'app_config'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    business_date: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    menu_price: Mapped[float] = mapped_column(Float, nullable=False)
    entrada_price: Mapped[float] = mapped_column(Float, nullable=False)
    segundo_price: Mapped[float] = mapped_column(Float, nullable=False)
    hora_limite: Mapped[str] = mapped_column(String(10), nullable=False)
    updated_at: Mapped[str] = mapped_column(String(25), nullable=False)


class MenuItem(Base):
    __tablename__ = 'menu_items'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    business_date: Mapped[str] = mapped_column(String(10), index=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Mesa(Base):
    __tablename__ = 'mesas'

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default='libre', nullable=False)
    mozo_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    obs_general: Mapped[str] = mapped_column(String(250), default='', nullable=False)
    sent_at: Mapped[str | None] = mapped_column(String(25), nullable=True)
    closed_at: Mapped[str | None] = mapped_column(String(25), nullable=True)
    updated_at: Mapped[str] = mapped_column(String(25), nullable=False)

    items: Mapped[list['OrderItem']] = relationship(
        back_populates='mesa', cascade='all, delete-orphan', passive_deletes=True
    )


class OrderItem(Base):
    __tablename__ = 'order_items'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mesa_id: Mapped[int] = mapped_column(ForeignKey('mesas.id', ondelete='CASCADE'), index=True)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    obs: Mapped[str] = mapped_column(String(250), default='', nullable=False)
    sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[str] = mapped_column(String(25), nullable=False)

    mesa: Mapped['Mesa'] = relationship(back_populates='items')

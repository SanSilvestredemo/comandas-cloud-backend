from __future__ import annotations

import os
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import date, datetime
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .db import Base, SessionLocal, engine
from .models import AppConfig, MenuItem, Mesa, OrderItem
from .schemas import (
    CobrarMesaIn,
    EnviarMesaIn,
    GeneralObsIn,
    MenuConfigIn,
    TouchItemIn,
    UpdateObsIn,
)

MENU_PRICE_DEFAULT = 13.0
ENTRADA_PRICE_DEFAULT = 5.0
SEGUNDO_PRICE_DEFAULT = 10.0
HORA_LIMITE_DEFAULT = '11:00'
TOTAL_MESAS = int(os.getenv('TOTAL_MESAS', '24'))
DEFAULT_ENTRADAS = ['Sopa de sémola', 'Alitas acevichadas']
DEFAULT_SEGUNDOS = ['Tallarín rojo', 'Arroz tapado', 'Cau Cau']

app = FastAPI(title='Comandas Cloud API', version='1.0.0')
app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
)


@contextmanager
def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@dataclass
class CajaResumen:
    menus: int
    entradas_sueltas: int
    segundos_sueltos: int
    total: float


def now_iso() -> str:
    return datetime.now().isoformat(timespec='seconds')


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    with get_db() as db:
        seed_if_needed(db)


def seed_if_needed(db: Session) -> None:
    today = date.today().isoformat()

    mesas_count = db.scalar(select(Mesa).count()) if False else db.query(Mesa).count()
    if mesas_count == 0:
        ts = now_iso()
        db.add_all([Mesa(id=i, status='libre', updated_at=ts) for i in range(1, TOTAL_MESAS + 1)])

    config = db.scalar(select(AppConfig).where(AppConfig.business_date == today))
    if not config:
        db.add(
            AppConfig(
                business_date=today,
                menu_price=MENU_PRICE_DEFAULT,
                entrada_price=ENTRADA_PRICE_DEFAULT,
                segundo_price=SEGUNDO_PRICE_DEFAULT,
                hora_limite=HORA_LIMITE_DEFAULT,
                updated_at=now_iso(),
            )
        )
        for item in DEFAULT_ENTRADAS:
            db.add(MenuItem(business_date=today, kind='entrada', name=item, is_active=True))
        for item in DEFAULT_SEGUNDOS:
            db.add(MenuItem(business_date=today, kind='segundo', name=item, is_active=True))


@app.on_event('startup')
def on_startup() -> None:
    init_db()


def get_config(db: Session, business_date: str | None = None) -> AppConfig:
    business_date = business_date or date.today().isoformat()
    row = db.scalar(select(AppConfig).where(AppConfig.business_date == business_date))
    if not row:
        raise HTTPException(status_code=404, detail='No hay menú configurado para hoy')
    return row


def get_mesa(db: Session, mesa_id: int) -> Mesa:
    row = db.get(Mesa, mesa_id)
    if not row:
        raise HTTPException(status_code=404, detail='Mesa no encontrada')
    return row


def get_item(db: Session, item_id: int) -> OrderItem:
    row = db.get(OrderItem, item_id)
    if not row:
        raise HTTPException(status_code=404, detail='Ítem no encontrado')
    return row


def fetch_menu_items(db: Session, kind: str) -> list[str]:
    today = date.today().isoformat()
    rows = db.scalars(
        select(MenuItem)
        .where(MenuItem.business_date == today, MenuItem.kind == kind, MenuItem.is_active.is_(True))
        .order_by(MenuItem.id.asc())
    ).all()
    return [r.name for r in rows]


def fetch_mesa_items(db: Session, mesa_id: int) -> list[OrderItem]:
    return db.scalars(select(OrderItem).where(OrderItem.mesa_id == mesa_id).order_by(OrderItem.id.asc())).all()


def calcular_resumen_caja(items: list[OrderItem], config: AppConfig) -> CajaResumen:
    entradas = [x for x in items if x.kind == 'entrada']
    segundos = [x for x in items if x.kind == 'segundo']
    menus = min(len(entradas), len(segundos))
    entradas_sueltas = max(0, len(entradas) - menus)
    segundos_sueltos = max(0, len(segundos) - menus)
    total = (
        menus * float(config.menu_price)
        + entradas_sueltas * float(config.entrada_price)
        + segundos_sueltos * float(config.segundo_price)
    )
    return CajaResumen(
        menus=menus,
        entradas_sueltas=entradas_sueltas,
        segundos_sueltos=segundos_sueltos,
        total=round(total, 2),
    )


def agrupar_entradas(items: list[OrderItem]) -> list[dict[str, Any]]:
    grouped: dict[str, int] = defaultdict(int)
    for item in items:
        if item.kind == 'entrada':
            grouped[item.name] += 1
    return [{'name': k, 'count': v} for k, v in grouped.items()]


def agrupar_segundos(items: list[OrderItem]) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for item in items:
        if item.kind != 'segundo':
            continue
        entry = grouped.setdefault(item.name, {'name': item.name, 'count': 0, 'with_obs': []})
        entry['count'] += 1
        if (item.obs or '').strip():
            entry['with_obs'].append({'item_id': item.id, 'name': item.name, 'obs': item.obs})
    return list(grouped.values())


def serialize_item(item: OrderItem) -> dict[str, Any]:
    return {
        'id': item.id,
        'mesa_id': item.mesa_id,
        'kind': item.kind,
        'name': item.name,
        'obs': item.obs,
        'sent': item.sent,
        'created_at': item.created_at,
    }


def serialize_mesa(db: Session, mesa_id: int) -> dict[str, Any]:
    mesa = get_mesa(db, mesa_id)
    config = get_config(db)
    items = fetch_mesa_items(db, mesa_id)
    resumen = calcular_resumen_caja(items, config)
    return {
        'mesa_id': mesa.id,
        'status': mesa.status,
        'mozo_name': mesa.mozo_name,
        'obs_general': mesa.obs_general,
        'sent_at': mesa.sent_at,
        'closed_at': mesa.closed_at,
        'updated_at': mesa.updated_at,
        'entradas_agrupadas': agrupar_entradas(items),
        'segundos_agrupados': agrupar_segundos(items),
        'items': [serialize_item(x) for x in items],
        'caja': asdict(resumen),
    }


@app.get('/')
def root() -> dict[str, Any]:
    return {'ok': True, 'service': 'comandas-cloud-api', 'version': app.version}


@app.get('/api/health')
def health() -> dict[str, Any]:
    return {'ok': True, 'time': now_iso()}


@app.get('/api/menu/today')
def get_today_menu() -> dict[str, Any]:
    with get_db() as db:
        config = get_config(db)
        return {
            'business_date': config.business_date,
            'menu_price': config.menu_price,
            'entrada_price': config.entrada_price,
            'segundo_price': config.segundo_price,
            'hora_limite': config.hora_limite,
            'entradas': fetch_menu_items(db, 'entrada'),
            'segundos': fetch_menu_items(db, 'segundo'),
        }


@app.put('/api/menu/today')
def update_today_menu(payload: MenuConfigIn) -> dict[str, Any]:
    today = date.today().isoformat()
    with get_db() as db:
        config = db.scalar(select(AppConfig).where(AppConfig.business_date == today))
        if not config:
            config = AppConfig(
                business_date=today,
                menu_price=payload.menu_price,
                entrada_price=payload.entrada_price,
                segundo_price=payload.segundo_price,
                hora_limite=payload.hora_limite,
                updated_at=now_iso(),
            )
            db.add(config)
        else:
            config.menu_price = payload.menu_price
            config.entrada_price = payload.entrada_price
            config.segundo_price = payload.segundo_price
            config.hora_limite = payload.hora_limite
            config.updated_at = now_iso()

        db.execute(delete(MenuItem).where(MenuItem.business_date == today))
        for item in payload.entradas:
            name = item.strip()
            if name:
                db.add(MenuItem(business_date=today, kind='entrada', name=name, is_active=True))
        for item in payload.segundos:
            name = item.strip()
            if name:
                db.add(MenuItem(business_date=today, kind='segundo', name=name, is_active=True))
        return {'ok': True}


@app.get('/api/mesas')
def list_mesas() -> list[dict[str, Any]]:
    with get_db() as db:
        config = get_config(db)
        mesas = db.scalars(select(Mesa).order_by(Mesa.id.asc())).all()
        result = []
        for mesa in mesas:
            items = fetch_mesa_items(db, mesa.id)
            resumen = calcular_resumen_caja(items, config)
            result.append(
                {
                    'mesa_id': mesa.id,
                    'status': mesa.status,
                    'mozo_name': mesa.mozo_name,
                    'total': resumen.total,
                    'menus': resumen.menus,
                    'items_count': len(items),
                }
            )
        return result


@app.get('/api/mesas/{mesa_id}')
def get_mesa_detail(mesa_id: int) -> dict[str, Any]:
    with get_db() as db:
        return serialize_mesa(db, mesa_id)


@app.post('/api/mesas/{mesa_id}/touch/entrada')
def touch_entrada(mesa_id: int, payload: TouchItemIn) -> dict[str, Any]:
    with get_db() as db:
        mesa = get_mesa(db, mesa_id)
        db.add(OrderItem(mesa_id=mesa_id, kind='entrada', name=payload.name.strip(), obs='', created_at=now_iso()))
        mesa.status = 'ocupada'
        mesa.updated_at = now_iso()
        db.flush()
        return serialize_mesa(db, mesa_id)


@app.post('/api/mesas/{mesa_id}/touch/segundo')
def touch_segundo(mesa_id: int, payload: TouchItemIn) -> dict[str, Any]:
    with get_db() as db:
        mesa = get_mesa(db, mesa_id)
        db.add(
            OrderItem(
                mesa_id=mesa_id,
                kind='segundo',
                name=payload.name.strip(),
                obs=(payload.obs or '').strip(),
                created_at=now_iso(),
            )
        )
        mesa.status = 'ocupada'
        mesa.updated_at = now_iso()
        db.flush()
        return serialize_mesa(db, mesa_id)


@app.put('/api/items/{item_id}/obs')
def update_item_obs(item_id: int, payload: UpdateObsIn) -> dict[str, Any]:
    with get_db() as db:
        item = get_item(db, item_id)
        item.obs = payload.obs.strip()
        mesa = get_mesa(db, item.mesa_id)
        mesa.updated_at = now_iso()
        db.flush()
        return serialize_mesa(db, item.mesa_id)


@app.delete('/api/items/{item_id}')
def delete_item(item_id: int) -> dict[str, Any]:
    with get_db() as db:
        item = get_item(db, item_id)
        mesa_id = item.mesa_id
        db.delete(item)
        db.flush()
        remaining = len(fetch_mesa_items(db, mesa_id))
        mesa = get_mesa(db, mesa_id)
        mesa.status = 'libre' if remaining == 0 else 'ocupada'
        mesa.updated_at = now_iso()
        db.flush()
        return serialize_mesa(db, mesa_id)


@app.put('/api/mesas/{mesa_id}/obs-general')
def update_general_obs(mesa_id: int, payload: GeneralObsIn) -> dict[str, Any]:
    with get_db() as db:
        mesa = get_mesa(db, mesa_id)
        mesa.obs_general = payload.obs.strip()
        mesa.updated_at = now_iso()
        db.flush()
        return serialize_mesa(db, mesa_id)


@app.post('/api/mesas/{mesa_id}/enviar')
def enviar_mesa(mesa_id: int, payload: EnviarMesaIn) -> dict[str, Any]:
    with get_db() as db:
        mesa = get_mesa(db, mesa_id)
        items = fetch_mesa_items(db, mesa_id)
        if not items:
            raise HTTPException(status_code=400, detail='La mesa no tiene ítems')
        ts = now_iso()
        mesa.status = 'enviada'
        mesa.mozo_name = payload.mozo_name.strip()
        mesa.sent_at = ts
        mesa.updated_at = ts
        for item in items:
            item.sent = True
        db.flush()
        return serialize_mesa(db, mesa_id)


@app.post('/api/mesas/{mesa_id}/limpiar')
def limpiar_mesa(mesa_id: int) -> dict[str, Any]:
    with get_db() as db:
        mesa = get_mesa(db, mesa_id)
        for item in fetch_mesa_items(db, mesa_id):
            db.delete(item)
        mesa.status = 'libre'
        mesa.mozo_name = None
        mesa.obs_general = ''
        mesa.sent_at = None
        mesa.closed_at = None
        mesa.updated_at = now_iso()
        db.flush()
        return serialize_mesa(db, mesa_id)


@app.get('/api/caja/mesas')
def list_mesas_for_caja() -> list[dict[str, Any]]:
    with get_db() as db:
        config = get_config(db)
        mesas = db.scalars(select(Mesa).order_by(Mesa.id.asc())).all()
        result = []
        for mesa in mesas:
            items = fetch_mesa_items(db, mesa.id)
            resumen = calcular_resumen_caja(items, config)
            result.append(
                {
                    'mesa_id': mesa.id,
                    'status': mesa.status,
                    'mozo_name': mesa.mozo_name,
                    'menus': resumen.menus,
                    'entradas_sueltas': resumen.entradas_sueltas,
                    'segundos_sueltos': resumen.segundos_sueltos,
                    'total': resumen.total,
                }
            )
        return result


@app.get('/api/caja/mesas/{mesa_id}')
def caja_mesa_detail(mesa_id: int) -> dict[str, Any]:
    with get_db() as db:
        mesa = serialize_mesa(db, mesa_id)
        return {
            'mesa_id': mesa['mesa_id'],
            'status': mesa['status'],
            'mozo_name': mesa['mozo_name'],
            'obs_general': mesa['obs_general'],
            'caja': mesa['caja'],
        }


@app.post('/api/caja/mesas/{mesa_id}/cobrar')
def cobrar_mesa(mesa_id: int, payload: CobrarMesaIn) -> dict[str, Any]:
    with get_db() as db:
        mesa = get_mesa(db, mesa_id)
        ts = now_iso()
        mesa.status = 'cobrada'
        mesa.closed_at = ts
        mesa.updated_at = ts
        db.flush()
        return serialize_mesa(db, mesa_id)


@app.get('/api/admin/dashboard')
def admin_dashboard() -> dict[str, Any]:
    with get_db() as db:
        config = get_config(db)
        mesas = db.scalars(select(Mesa).order_by(Mesa.id.asc())).all()
        libres = sum(1 for m in mesas if m.status == 'libre')
        ocupadas = sum(1 for m in mesas if m.status == 'ocupada')
        enviadas = sum(1 for m in mesas if m.status == 'enviada')
        cobradas = sum(1 for m in mesas if m.status == 'cobrada')
        total_ventas = 0.0
        for mesa in mesas:
            items = fetch_mesa_items(db, mesa.id)
            total_ventas += calcular_resumen_caja(items, config).total
        return {
            'business_date': config.business_date,
            'prices': {
                'menu_price': config.menu_price,
                'entrada_price': config.entrada_price,
                'segundo_price': config.segundo_price,
            },
            'mesas': {
                'total': len(mesas),
                'libres': libres,
                'ocupadas': ocupadas,
                'enviadas': enviadas,
                'cobradas': cobradas,
            },
            'ventas_estimadas': round(total_ventas, 2),
        }

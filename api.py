import logging
from datetime import date
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError

from supplyiq.core import inventory, kpis, orders, profile, query
from supplyiq.metrics import seller_performance

app = FastAPI(title='SupplyIQ API')
logger = logging.getLogger(__name__)
Regions = Annotated[list[str] | None, Query()]


@app.get('/health')
def health():
    return {'status': 'ok'}


def _unavailable(error):
    logger.error('Analytics snapshot unavailable (%s)', type(error).__name__)
    return HTTPException(503, 'Analytics snapshot unavailable')


@app.get('/ready')
def ready():
    try:
        query('SELECT order_id FROM order_metrics LIMIT 1')
    except (SQLAlchemyError, OSError, ValueError) as error:
        raise _unavailable(error) from error
    return {'status': 'ready'}


def _dates(start, end):
    if start is None and end is None:
        return ()
    if start is None or end is None or start > end or end == date.max:
        raise HTTPException(422, 'Provide a valid inclusive start and end date')
    return start, end


@app.get('/api/v1/kpis')
def metrics(region: Regions = None, start: date | None = None, end: date | None = None):
    dates = _dates(start, end)
    try:
        return kpis(orders(region, dates))
    except (SQLAlchemyError, OSError, ValueError) as error:
        raise _unavailable(error) from error


@app.get('/api/v1/sellers')
def sellers(region: Regions = None, start: date | None = None, end: date | None = None):
    dates = _dates(start, end)
    try:
        public = profile() == 'public'
        if public:
            orders()  # Verify the public snapshot before publishing seller aggregates.
        result = seller_performance(region, dates)
        if public:
            result = result.drop(columns='seller_id')
        return result.to_dict('records')
    except (SQLAlchemyError, OSError, ValueError) as error:
        raise _unavailable(error) from error


class InventoryInput(BaseModel):
    demand: float = Field(ge=0, allow_inf_nan=False)
    sd: float = Field(ge=0, allow_inf_nan=False)
    lead: int = Field(gt=0)
    service: float = Field(gt=.5, lt=1)
    stock: float = Field(ge=0, allow_inf_nan=False)


@app.post('/api/v1/simulate-inventory')
def simulate(inputs: InventoryInput):
    return inventory(**inputs.model_dump())

from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Annotated

import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1"
DISPLAY_LIMIT = 100
DATE_PATTERN = r"^[0-9]{2}-[0-9]{2}-[0-9]{4}$"

app = FastAPI(title="Каталог землетрясений")


class Earthquake(BaseModel):
    id: str
    occurred_at: datetime
    place: str
    magnitude: float


class EarthquakeReport(BaseModel):
    count: int
    strongest: Earthquake | None
    events: list[Earthquake]


def query_events(
    session: requests.Session,
    filters: dict[str, str | float],
    *,
    order: str,
    limit: int,
    offset: int = 1,
) -> list[Earthquake]:
    params = {**filters, "orderby": order, "limit": limit, "offset": offset}
    response = session.get(f"{USGS_URL}/query", params=params, timeout=12)
    response.raise_for_status()
    if response.status_code == 204:
        return []

    events = []
    for feature in response.json()["features"]:
        properties = feature["properties"]
        events.append(
            Earthquake(
                id=feature["id"],
                occurred_at=datetime.fromtimestamp(properties["time"] / 1000, UTC),
                place=properties.get("place") or "Место не указано",
                magnitude=properties["mag"],
            )
        )
    return events


def load_earthquake_report(
    start: date, end: date, min_magnitude: float, *, page: int, page_size: int
) -> EarthquakeReport:
    filters = {
        "format": "geojson",
        "eventtype": "earthquake",
        "starttime": datetime.combine(start, time.min, UTC).isoformat(),
        "endtime": datetime.combine(end, time.max, UTC).isoformat(timespec="milliseconds"),
        "minmagnitude": min_magnitude,
    }
    offset = (page - 1) * page_size + 1
    with requests.Session() as session:
        response = session.get(f"{USGS_URL}/count", params=filters, timeout=12)
        response.raise_for_status()
        count = response.json()["count"]
        if count == 0:
            return EarthquakeReport(count=0, strongest=None, events=[])

        strongest = query_events(session, filters, order="magnitude", limit=1)
        events = []
        if offset <= count:
            events = query_events(session, filters, order="time", limit=page_size, offset=offset)

    return EarthquakeReport(count=count, strongest=next(iter(strongest), None), events=events)


@app.get(
    "/api/earthquakes",
    summary="Землетрясения за период",
    responses={422: {"description": "Неверные параметры"}, 502: {"description": "Ошибка USGS"},
               504: {"description": "Тайм-аут USGS"}},
)
def earthquakes(
    start: Annotated[str, Query(
        description="Первый день периода по UTC, включительно. Формат ДД-ММ-ГГГГ",
        pattern=DATE_PATTERN,
        examples=["01-01-2024"],
    )],
    end: Annotated[str, Query(
        description="Последний день периода по UTC, включительно. Формат ДД-ММ-ГГГГ",
        pattern=DATE_PATTERN,
        examples=["07-01-2024"],
    )],
    min_magnitude: Annotated[float, Query(ge=0, le=10)] = 4.5,
    page: Annotated[int, Query(ge=1, description="Номер страницы событий")] = 1,
    page_size: Annotated[int, Query(ge=1, le=DISPLAY_LIMIT, description="Событий на странице")] = DISPLAY_LIMIT,
) -> EarthquakeReport:
    try:
        start_date = datetime.strptime(start, "%d-%m-%Y").date()
        end_date = datetime.strptime(end, "%d-%m-%Y").date()
    except ValueError as error:
        raise HTTPException(422, "Укажите существующие даты в формате ДД-ММ-ГГГГ.") from error

    if end_date < start_date:
        raise HTTPException(422, "Дата окончания должна быть не раньше даты начала.")

    try:
        return load_earthquake_report(start_date, end_date, min_magnitude, page=page, page_size=page_size)
    except requests.Timeout as error:
        raise HTTPException(504, "USGS не ответил вовремя.") from error
    except (requests.RequestException, KeyError, TypeError, ValueError, OverflowError) as error:
        raise HTTPException(502, "Не удалось получить данные от USGS.") from error


WEB_DIR = Path(__file__).with_name("web")
app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)

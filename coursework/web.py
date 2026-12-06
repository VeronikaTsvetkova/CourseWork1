# Веб-интерфейс и HTTP API на FastAPI для работы с потоковыми сетями
import logging
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from coursework.core.models import FlowNetwork, LABEL_PATTERN, LABEL_ERROR
from coursework.core.algorithms import ford_fulkerson
from coursework.core import library
from coursework.core.exceptions import CourseworkError

Path("logs").mkdir(exist_ok=True)
logging.basicConfig(filename="logs/coursework-web.log", level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(message)s")

class EdgeInput(BaseModel):
    """Данные одного ребра в запросе"""
    source: str = Field(min_length=1, max_length=12, pattern=f"^{LABEL_PATTERN}$")
    target: str = Field(min_length=1, max_length=12, pattern=f"^{LABEL_PATTERN}$")
    capacity: int = Field(gt=0, le=1_000_000_000)

class CalculateInput(BaseModel):
    """Параметры запроса на расчёт потока"""
    edges: list[EdgeInput] = Field(min_length=1, max_length=500)
    source: str = Field(min_length=1, max_length=12, pattern=f"^{LABEL_PATTERN}$")
    sink: str = Field(min_length=1, max_length=12, pattern=f"^{LABEL_PATTERN}$")

app = FastAPI(title="Курсовая работа Web", version="2.2.0",
              description="Веб-визуализатор максимального потока с библиотекой сетей.")

@app.exception_handler(RequestValidationError)
async def request_validation_error(request: Request, exc: RequestValidationError):
    """Возвращает описание ошибки входных данных"""
    logging.warning("Некорректный запрос %s %s: %s", request.method, request.url.path, exc)
    # Для неверных названий показываем правило, а не только общий текст ошибки
    detail = "Некорректные входные данные. Проверьте обязательные поля, формат обозначений вершин и числовые значения"
    if any(item.get("loc", ())[-1:] in (("source",), ("target",), ("sink",)) for item in exc.errors()):
        detail += ". " + LABEL_ERROR
    return JSONResponse(status_code=422, content={
        "detail": detail,
        "errors": [{"field": ".".join(str(part) for part in item.get("loc", ())),
                    "message": item.get("msg", "Ошибка проверки данных")} for item in exc.errors()]
    })

@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    """Обрабатывает непредвиденную ошибку сервера"""
    logging.exception("Непредвиденная ошибка API: %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Внутренняя ошибка сервера. Подробности записаны в журнал"})

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Записывает запрос в журнал"""
    # Записываем в журнал ошибки HTTP, не меняя ответы сервера
    try:
        response = await call_next(request)
        if response.status_code >= 400:
            logging.warning("HTTP %s %s -> %s", request.method, request.url.path, response.status_code)
        return response
    except Exception:
        logging.exception("Ошибка обработки HTTP-запроса %s %s", request.method, request.url.path)
        raise

@app.get("/health")
def health():
    """Сообщает о готовности сервиса"""
    return {"status": "ok", "service": "Курсовая работа Web"}

class SaveNetworkInput(CalculateInput):
    name: str = Field(min_length=1, max_length=100)


def library_http_error(exc):
    if isinstance(exc, library.NetworkNotFound):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=422, detail=str(exc))
    return HTTPException(status_code=503, detail=str(exc))


@app.get("/api/networks")
def saved_networks():
    try:
        return library.list_networks()
    except library.LibraryError as exc:
        raise library_http_error(exc) from exc


@app.post("/api/networks", status_code=201)
def save_network(payload: SaveNetworkInput):
    try:
        network = FlowNetwork()
        for edge in payload.edges:
            network.add_edge(edge.source, edge.target, edge.capacity)
        return {"id": library.save_network(payload.name, network, payload.source, payload.sink)}
    except (ValueError, library.LibraryError) as exc:
        raise library_http_error(exc) from exc


@app.get("/api/networks/{network_id}")
def open_network(network_id: int):
    try:
        name, network, source, sink = library.load_network(network_id)
        return {"id": network_id, "name": name, "source": source, "sink": sink,
                "edges": [{"source": e.source, "target": e.target, "capacity": e.capacity} for e in network]}
    except (ValueError, library.LibraryError) as exc:
        raise library_http_error(exc) from exc


@app.delete("/api/networks/{network_id}")
def remove_network(network_id: int):
    try:
        library.delete_network(network_id)
        return {"deleted": True}
    except library.LibraryError as exc:
        raise library_http_error(exc) from exc


@app.post("/api/calculate")
def calculate(payload: CalculateInput):
    """Вычисляет максимальный поток для переданной сети"""
    try:
        if payload.source == payload.sink:
            raise HTTPException(status_code=422, detail="Исток и сток должны различаться")
        # Собираем сеть из проверенных данных запроса
        network = FlowNetwork()
        for edge in payload.edges:
            if edge.source == edge.target:
                raise HTTPException(status_code=422, detail="Петли не поддерживаются")
            network.add_edge(edge.source, edge.target, edge.capacity)
        result = ford_fulkerson(network, payload.source, payload.sink)
        return {
            "value": result.value, "source": result.source, "sink": result.sink,
            "edge_flows": [
                {"source": u, "target": v, "flow": flow, "capacity": cap}
                for u, v, flow, cap in result.edge_flows
            ],
            "augmentations": result.augmentations, "min_cut": result.min_cut
        }
    except HTTPException:
        raise
    except (ValueError, CourseworkError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logging.exception("Max-flow calculation failed")
        raise HTTPException(status_code=500, detail="Внутренняя ошибка расчёта") from exc

PAGE = Path(__file__).with_name("workspace.html").read_text(encoding="utf-8")
@app.get("/", response_class=HTMLResponse)
def home():
    """Возвращает страницу визуализатора"""
    return PAGE

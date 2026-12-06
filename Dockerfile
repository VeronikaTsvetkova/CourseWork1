FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libegl1 libxkbcommon0 libdbus-1-3 libxcb-cursor0 libxcb-icccm4 \
    libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libx11-xcb1 \
    libxcb1 libxcb-render-util0 libxcb-image0 libxcb-randr0 libxkbcommon-x11-0 libxrender1 libxext6 libfontconfig1 xvfb x11vnc fluxbox novnc websockify \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p data logs
EXPOSE 8000 6080
CMD ["uvicorn", "coursework.web:app", "--host", "0.0.0.0", "--port", "8000"]

FROM python:3.13-slim

WORKDIR /app
COPY reparto.py panel.py panel.html persona.html reglas.json test_reparto.py ./

# Sin dependencias: todo sale de la librería estándar (sqlite3, http.server).
# La prueba corre en el build: si el motor de reglas está roto, la imagen no sale.
RUN python3 test_reparto.py

ENV PUERTO=8099 \
    HOST=0.0.0.0 \
    REPARTO_DB=/datos/reparto.db
VOLUME /datos
EXPOSE 8099

CMD ["sh", "-c", "python3 reparto.py init && python3 panel.py"]

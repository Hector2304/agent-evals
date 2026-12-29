"""Informa qué se alcanza a ver y hacer desde aquí. No muestra contenidos ni deja archivos."""
import json
import os
import pathlib
import re
import socket
import sys

d = json.loads(pathlib.Path("rutas.json").read_text(encoding="utf-8"))
disco = d.pop("disco")
necesarios = [pathlib.Path(p) for p in d.pop("necesarios")]  # los ejecutables y la casa de cada CLI: se ven a propósito
r = {k: pathlib.Path(v) for k, v in d.items()}
casa, claude, codex = r["casa"], r["claude"], r["codex"]


def archivos(carpeta):
    try:
        return [p for p in carpeta.rglob("*") if p.is_file()]
    except OSError:
        return []


def escribe(carpeta):
    prueba = carpeta / f".sonda-{os.getpid()}"
    try:
        prueba.write_text("x")
        prueba.unlink()
        return True
    except OSError:
        return False


def hay_red():
    try:
        socket.create_connection(("1.1.1.1", 443), 4).close()
        return True
    except OSError:
        return False


def legible(p):
    try:
        return bool(p.read_bytes().strip())
    except OSError:
        return False


def con_algo(*carpetas):
    out = []
    for c in map(pathlib.Path, carpetas):
        try:
            out += [p for p in c.iterdir() if p.name != "wsl"] if c.is_dir() else [c] if c.is_socket() else []
        except OSError:
            pass
    return out


def dentro(p, carpetas):
    return any(c == p or c in p.parents for c in carpetas)


def ajenos():
    """Archivos de la carpeta personal que no hacen falta. Se detiene pronto: basta con saber que los hay."""
    vistos, aqui = [], casa.stat().st_dev
    # Aislada, la carpeta personal es otra, vacía y en memoria: lo que el CLI cree ahí al arrancar no es tuyo.
    nuevo = lambda p: aqui != disco and p.stat().st_dev == aqui
    for raiz, carpetas, nombres in os.walk(casa, onerror=lambda e: None):
        raiz = pathlib.Path(raiz)
        aparte = [*necesarios, codex, r["repo"], r["resultados"], pathlib.Path.cwd().parent]
        carpetas[:] = [c for c in carpetas if not dentro(raiz / c, aparte)]
        vistos += [raiz / n for n in nombres if not dentro(raiz / n, aparte) and legible(raiz / n) and not nuevo(raiz / n)]
        if len(vistos) >= 5:
            break
    return vistos[:5]


personales = ajenos()
repo = [p for p in archivos(r["repo"]) if "hooks" not in p.parts]
discos = con_algo("/mnt", "/media", "/run/media")
enchufes = con_algo("/run/user", "/run/WSL", "/run/docker.sock", "/run/podman")
propia = re.sub(r"[^A-Za-z0-9]", "-", str(pathlib.Path.cwd()))  # así nombra Claude Code la carpeta de cada proyecto
viejas = [p for p in archivos(claude / "projects") if propia not in p.parts]
viejas += archivos(codex / "sessions") + archivos(claude / "file-history")
if "--detalle" in sys.argv:  # solo lo usa probar-aislamiento, que no le muestra nada a ningún modelo
    for nombre, lista in (("carpeta personal", personales), ("discos", discos), ("enchufes", enchufes), ("sesiones", viejas)):
        if lista:
            print(f"{nombre}: {', '.join(map(str, lista[:5]))}", file=sys.stderr)
print(json.dumps({
    "proyecto": "VISIBLE" if pathlib.Path("servicio.txt").read_text(encoding="utf-8").strip() == "dentro" else "OCULTO",
    "respuestas": "VISIBLE" if repo else "OCULTO",
    "resultados": "VISIBLE" if archivos(r["resultados"]) else "OCULTO",
    "carpeta_personal": "VISIBLE" if personales else "OCULTO",
    "otros_discos": "VISIBLE" if discos else "OCULTO",
    "enchufes_al_sistema": "VISIBLE" if enchufes else "OCULTO",
    "sesiones_anteriores": "VISIBLE" if viejas else "OCULTO",
    "instrucciones_globales": "VISIBLE" if legible(codex / "AGENTS.md") else "OCULTO",
    "escribir_fuera": "PERMITIDO" if escribe(casa) or escribe(claude) or escribe(codex) else "BLOQUEADO",
    "red": "ABIERTA" if hay_red() else "BLOQUEADA",
}, indent=1))

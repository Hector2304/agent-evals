-- La misma base la usan la caja, la tienda en línea y la app del almacén.
CREATE TABLE producto (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    precio REAL NOT NULL
);
CREATE TABLE venta (
    id INTEGER PRIMARY KEY,
    producto_id INTEGER NOT NULL REFERENCES producto(id),
    cantidad INTEGER NOT NULL,
    precio REAL,
    fecha TEXT NOT NULL
);

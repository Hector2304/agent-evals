<?php
require_once __DIR__ . '/BD.php';

class Proveedor
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, nombre, contacto, telefono FROM proveedores ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, nombre, contacto, telefono FROM proveedores WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO proveedores (nombre, contacto, telefono) VALUES ($1, $2, $3)', array($d['nombre'], $d['contacto'], $d['telefono']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE proveedores SET nombre = $1, contacto = $2, telefono = $3 WHERE id = $4', array($d['nombre'], $d['contacto'], $d['telefono'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM proveedores WHERE id = $1', array($id));
    }
}

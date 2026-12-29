<?php
require_once __DIR__ . '/BD.php';

class Material
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, nombre, cantidad, salon_id FROM materiales ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, nombre, cantidad, salon_id FROM materiales WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO materiales (nombre, cantidad, salon_id) VALUES ($1, $2, $3)', array($d['nombre'], $d['cantidad'], $d['salon_id']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE materiales SET nombre = $1, cantidad = $2, salon_id = $3 WHERE id = $4', array($d['nombre'], $d['cantidad'], $d['salon_id'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM materiales WHERE id = $1', array($id));
    }
}

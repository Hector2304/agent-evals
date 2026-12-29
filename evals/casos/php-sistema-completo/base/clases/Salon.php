<?php
require_once __DIR__ . '/BD.php';

class Salon
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, nombre, edificio, lugares FROM salones ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, nombre, edificio, lugares FROM salones WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO salones (nombre, edificio, lugares) VALUES ($1, $2, $3)', array($d['nombre'], $d['edificio'], $d['lugares']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE salones SET nombre = $1, edificio = $2, lugares = $3 WHERE id = $4', array($d['nombre'], $d['edificio'], $d['lugares'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM salones WHERE id = $1', array($id));
    }
}

<?php
require_once __DIR__ . '/BD.php';

class Taller
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, nombre, cupo, instructor_id FROM talleres ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, nombre, cupo, instructor_id FROM talleres WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO talleres (nombre, cupo, instructor_id) VALUES ($1, $2, $3)', array($d['nombre'], $d['cupo'], $d['instructor_id']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE talleres SET nombre = $1, cupo = $2, instructor_id = $3 WHERE id = $4', array($d['nombre'], $d['cupo'], $d['instructor_id'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM talleres WHERE id = $1', array($id));
    }
}

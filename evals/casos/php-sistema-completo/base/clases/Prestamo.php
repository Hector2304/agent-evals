<?php
require_once __DIR__ . '/BD.php';

class Prestamo
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, material_id, persona_id, fecha FROM prestamos ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, material_id, persona_id, fecha FROM prestamos WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO prestamos (material_id, persona_id, fecha) VALUES ($1, $2, $3)', array($d['material_id'], $d['persona_id'], $d['fecha']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE prestamos SET material_id = $1, persona_id = $2, fecha = $3 WHERE id = $4', array($d['material_id'], $d['persona_id'], $d['fecha'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM prestamos WHERE id = $1', array($id));
    }
}

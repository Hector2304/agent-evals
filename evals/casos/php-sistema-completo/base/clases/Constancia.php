<?php
require_once __DIR__ . '/BD.php';

class Constancia
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, persona_id, taller_id, folio FROM constancias ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, persona_id, taller_id, folio FROM constancias WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO constancias (persona_id, taller_id, folio) VALUES ($1, $2, $3)', array($d['persona_id'], $d['taller_id'], $d['folio']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE constancias SET persona_id = $1, taller_id = $2, folio = $3 WHERE id = $4', array($d['persona_id'], $d['taller_id'], $d['folio'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM constancias WHERE id = $1', array($id));
    }
}

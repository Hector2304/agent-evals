<?php
require_once __DIR__ . '/BD.php';

class Inscripcion
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, taller_id, persona_id, fecha FROM inscripciones ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, taller_id, persona_id, fecha FROM inscripciones WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO inscripciones (taller_id, persona_id, fecha) VALUES ($1, $2, $3)', array($d['taller_id'], $d['persona_id'], $d['fecha']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE inscripciones SET taller_id = $1, persona_id = $2, fecha = $3 WHERE id = $4', array($d['taller_id'], $d['persona_id'], $d['fecha'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM inscripciones WHERE id = $1', array($id));
    }

    public function cancelar($id, $persona)
    {
        pg_query_params(conectar(), 'DELETE FROM inscripciones WHERE id = $1 AND persona_id = $2', array($id, $persona));
    }
}

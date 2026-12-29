<?php
require_once __DIR__ . '/BD.php';

class Encuesta
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, taller_id, pregunta, orden FROM encuestas ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, taller_id, pregunta, orden FROM encuestas WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO encuestas (taller_id, pregunta, orden) VALUES ($1, $2, $3)', array($d['taller_id'], $d['pregunta'], $d['orden']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE encuestas SET taller_id = $1, pregunta = $2, orden = $3 WHERE id = $4', array($d['taller_id'], $d['pregunta'], $d['orden'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM encuestas WHERE id = $1', array($id));
    }
}

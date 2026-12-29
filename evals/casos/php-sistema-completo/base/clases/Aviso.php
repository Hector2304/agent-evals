<?php
require_once __DIR__ . '/BD.php';

class Aviso
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, titulo, texto, taller_id FROM avisos ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, titulo, texto, taller_id FROM avisos WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO avisos (titulo, texto, taller_id) VALUES ($1, $2, $3)', array($d['titulo'], $d['texto'], $d['taller_id']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE avisos SET titulo = $1, texto = $2, taller_id = $3 WHERE id = $4', array($d['titulo'], $d['texto'], $d['taller_id'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM avisos WHERE id = $1', array($id));
    }
}

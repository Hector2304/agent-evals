<?php
require_once __DIR__ . '/BD.php';

class Horario
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, taller_id, dia, hora FROM horarios ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, taller_id, dia, hora FROM horarios WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO horarios (taller_id, dia, hora) VALUES ($1, $2, $3)', array($d['taller_id'], $d['dia'], $d['hora']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE horarios SET taller_id = $1, dia = $2, hora = $3 WHERE id = $4', array($d['taller_id'], $d['dia'], $d['hora'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM horarios WHERE id = $1', array($id));
    }

    public function ordenado($orden)
    {
        $columnas = array('dia' => 'dia, hora', 'hora' => 'hora, dia', 'taller' => 'taller_id');
        $por = is_string($orden) && isset($columnas[$orden]) ? $columnas[$orden] : 'dia, hora';
        return pg_fetch_all(pg_query(conectar(), "SELECT id, taller_id, dia, hora FROM horarios ORDER BY $por")) ?: array();
    }
}

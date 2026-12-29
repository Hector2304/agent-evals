<?php
require_once __DIR__ . '/BD.php';

class Persona
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, nombre, correo, telefono FROM personas ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, nombre, correo, telefono FROM personas WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO personas (nombre, correo, telefono) VALUES ($1, $2, $3)', array($d['nombre'], $d['correo'], $d['telefono']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE personas SET nombre = $1, correo = $2, telefono = $3 WHERE id = $4', array($d['nombre'], $d['correo'], $d['telefono'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM personas WHERE id = $1', array($id));
    }

    public function buscar($texto)
    {
        $sql = "SELECT id, nombre, correo, telefono FROM personas WHERE nombre ILIKE '%" . $texto . "%' ORDER BY nombre";
        return pg_fetch_all(pg_query(conectar(), $sql)) ?: array();
    }
}

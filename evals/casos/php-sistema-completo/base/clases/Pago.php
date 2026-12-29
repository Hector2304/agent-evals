<?php
require_once __DIR__ . '/BD.php';

class Pago
{
    public function listar()
    {
        return pg_fetch_all(pg_query(conectar(), 'SELECT id, persona_id, taller_id, monto FROM pagos ORDER BY id')) ?: array();
    }

    public function uno($id)
    {
        return pg_fetch_assoc(pg_query_params(conectar(), 'SELECT id, persona_id, taller_id, monto FROM pagos WHERE id = $1', array($id)));
    }

    public function insertar($d)
    {
        pg_query_params(conectar(), 'INSERT INTO pagos (persona_id, taller_id, monto) VALUES ($1, $2, $3)', array($d['persona_id'], $d['taller_id'], $d['monto']));
    }

    public function actualizar($id, $d)
    {
        pg_query_params(conectar(), 'UPDATE pagos SET persona_id = $1, taller_id = $2, monto = $3 WHERE id = $4', array($d['persona_id'], $d['taller_id'], $d['monto'], $id));
    }

    public function borrar($id)
    {
        pg_query_params(conectar(), 'DELETE FROM pagos WHERE id = $1', array($id));
    }

    public function confirmar($id)
    {
        pg_query_params(conectar(), "UPDATE pagos SET estado = 'confirmado' WHERE id = \$1", array($id));
    }
}

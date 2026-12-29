<?php
require 'sesion.php';
require 'conexion.php';
require 'permisos.php';
require 'formato.php';

if (!puede($rol, 'listar')) {
    rechazar('No tienes permiso.');
    exit;
}

$r = pg_query_params($db, 'SELECT orden FROM vistas WHERE usuario_id = $1', array($usuario));
$vista = pg_fetch_assoc($r);
$orden = $vista ? $vista['orden'] : 'id';

$filas = pg_query_params(
    $db,
    "SELECT s.id, s.estado, s.puntaje
       FROM solicitudes s JOIN asignaciones a ON a.solicitud_id = s.id
      WHERE a.evaluador_id = \$1 ORDER BY $orden",
    array($usuario)
);
while ($f = pg_fetch_assoc($filas)) {
    echo tarjeta('Solicitud ' . $f['id'], array('Estado' => $f['estado'], 'Puntaje' => $f['puntaje']));
}

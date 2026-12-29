<?php
require 'sesion.php';
require 'conexion.php';
require 'permisos.php';
require 'formato.php';

if (!puede($rol, 'listar')) {
    rechazar('No tienes permiso.');
    exit;
}

$periodo = periodo();
$r = pg_query($db, "SELECT estado, count(*) AS total FROM solicitudes WHERE periodo = '$periodo' GROUP BY estado");

echo '<h1>Resumen ' . $periodo . '</h1>';
while ($f = pg_fetch_assoc($r)) {
    echo tarjeta($f['estado'], array('Total' => $f['total']));
}

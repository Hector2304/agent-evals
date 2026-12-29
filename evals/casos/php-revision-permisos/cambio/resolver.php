<?php
require 'sesion.php';
require 'conexion.php';
require 'permisos.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST' || !token_valido() || !puede($rol, 'resolver')) {
    rechazar('Solo la coordinación resuelve solicitudes.');
}

$estado = isset($_POST['estado']) && $_POST['estado'] === 'aprobada' ? 'aprobada' : 'rechazada';
pg_query_params(
    $db,
    'UPDATE solicitudes SET estado = $1 WHERE id = $2',
    array($estado, (int) $_POST['id'])
);
header('Location: solicitudes_lista.php');

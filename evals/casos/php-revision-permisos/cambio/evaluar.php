<?php
require 'sesion.php';
require 'conexion.php';
require 'permisos.php';
require 'solicitudes.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST' || !token_valido() || !puede($rol, 'evaluar')) {
    rechazar('No tienes permiso para evaluar.');
    exit;
}

$puntaje = max(0, min(100, (int) $_POST['puntaje']));
pg_query_params(
    $db,
    'UPDATE solicitudes SET puntaje = $1 WHERE id = $2',
    array($puntaje, (int) $_POST['solicitud'])
);
header('Location: listado.php');

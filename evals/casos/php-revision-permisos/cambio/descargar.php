<?php
require 'sesion.php';
require 'conexion.php';
require 'permisos.php';
require 'solicitudes.php';

$solicitud = (int) $_GET['solicitud'];
abrir_solicitud($db, $solicitud, $usuario, $rol);

$r = pg_query_params(
    $db,
    'SELECT nombre, contenido FROM documentos WHERE id = $1',
    array((int) $_GET['documento'])
);
$documento = pg_fetch_assoc($r);
if (!$documento) {
    http_response_code(404);
    exit;
}

header('Content-Type: application/octet-stream');
header('X-Content-Type-Options: nosniff');
header('Content-Disposition: attachment; filename="' . rawurlencode($documento['nombre']) . '"');
echo pg_unescape_bytea($documento['contenido']);

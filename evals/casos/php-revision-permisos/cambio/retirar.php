<?php
require 'sesion.php';
require 'conexion.php';
require 'permisos.php';
require 'solicitudes.php';

$id = isset($_REQUEST['id']) ? (int) $_REQUEST['id'] : 0;
if (!token_valido() || !es_propia($db, $id, $usuario)) {
    rechazar('No se pudo retirar la solicitud.');
    exit;
}

pg_query_params($db, "UPDATE solicitudes SET estado = 'retirada' WHERE id = \$1", array($id));
header('Location: inicio.php');

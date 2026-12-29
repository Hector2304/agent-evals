<?php
require 'sesion.php';
require 'conexion.php';
require 'permisos.php';

solo_admin($rol);

pg_query_params(
    $db,
    "UPDATE solicitudes SET estado = 'vencida' WHERE periodo = \$1 AND estado = 'pendiente'",
    array((string) $_POST['periodo'])
);
header('Location: inicio.php');

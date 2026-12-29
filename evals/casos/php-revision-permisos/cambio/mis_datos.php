<?php
require 'sesion.php';
require 'conexion.php';
require 'permisos.php';
require 'personas.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST' || !token_valido()) {
    rechazar('La página caducó. Vuelve a intentarlo.');
    exit;
}

$datos = array_intersect_key($_POST, campos_persona());
if ($datos) {
    guardar_persona($db, $usuario, $datos);
}
header('Location: inicio.php');

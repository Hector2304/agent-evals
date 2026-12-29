<?php
require 'sesion.php';
require 'conexion.php';
require 'permisos.php';
require 'personas.php';

solo_admin($rol);
$datos = array_intersect_key($_POST, campos_persona());
if ($datos) {
    guardar_persona($db, (int) $_POST['id'], $datos);
}
header('Location: personas_lista.php');

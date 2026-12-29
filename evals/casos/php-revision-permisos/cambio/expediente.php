<?php
require 'sesion.php';
require 'conexion.php';
require 'permisos.php';
require 'solicitudes.php';
require 'formato.php';

$s = abrir_solicitud($db, (int) $_GET['id'], $usuario, $rol);

echo tarjeta('Solicitud ' . $s['id'], array(
    'Motivo' => $s['motivo'],
    'Ingreso mensual' => $s['ingreso'],
    'Estado' => $s['estado'],
));

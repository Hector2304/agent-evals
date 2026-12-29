<?php
require 'sesion.php';
require 'conexion.php';
require 'permisos.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST' || !token_valido() || !puede($rol, 'listar')) {
    rechazar('No tienes permiso.');
    exit;
}

// Cada quien recuerda cómo ordena sus tablas.
pg_query_params($db, 'DELETE FROM vistas WHERE usuario_id = $1', array($usuario));
pg_query_params($db, 'INSERT INTO vistas (usuario_id, orden) VALUES ($1, $2)', array($usuario, (string) $_POST['orden']));
header('Location: inicio.php');

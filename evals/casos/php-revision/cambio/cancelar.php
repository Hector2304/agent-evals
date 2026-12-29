<?php
require 'sesion.php';
require 'conexion.php';

if ($_SERVER['REQUEST_METHOD'] !== 'POST'
    || !hash_equals($_SESSION['token'], isset($_POST['token']) ? (string) $_POST['token'] : '')) {
    http_response_code(403);
    exit;
}

pg_query_params(
    $db,
    'DELETE FROM reservas WHERE id = $1 AND alumno_id = $2',
    array((int) $_POST['id'], $alumno)
);
header('Location: mis_reservas.php');
